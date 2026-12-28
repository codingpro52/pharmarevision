from django.contrib import admin
from .models import (
    MembershipPlan,
    FreeTrial,
    PremiumAccess,
    TrialSettings,
)
# Register your models here.

# =========================================
# MEMBERSHIP PLAN ADMINISTRATION
# =========================================

@admin.register(MembershipPlan)
class MembershipPlanAdmin(admin.ModelAdmin):

    # Display available membership plans
    list_display = (
        "code",
        "price",
        "plan_duration",
        "monthly_price",
        "is_active",
        "updated_at",
    )

    # Allow prices to be edited directly
    # from the administration list
    list_editable = (
        "price",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    # Prevent changing an existing plan's identity
    def get_readonly_fields(self, request, obj=None):

        if obj:

            return self.readonly_fields + ("code",)

        return self.readonly_fields

    # Display membership duration
    @admin.display(description="Duration")
    def plan_duration(self, obj):

        return f"{obj.duration_months} month(s)"

    # Display equivalent monthly price
    @admin.display(description="Monthly Equivalent")
    def monthly_price(self, obj):

        return f"£{obj.monthly_equivalent}"


# =========================================
# FREE TRIAL ADMINISTRATION
# =========================================

@admin.register(FreeTrial)
class FreeTrialAdmin(admin.ModelAdmin):

    # Display student trial information
    list_display = (
        "user",
        "starts_at",
        "expires_at",
        "active_status",
        "is_revoked",
    )

    list_filter = (
        "is_revoked",
        "starts_at",
        "expires_at",
    )

    search_fields = (
        "user__username",
        "user__email",
    )

    list_select_related = (
        "user",
    )

    # Prevent accidental changes to trial dates
    readonly_fields = (
        "user",
        "starts_at",
        "expires_at",
        "created_at",
    )

    ordering = (
        "-created_at",
    )

    # Trials will be created by our activation service
    def has_add_permission(self, request):

        return False

    # Preserve trial records to prevent repeated trials
    def has_delete_permission(self, request, obj=None):

        return False

    # Display whether a trial is currently active
    @admin.display(
        boolean=True,
        description="Active"
    )
    def active_status(self, obj):

        return obj.is_active


# =========================================
# PAID MEMBERSHIP ADMINISTRATION
# =========================================

@admin.register(PremiumAccess)
class PremiumAccessAdmin(admin.ModelAdmin):

    # Display student membership information
    list_display = (
        "user",
        "plan",
        "starts_at",
        "expires_at",
        "active_status",
        "is_revoked",
    )

    list_filter = (
        "plan",
        "is_revoked",
        "starts_at",
        "expires_at",
    )

    search_fields = (
        "user__username",
        "user__email",
    )

    raw_id_fields = (
        "user",
    )

    list_select_related = (
        "user",
        "plan",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = (
        "-created_at",
    )

    # Display whether membership is currently active
    @admin.display(
        boolean=True,
        description="Active"
    )
    def active_status(self, obj):

        return obj.is_active


# =========================================
# FREE TRIAL SETTINGS ADMINISTRATION
# =========================================

@admin.register(TrialSettings)
class TrialSettingsAdmin(admin.ModelAdmin):

    list_display = (
        "is_enabled",
        "trial_days",
        "updated_at",
    )

    readonly_fields = (
        "updated_at",
    )

    # Only allow one configuration record
    def has_add_permission(self, request):

        return (
            super().has_add_permission(request)
            and not TrialSettings.objects.exists()
        )

    # Prevent accidental deletion of trial settings
    def has_delete_permission(self, request, obj=None):

        return False
