from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    UserCreationForm,
    PasswordResetForm,
)
from django.core.cache import cache
from django.db.models.functions import Lower, Trim

from .models import EmailVerification

User = get_user_model()

# =========================================
# CENTRAL EMAIL VALIDATION
# =========================================

DUPLICATE_EMAIL_MESSAGE = (
    "An account is already associated with this "
    "email address. Please use a different email "
    "address or sign in to your existing account."
)


def email_already_registered(email, user_id=None):

    # Normalize the email address
    email = email.strip().casefold()

    if not email:
        return False

    # Search all registered accounts,
    # including administrators and inactive users
    users = User.objects.annotate(
        normalized_email=Lower(Trim("email"))
    ).filter(
        normalized_email=email
    )

    # Exclude the current account when editing
    if user_id is not None:

        users = users.exclude(pk=user_id)

    return users.exists()


def validate_unique_email(email, user_id=None):

    # Normalize the submitted email
    email = email.strip().casefold()

    # Reject an already registered email address
    if email_already_registered(email, user_id):

        raise forms.ValidationError(
            DUPLICATE_EMAIL_MESSAGE
        )

    return email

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

# =========================================
# STUDENT REGISTRATION FORM
# =========================================

class RegistrationForm(UserCreationForm):

    # Require an email address during registration
    email = forms.EmailField(
        required=True,
        max_length=254,
        label="Email address"
    )

    class Meta(UserCreationForm.Meta):

        model = User

        fields = (
            "username",
            "email",
            "password1",
            "password2",
        )
    
        # Prevent changing an email to one belonging
    # to another registered account
    def clean_email(self):

        return validate_unique_email(
            self.cleaned_data["email"],
            user_id=self.instance.pk
        )

    def clean_email(self):

        # Validate email before creating the account
        return validate_unique_email(
            self.cleaned_data["email"]
        )