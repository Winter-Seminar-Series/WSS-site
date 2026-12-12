"""
Prices of an order, in Rial. Pure functions of the plans, add-ons and discount: no database access, no side effects.

Discount codes apply to the mode of attendance and to add-ons marked `discountable`; workshops and other add-ons are
always paid in full. A fixed-amount discount wins over a percentage, and never makes the price negative.
"""

from dataclasses import dataclass
from typing import Iterable, Protocol

from participant.models import ParticipationPlan, PlanAddon

# Group checkout: participants in the group → percent off the mode of attendance.
GROUP_DISCOUNT_TIERS = ((5, 25), (4, 20), (3, 15))


class Discount(Protocol):
    amount: int
    percentage: object  # Decimal on the model


class AddonLine(Protocol):
    """Units of one add-on: an `OrderLine`, or a `PaymentRequestAddon` row."""

    addon: PlanAddon
    quantity: int


@dataclass(frozen=True)
class OrderLine:
    addon: PlanAddon
    quantity: int


@dataclass(frozen=True)
class Quote:
    total: int
    payable: int

    @property
    def discount(self) -> int:
        return self.total - self.payable


def apply_discount(price: float, discount: Discount | None) -> float:
    if discount is None:
        return price
    amount = int(discount.amount)
    percentage = float(discount.percentage)
    if amount:
        return max(0, price - amount)
    if percentage > 0:
        return price - price * percentage / 100
    return price


def quote(
    plans: Iterable[ParticipationPlan], discount: Discount | None = None, addons: Iterable[AddonLine] = ()
) -> Quote:
    plans, addons = list(plans), list(addons)
    discountable = sum(plan.price for plan in plans if plan.kind == ParticipationPlan.KIND_MODE)
    discountable += sum(line.addon.price * line.quantity for line in addons if line.addon.discountable)
    full_price = sum(plan.price for plan in plans if plan.kind == ParticipationPlan.KIND_WORKSHOP)
    full_price += sum(line.addon.price * line.quantity for line in addons if not line.addon.discountable)
    return Quote(
        total=discountable + full_price, payable=int(apply_discount(discountable, discount)) + full_price
    )


@dataclass(frozen=True)
class Allocation:
    """How an order's payable amount splits over what it bought: the mode of attendance (0 without one) and each
    add-on line, by add-on id. Workshops are always paid in full, so they make up the rest."""

    mode: int
    addons: dict[int, int]


