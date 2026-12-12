from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models

from core.models import Event, UniqueUploadPath, Workshop
from spotplayer.models import SpotPlayerCourse, SpotPlayerLicense


class ParticipantInfo(models.Model):
    """A participant's profile. Each registration snapshots it (Participation.info), so the profile can change later
    without rewriting what was true when they paid."""

    GENDER_CHOICES = (
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other')
    )
    GRADE_CHOICES = (
        ('S', 'School Student'),
        ('B', 'Bachelor'),
        ('M', 'Master'),
        ('P', 'PhD'),
    )

    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)
    national_code = models.CharField(max_length=10, blank=True)
    phone_number = models.CharField(max_length=15, blank=True)
    city = models.CharField(max_length=100, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, default='M', choices=GENDER_CHOICES)
    university = models.CharField(max_length=100, blank=True)
    major = models.CharField(max_length=100, blank=True)
    job = models.CharField(max_length=100, blank=True)
    is_open_to_work = models.BooleanField(default=False)
    fields_of_interest = models.TextField(blank=True)
    grade = models.CharField(max_length=1, blank=True, choices=GRADE_CHOICES)
    introduction_method = models.TextField(blank=True)
    linkedin = models.CharField(max_length=100, blank=True)
    github = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f'{self.first_name} {self.last_name} - {self.national_code}'


class Participant(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    info = models.ForeignKey(ParticipantInfo, on_delete=models.SET_NULL, null=True, blank=True)
    # Shared with friends, who enter it at checkout (PaymentRequest.referrer). Created the first time the participant
    # opens their referral card (participant.services.get_or_create_referral_code), so older accounts have none.
    referral_code = models.CharField(max_length=12, unique=True, null=True, blank=True)

    def __str__(self):
        if self.info:
            return f'{self.info.first_name} {self.info.last_name} - {self.user.email}'
        else:
            return f'NO INFO - user: {self.user}'


class ModeOfAttendance(models.Model):
    name = models.CharField(max_length=50)
    is_national_code_required = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.name}'


class ParticipationPlan(models.Model):
    """Something a participant can buy for an edition: a mode of attendance (`M`) or a workshop (`W`). Prices are
    in Rial."""

    KIND_WORKSHOP = 'W'
    KIND_MODE = 'M'
    KIND_CHOICES = (
        (KIND_WORKSHOP, 'Workshop'),
        (KIND_MODE, 'Mode of Attendance')
    )

    price = models.IntegerField(default=0)
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    kind = models.CharField(max_length=1, choices=KIND_CHOICES)
    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, null=True, blank=True)
    mode_of_attendance = models.ForeignKey(ModeOfAttendance, on_delete=models.CASCADE, null=True, blank=True)
    spotplayer_course = models.ForeignKey(SpotPlayerCourse, on_delete=models.SET_NULL, null=True, blank=True)
    is_open = models.BooleanField(
        default=True,
        help_text='Whether it can be bought right now. Close a plan instead of deleting it.',
    )
    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Maximum number of registrations; empty for no limit. Checked at checkout.',
    )

    # Mode of attendance only: whether participants registered for this plan may change it themselves
    # (payment.mode_changes). An upgrade moves to a dearer plan, a downgrade to a cheaper or equal one. Both are off
    # until an organiser turns them on.
    allow_mode_upgrade = models.BooleanField(
        default=False,
        help_text='Mode of attendance only: participants registered for this plan can upgrade to a dearer open mode '
        'of attendance of the edition, paying the difference.',
    )
    allow_mode_downgrade = models.BooleanField(
        default=False,
        help_text='Mode of attendance only: participants registered for this plan can downgrade to a cheaper open mode '
        'of attendance of the edition; the organisers refund the difference by hand.',
    )

    # What happens to this plan's add-ons when a participant changes their mode of attendance away from it
    # (payment.mode_changes).
    ADDONS_REFUND = 'refund'
    ADDONS_KEEP = 'keep'
    ADDONS_BLOCK = 'block'
    ADDONS_ON_MODE_CHANGE_CHOICES = (
        (ADDONS_REFUND, 'Refund them: they are removed and their price is added to the refund'),
        (ADDONS_KEEP, 'Keep them, without a refund'),
        (ADDONS_BLOCK, 'Block the change: holders of an add-on must ask the organisers'),
    )
    addons_on_mode_change = models.CharField(
        max_length=10,
        choices=ADDONS_ON_MODE_CHANGE_CHOICES,
        # Keep by default: refunding add-ons costs the organisers money, so it is an opt-in per plan.
        default=ADDONS_KEEP,
        help_text="Mode of attendance only: what happens to this plan's add-ons when a participant leaves it for "
        'another mode of attendance.',
    )

    def __str__(self):
        return f'{self.event} - {self.workshop if self.kind == self.KIND_WORKSHOP else self.mode_of_attendance}'


