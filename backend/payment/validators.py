"""Bank details a participant gives for a refund the organisers pay by hand. Each normaliser accepts Persian or Arabic
digits, spaces and dashes, and returns the canonical form or raises a 400 with a specific code."""

import re

from rest_framework import serializers

from participant.validators import DIGITS

_SEPARATORS = re.compile(r'[\s-]+')


def _clean(value: str) -> str:
    return _SEPARATORS.sub('', value.translate(DIGITS)).upper()


def normalize_card_number(value: str) -> str:
    """A 16-digit Iranian bank card number with a valid Luhn check digit."""
    value = _clean(value)
    if not re.fullmatch(r'[0-9]{16}', value) or not _luhn_valid(value):
        raise serializers.ValidationError('Card number is not valid.', code='invalid_card_number')
    return value


def normalize_iban(value: str) -> str:
    """An Iranian IBAN (Sheba): `IR` and 24 digits, with valid ISO 7064 mod-97 check digits. `IR` may be left out."""
    value = _clean(value)
    if re.fullmatch(r'[0-9]{24}', value):
        value = f'IR{value}'
    if not re.fullmatch(r'IR[0-9]{24}', value) or not _iban_valid(value):
        raise serializers.ValidationError('IBAN (Sheba) is not valid.', code='invalid_iban')
    return value


def _luhn_valid(number: str) -> bool:
    total = 0
    for index, digit in enumerate(int(d) for d in reversed(number)):
        if index % 2:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def _iban_valid(iban: str) -> bool:
    rearranged = iban[4:] + iban[:4]
    numeric = ''.join(str(int(char, 36)) for char in rearranged)
    return int(numeric) % 97 == 1
