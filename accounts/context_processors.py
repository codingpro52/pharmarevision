from .study_activity import (
    get_study_streak,
    get_weekly_study_activity,
)

import math

from django.utils import timezone

from .access import get_access_summary


# =========================================
# GLOBAL STUDENT STUDY ACTIVITY
# =========================================

def student_study_streak(request):

    # Do not calculate activity for visitors
    if not request.user.is_authenticated:
        return {}

    # Retrieve the student's weekly activity
    weekly_activity = get_weekly_study_activity(
        request.user
    )

    # Make study statistics available on every page
    return {
        "nav_study_streak": get_study_streak(
            request.user
        ),

        "nav_weekly_days": weekly_activity["days"],

        "nav_active_days": weekly_activity["active_days"],

        "nav_studied_today": weekly_activity["studied_today"],
    }

# =========================================
# GLOBAL MEMBERSHIP INFORMATION
# =========================================

def membership_status(request):

    # Do not retrieve membership information
    # for anonymous visitors
    if not request.user.is_authenticated:

        return {}

    # Retrieve the student's current access status
    access = get_access_summary(request.user)

    remaining_seconds = 0

    # Calculate the remaining access duration
    if access["has_access"] and access["expires_at"]:

        remaining_seconds = max(
            0,
            math.ceil(
                (
                    access["expires_at"] - timezone.now()
                ).total_seconds()
            )
        )

    # Make membership information available
    # throughout the website
    return {

        "nav_membership": access,

        "membership_remaining_seconds": remaining_seconds,

    }