class PlanAddon(models.Model):
    """An optional extra sold with a plan, such as lunch or a parking spot, in quantities. It is bought with its plan
    or later by someone who already holds the plan. Prices are in Rial."""

    plan = models.ForeignKey(ParticipationPlan, on_delete=models.CASCADE, related_name='addons')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price = models.PositiveIntegerField(help_text='Rial, per unit.')
    discountable = models.BooleanField(
        default=False,
        help_text='Whether discount codes apply to it. Off: it is always paid in full, like a workshop.',
    )
    is_open = models.BooleanField(
        default=True,
        help_text='Whether it can be bought right now. Close an add-on instead of deleting it.',
    )
    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Units that can be sold in total; empty for no limit. Checked at checkout.',
    )
    max_per_participant = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text='Most units one participant can hold, across all their purchases.',
    )

    class Meta:
        ordering = ('plan_id', 'id')

    def __str__(self):
        return f'{self.plan} - {self.name}'


class AddonPurchase(models.Model):
    """Units of an add-on that a participant has paid for: one row per add-on in a fulfilled payment."""

    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name='addon_purchases')
    # PROTECT: an add-on that has been sold is closed, never deleted, so what was paid for stays on record.
    addon = models.ForeignKey(PlanAddon, on_delete=models.PROTECT, related_name='purchases')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    # Empty for units an organiser added by hand in the admin.
    payment = models.ForeignKey(
        'payment.PaymentRequest', on_delete=models.SET_NULL, null=True, blank=True, related_name='addon_purchases'
    )
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.participant} - {self.addon} × {self.quantity}'


class Participation(models.Model):
    participant = models.ForeignKey(Participant, on_delete=models.CASCADE)
    info = models.ForeignKey(ParticipantInfo, on_delete=models.SET_NULL, null=True, blank=True)
    plan = models.ForeignKey(ParticipationPlan, on_delete=models.CASCADE)
    date = models.DateTimeField(auto_now_add=True)
    spotplayer_license = models.ForeignKey(SpotPlayerLicense, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f'{self.participant} - {self.plan}'


class ParticipationAttachment(models.Model):
    participation = models.ForeignKey(Participation, on_delete=models.CASCADE)
    attachment = models.FileField(upload_to=UniqueUploadPath('participation'), null=True, blank=True)
    description = models.TextField(blank=True)
    date = models.DateTimeField(auto_now_add=True)


class CV(models.Model):
    """A participant's CV for one edition. Every edition collects its own: a CV sent to one edition is never shown to
    or reused by another, so the next edition starts with none. Deleting a row deletes its file (participant.signals).
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cvs')
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name='cvs')
    # Private: `cv/` is not in common.storage.PUBLIC_PREFIXES, so it is only ever served by signed, expiring URLs.
    file = models.FileField(upload_to=UniqueUploadPath('cv'))
    # As uploaded; the stored object has a random name. Shown back to the participant and the organisers.
    file_name = models.CharField(max_length=255)
    size = models.PositiveIntegerField(help_text='Bytes.')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'CV'
        verbose_name_plural = 'CVs'
        constraints = [models.UniqueConstraint(fields=('user', 'event'), name='unique_cv_per_user_event')]

    def __str__(self):
        return f'CV of {self.user.email} - {self.event}'
