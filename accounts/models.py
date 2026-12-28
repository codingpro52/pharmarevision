from django.db import models
from django.conf import settings
# Create your models here.
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator


# =========================================
# EMAIL VERIFICATION
# =========================================

class EmailVerification(models.Model):

    # Link verification records to individual accounts
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_verification"
    )

    # Store the verified email address
    # Only one account can verify the same address
    verified_email = models.CharField(
        max_length=512,
        unique=True,
        null=True,
        blank=True
    )

    # Record when verification was completed
    verified_at = models.DateTimeField(
        null=True,
        blank=True
    )

    # Email address currently awaiting verification
    pending_email = models.CharField(
        max_length=512,
        blank=True
    )

    # Store the hashed token, not the original token
    token_digest = models.CharField(
        max_length=64,
        blank=True
    )

    # Record when the verification email was requested
    sent_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"Email verification: {self.user.username}"
    




# =========================================
# MEMBERSHIP SUBSCRIPTION PLANS
# =========================================

class MembershipPlan(models.Model):

    # Available membership types
    class PlanType(models.TextChoices):

        MONTHLY = "monthly", "Monthly"

        THREE_MONTHS = "three_months", "Three Months"

        SIX_MONTHS = "six_months", "Six Months"

        ANNUAL = "annual", "Annual"


    # Unique identifier for each membership plan
    code = models.CharField(
        max_length=20,
        choices=PlanType.choices,
        unique=True
    )

    # Membership price in British pounds
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"))
        ]
    )

    # Whether students can purchase this plan
    is_active = models.BooleanField(
        default=True
    )

    # Record creation and modification dates
    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )


    class Meta:

        ordering = ["price"]

        verbose_name = "Membership Plan"

        verbose_name_plural = "Membership Plans"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="positive_membership_plan_price"
            )
        ]


    # =====================================
    # MEMBERSHIP DURATION
    # =====================================

    @property
    def duration_months(self):

        durations = {
            "monthly": 1,
            "three_months": 3,
            "six_months": 6,
            "annual": 12,
        }

        return durations[self.code]


    # =====================================
    # EQUIVALENT MONTHLY PRICE
    # =====================================

    @property
    def monthly_equivalent(self):

        return (
            self.price / self.duration_months
        ).quantize(Decimal("0.01"))


    def __str__(self):

        return (
            f"{self.get_code_display()} "
            f"- £{self.price}"
        )
    
# =========================================
# STUDENT FREE TRIAL
# =========================================

class FreeTrial(models.Model):

    # Each student can have only one trial record
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="free_trial"
    )

    # Date and time when the trial begins
    starts_at = models.DateTimeField(
        default=timezone.now
    )

    # Date and time when the trial expires
    expires_at = models.DateTimeField()

    # Allow administrators to revoke trial access
    is_revoked = models.BooleanField(
        default=False
    )

    # Record when the trial was created
    created_at = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:

        verbose_name = "Free Trial"

        verbose_name_plural = "Free Trials"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    expires_at__gt=models.F("starts_at")
                ),
                name="valid_free_trial_dates"
            )
        ]


    # =====================================
    # CHECK WHETHER TRIAL IS ACTIVE
    # =====================================

    @property
    def is_active(self):

        now = timezone.now()

        return (
            not self.is_revoked
            and self.starts_at <= now
            and now < self.expires_at
        )


    def __str__(self):

        return f"{self.user.username} - Free Trial"
    
# =========================================
# STUDENT PAID MEMBERSHIP ACCESS
# =========================================

class PremiumAccess(models.Model):

    # Student receiving membership access
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="premium_access"
    )

    # Membership plan selected by the student
    # Optional for administrator-granted access
    plan = models.ForeignKey(
        MembershipPlan,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="memberships"
    )

    # Membership starting date
    starts_at = models.DateTimeField(
        default=timezone.now
    )

    # Membership expiration date
    expires_at = models.DateTimeField()

    # Allow administrators to revoke access
    is_revoked = models.BooleanField(
        default=False
    )

    # Record creation and modification dates
    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )


    class Meta:

        verbose_name = "Premium Access"

        verbose_name_plural = "Premium Access Records"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    expires_at__gt=models.F("starts_at")
                ),
                name="valid_premium_access_dates"
            )
        ]


    # =====================================
    # CHECK WHETHER MEMBERSHIP IS ACTIVE
    # =====================================

    @property
    def is_active(self):

        now = timezone.now()

        return (
            not self.is_revoked
            and self.starts_at <= now
            and now < self.expires_at
        )


    def __str__(self):

        return f"{self.user.username} - Premium Access"
    

# =========================================
# FREE TRIAL CONFIGURATION
# =========================================

class TrialSettings(models.Model):

    # Allow only one trial configuration record
    id = models.PositiveSmallIntegerField(
        primary_key=True,
        default=1,
        editable=False
    )

    # Determine whether free trials are available
    is_enabled = models.BooleanField(
        default=True
    )

    # Number of days provided to new trial users
    trial_days = models.PositiveSmallIntegerField(
        default=3,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(30)
        ]
    )

    # Record the most recent configuration change
    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:

        verbose_name = "Trial Settings"

        verbose_name_plural = "Trial Settings"

        constraints = [

            # Prevent multiple configuration records
            models.CheckConstraint(
                condition=models.Q(id=1),
                name="single_trial_settings_record"
            ),

            # Prevent invalid trial durations
            models.CheckConstraint(
                condition=models.Q(
                    trial_days__gte=1,
                    trial_days__lte=30
                ),
                name="valid_trial_duration"
            ),

        ]

    def __str__(self):

        return "Free Trial Configuration"