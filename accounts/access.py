
from django.utils import timezone

from .models import (
    EmailVerification,
    FreeTrial,
    PremiumAccess,
    TrialSettings,
)

from datetime import timedelta

from django.db import transaction
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError


# =========================================
# CHECK WHETHER EMAIL IS VERIFIED
# =========================================

def has_verified_email(user):

    # Reject anonymous and inactive accounts
    if not user.is_authenticated or not user.is_active:

        return False

    # Reject accounts without an email address
    if not user.email or not user.email.strip():

        return False

    # Confirm that the student's current email
    # matches their verified email address
    return EmailVerification.objects.filter(
        user=user,
        verified_email__iexact=user.email.strip(),
        verified_at__isnull=False
    ).exists()


# =========================================
# RETRIEVE FREE TRIAL CONFIGURATION
# =========================================

def get_trial_settings():

    # Retrieve the administrator's configuration
    return TrialSettings.objects.filter(
        pk=1
    ).first()


# =========================================
# RETRIEVE STUDENT ACCESS INFORMATION
# =========================================

def get_access_summary(user):

    # Default access information
    summary = {

        "has_access": False,

        "access_type": None,

        "status": "no_access",

        "plan_name": "No Active Membership",

        "starts_at": None,

        "expires_at": None,

        "trial_used": False,

        "trial_days": None,

        "can_start_trial": False,

    }


    # =====================================
    # CHECK ACCOUNT STATUS
    # =====================================

    if not user.is_authenticated:

        summary["status"] = "anonymous"

        return summary

    if not user.is_active:

        summary["status"] = "inactive_account"

        return summary


    # Use one timestamp throughout the calculation
    now = timezone.now()


    # =====================================
    # RETRIEVE STUDENT MEMBERSHIP
    # =====================================

    membership = (
        PremiumAccess.objects
        .select_related("plan")
        .filter(user=user)
        .first()
    )


    # =====================================
    # RETRIEVE STUDENT FREE TRIAL
    # =====================================

    trial = FreeTrial.objects.filter(
        user=user
    ).first()

    summary["trial_used"] = trial is not None


    # =====================================
    # CHECK ACTIVE PAID MEMBERSHIP
    # =====================================

    if (
        membership
        and not membership.is_revoked
        and membership.starts_at <= now
        and now < membership.expires_at
    ):

        summary.update({

            "has_access": True,

            "access_type": "paid",

            "status": "active_membership",

            "plan_name": (
                membership.plan.get_code_display()
                if membership.plan
                else "Administrator Granted Access"
            ),

            "starts_at": membership.starts_at,

            "expires_at": membership.expires_at,

        })

        return summary


    # =====================================
    # CHECK ACTIVE FREE TRIAL
    # =====================================

    if (
        trial
        and not trial.is_revoked
        and trial.starts_at <= now
        and now < trial.expires_at
    ):

        summary.update({

            "has_access": True,

            "access_type": "trial",

            "status": "active_trial",

            "plan_name": "Free Trial",

            "starts_at": trial.starts_at,

            "expires_at": trial.expires_at,

        })

        return summary


    # =====================================
    # CHECK INACTIVE PAID MEMBERSHIP
    # =====================================

    if membership:

        if membership.is_revoked:

            status = "membership_revoked"

        elif membership.starts_at > now:

            status = "membership_scheduled"

        else:

            status = "membership_expired"

        summary.update({

            "status": status,

            "plan_name": (
                membership.plan.get_code_display()
                if membership.plan
                else "Administrator Granted Access"
            ),

            "starts_at": membership.starts_at,

            "expires_at": membership.expires_at,

        })

        return summary


    # =====================================
    # CHECK PREVIOUS FREE TRIAL
    # =====================================

    if trial:

        if trial.is_revoked:

            status = "trial_revoked"

        elif trial.starts_at > now:

            status = "trial_scheduled"

        else:

            status = "trial_expired"

        summary.update({

            "status": status,

            "plan_name": "Free Trial",

            "starts_at": trial.starts_at,

            "expires_at": trial.expires_at,

        })

        # Existing trial records prevent repeated trials
        return summary


    # =====================================
    # CHECK FREE TRIAL AVAILABILITY
    # =====================================

    trial_settings = get_trial_settings()

    # No new trials if configuration is missing
    # or the administrator has disabled trials
    if not trial_settings or not trial_settings.is_enabled:

        summary["status"] = "trial_unavailable"

        return summary

    summary["trial_days"] = trial_settings.trial_days


    # =====================================
    # CHECK EMAIL VERIFICATION
    # =====================================

    if not has_verified_email(user):

        summary["status"] = "verification_required"

        return summary


    # =====================================
    # STUDENT IS ELIGIBLE FOR A FREE TRIAL
    # =====================================

    summary.update({

        "status": "trial_available",

        "can_start_trial": True,

    })

    return summary


# =========================================
# CHECK LEARNING PLATFORM ACCESS
# =========================================

def has_learning_access(user):

    return get_access_summary(user)["has_access"]


# =========================================
# SECURE FREE TRIAL ACTIVATION
# =========================================

@transaction.atomic
def activate_free_trial(user):

    # Reject anonymous or inactive accounts
    if not user.is_authenticated or not user.is_active:

        raise ValidationError(
            "You must have an active account "
            "to start a free trial."
        )

    # Lock the student record during activation
    # to reduce simultaneous activation attempts
    student = (
        get_user_model().objects
        .select_for_update()
        .get(pk=user.pk)
    )

    # Retrieve the student's current access status
    access = get_access_summary(student)

    # Prevent activation when the student
    # already has active learning access
    if access["has_access"]:

        raise ValidationError(
            "You already have active learning access."
        )

    # Prevent repeated free trials
    if access["trial_used"]:

        raise ValidationError(
            "You have already used your free trial."
        )

    # Require a verified email address
    if access["status"] == "verification_required":

        raise ValidationError(
            "Please verify your email address "
            "before starting your free trial."
        )

    # Check whether the student is eligible
    if not access["can_start_trial"]:

        raise ValidationError(
            "You are not currently eligible "
            "for a free trial."
        )

    # Retrieve the configured trial duration
    trial_days = access["trial_days"]

    # Calculate the activation and expiration times
    starts_at = timezone.now()

    expires_at = starts_at + timedelta(
        days=trial_days
    )

    # Create only one trial record per student
    trial, created = FreeTrial.objects.get_or_create(

        user=student,

        defaults={
            "starts_at": starts_at,
            "expires_at": expires_at,
            "is_revoked": False,
        }

    )

    # Do not extend an existing trial
    if not created:

        raise ValidationError(
            "You have already activated a free trial."
        )

    return trial