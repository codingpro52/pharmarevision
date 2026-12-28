from django import forms
from django.contrib.auth import get_user_model
from .models import EmailVerification

from django.contrib.auth.forms import PasswordResetForm
from django.core.cache import cache
# Retrieve the project's user model
User = get_user_model()


# =========================================
# PERSONAL ACCOUNT DETAILS FORM
# =========================================

class AccountDetailsForm(forms.ModelForm):

    # Allow students to provide an email address
    email = forms.EmailField(
        required=False,
        max_length=254
    )

    # Require password confirmation for email changes
    current_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password"}
        ),
        help_text="Required when changing your email address."
    )

    class Meta:

        model = User

        # Only allow these personal details to be edited
        fields = [
            "first_name",
            "last_name",
            "email",
        ]

    # Validate changes to the email address
    def clean(self):

        cleaned_data = super().clean()

        email = cleaned_data.get("email")

        current_password = cleaned_data.get(
            "current_password", ""
        )

        if email is not None and email != self.instance.email:

            # Confirm the student's identity
            if not self.instance.check_password(current_password):

                self.add_error(
                    "current_password",
                    "Enter your current password to change your email."
                )

            # Prevent students from claiming an already verified email
            if email and EmailVerification.objects.filter(
                verified_email=email.strip().casefold()
            ).exclude(
                user_id=self.instance.pk
            ).exists():

                self.add_error(
                    "email",
                    "This email address is already in use."
                )

        return cleaned_data
    

# =========================================
# VERIFIED EMAIL PASSWORD RECOVERY
# =========================================

def can_recover_password(user):

    # Restrict password recovery to active student accounts
    if (
        not user.is_active
        or not user.has_usable_password()
        or user.is_staff
        or user.is_superuser
        or not user.email
    ):
        return False

    # Confirm that the current email address is verified
    return EmailVerification.objects.filter(
        user=user,
        verified_email=user.email.strip().casefold(),
        verified_at__isnull=False
    ).exists()


class VerifiedPasswordResetForm(PasswordResetForm):

    # Retrieve the account that owns the verified email
    def get_users(self, email):

        normalized_email = email.strip().casefold()

        verification = (
            EmailVerification.objects
            .select_related("user")
            .filter(
                verified_email=normalized_email,
                verified_at__isnull=False
            )
            .first()
        )

        # Do not send emails to unverified addresses
        if not verification:
            return

        user = verification.user

        # Ensure the email still belongs to this account
        if user.email.strip().casefold() != normalized_email:
            return

        if not can_recover_password(user):
            return

        # Limit reset emails to one request per minute
        cooldown_key = f"password-reset:{user.pk}"

        if not cache.add(cooldown_key, True, timeout=60):
            return

        # Return the eligible student account
        yield user