from django.urls import path
from django.contrib.auth import views as auth_views
from . import views


urlpatterns = [
    # student registry 
    path("register/", views.register, name="register"),
    # Student login
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html"
        ),
        name="login"
    ),

    # Student logout
    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout"
    ),

    # Personal student dashboard
    path(
        "dashboard/",
        views.dashboard,
        name="dashboard"
    ),

    # Review an individual historical quiz attempt
    path(
        "attempt/<int:attempt_id>/",
        views.attempt_review,
        name="attempt_review"
    ),
    # Display the student's complete practice history
    path(
        "practice-history/",
        views.practice_history,
        name="practice_history"
    ),
    # Personal account settings
    path(
        "my-account/",
        views.my_account,
        name="my_account"
    ),

    # Secure password change
    path(
        "change-password/",
        views.AccountPasswordChangeView.as_view(),
        name="change_password"
    ),

    # Request an email verification link
    path(
        "send-verification-email/",
        views.send_verification_email,
        name="send_verification_email"
    ),

    # Confirm email ownership
    path(
        "verify-email/<str:token>/",
        views.verify_email,
        name="verify_email"
    ),

    # Request a password reset link
    path(
        "password-reset/",
        views.AccountPasswordResetView.as_view(),
        name="password_reset"
    ),

    # Password reset request confirmation
    path(
        "password-reset/done/",
        views.AccountPasswordResetDoneView.as_view(),
        name="password_reset_done"
    ),

    # Validate the token and set a new password
    path(
        "password-reset/confirm/<uidb64>/<token>/",
        views.AccountPasswordResetConfirmView.as_view(),
        name="password_reset_confirm"
    ),

    # Successful password reset
    path(
        "password-reset/complete/",
        views.AccountPasswordResetCompleteView.as_view(),
        name="password_reset_complete"
    ),
    # Free trial activation page
    path(
        "membership/trial/",
        views.trial_access,
        name="trial_access"
    ),

    # Public membership pricing page
    path(
        "pricing/",
        views.pricing,
        name="pricing"
    ),
    
        # Personal membership management page
    path(
        "membership/",
        views.my_membership,
        name="my_membership"
    ),
]