def allocate(
    plans: Iterable[ParticipationPlan], discount: Discount | None = None, addons: Iterable[AddonLine] = ()
) -> Allocation:
    """Splits `quote(...)`'s discount over the discounted items, so the parts add up to exactly what was paid.

    A fixed amount comes off the mode of attendance first, then off the discountable add-ons in order: it is what the
    code was for. A percentage comes off every discounted item alike, any rounding Rial going to the first one.
    """
    plans, addons = list(plans), list(addons)
    modes = [plan for plan in plans if plan.kind == ParticipationPlan.KIND_MODE]
    # (key, full price) of every discounted item, the mode first. One basket has at most one mode of attendance.
    items = [('mode', plan.price) for plan in modes]
    items += [(line.addon.pk, line.addon.price * line.quantity) for line in addons if line.addon.discountable]
    full = sum(price for _, price in items)
    reduction = full - int(apply_discount(full, discount))

    paid = dict(items)
    if discount is not None and int(discount.amount):
        for key, price in items:
            taken = min(price, reduction)
            paid[key] -= taken
            reduction -= taken
    elif items and reduction:
        shares = {key: reduction * price // full for key, price in items}
        shares[items[0][0]] += reduction - sum(shares.values())
        for key, share in shares.items():
            paid[key] -= share

    addon_paid = {line.addon.pk: line.addon.price * line.quantity for line in addons if not line.addon.discountable}
    addon_paid.update({key: amount for key, amount in paid.items() if key != 'mode'})
    return Allocation(mode=paid.get('mode', 0), addons=addon_paid)


def scale(
    allocation: Allocation, workshops: int, actual: int, full_price_addons: Iterable[int] = ()
) -> Allocation:
    """`allocation` adjusted so the order adds up to `actual`, what the bank really took, when today's prices or codes
    give another total.

    Workshops and the add-ons in `full_price_addons` (not discountable) were paid in full, so they keep their price and
    the difference goes to the discounted items alone: that is where an edited discount code or price shows. Only when
    that cannot work (the full-price items alone come to more than was paid, or nothing was discounted) is the whole
    order rescaled proportionally. Rounding Rial go to the mode, or the first add-on without one.
    """
    full_price_addons = set(full_price_addons)
    fixed = workshops + sum(amount for key, amount in allocation.addons.items() if key in full_price_addons)
    discounted = {'mode': allocation.mode} if allocation.mode else {}
    discounted.update({key: amount for key, amount in allocation.addons.items() if key not in full_price_addons})
    if discounted and actual >= fixed:
        scaled = _proportional(discounted, actual - fixed)
        addons = {key: scaled.get(key, amount) for key, amount in allocation.addons.items()}
        return Allocation(mode=scaled.get('mode', 0), addons=addons)

    everything = {'mode': allocation.mode, **allocation.addons, 'workshops': workshops}
    scaled = _proportional(everything, actual)
    return Allocation(mode=scaled['mode'], addons={key: scaled[key] for key in allocation.addons})


def _proportional(parts: dict, total: int) -> dict:
    """`parts` rescaled to add up to `total`, the rounding Rial going to the first part (the mode when present)."""
    current = sum(parts.values())
    if current == total:
        return dict(parts)
    if current == 0:
        scaled = {key: 0 for key in parts}
    else:
        scaled = {key: amount * total // current for key, amount in parts.items()}
    first = next(iter(parts))
    scaled[first] += total - sum(scaled.values())
    return scaled


def group_discount_percentage(participants: int) -> int:
    return next((percent for size, percent in GROUP_DISCOUNT_TIERS if participants >= size), 0)


def group_quote(plan: ParticipationPlan, participants: int, discount: Discount | None = None) -> Quote:
    """One mode of attendance bought for `participants` people: the group tier first, then the code."""
    each = plan.price - plan.price * group_discount_percentage(participants) / 100
    each = int(apply_discount(each, discount))
    return Quote(total=plan.price * participants, payable=each * participants)


# --- Mode changes (payment.mode_changes) ---------------------------------------------------------------------------


def mode_price(plan: ParticipationPlan, discount: Discount | None) -> int:
    """What a mode of attendance costs under a discount on its own, as checkout would price it."""
    return int(apply_discount(plan.price, discount))


def cautious_mode_price(
    plan: ParticipationPlan, discount: Discount | None, *, original_paid: int, original_price: int
) -> int:
    """What a mode of attendance costs a participant moving to it, never less than either way of reading their
    discount: the code as it is today (`mode_price`), or the share of the full price they really paid for their first
    plan. A code edited after payment, or a price edited since, can then only make the move dearer, not cheaper: the
    organisers never lose, and a participant who loses out is put right by hand. Never above the full price."""
    if original_price <= 0:
        return plan.price
    ratio = min(original_paid, original_price)  # paid share of the original plan, at most all of it
    by_share = -(-plan.price * ratio // original_price)  # rounded up
    return max(mode_price(plan, discount), by_share)


def addon_paid(addon: PlanAddon, quantity: int, discount: Discount | None) -> int:
    """What units of an add-on cost when bought under `discount`, for refunding them.

    A fixed-amount discount is taken off the mode of attendance it was bought with, never off the add-ons, so it does
    not count twice. A percentage applies to a discountable add-on as it does at checkout.
    """
    total = addon.price * quantity
    if discount is None or not addon.discountable or int(discount.amount):
        return total
    return int(apply_discount(total, discount))
