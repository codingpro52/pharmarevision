
from datetime import timedelta

from django.utils import timezone

from django.db.models import Count

from django.db.models.functions import TruncDate

from questionbank.models import StudentAnswer

from mockexams.models import MockExamAnswerActivity


# =========================================
# COMBINED DAILY STUDY ACTIVITY
# =========================================

def get_daily_study_counts(
    user,
    start_date=None,
    end_date=None
):

    # Do not retrieve activity for anonymous visitors
    if not user.is_authenticated:

        return {}

    # Retrieve normal question bank activity
    practice_answers = StudentAnswer.objects.filter(
        attempt__user=user
    )

    # Retrieve mock examination activity
    mock_answers = MockExamAnswerActivity.objects.filter(
        question__attempt__user=user
    )

    # Apply the optional starting date
    if start_date is not None:

        practice_answers = practice_answers.filter(
            answered_at__date__gte=start_date
        )

        mock_answers = mock_answers.filter(
            study_day__gte=start_date
        )

    # Apply the optional ending date
    if end_date is not None:

        practice_answers = practice_answers.filter(
            answered_at__date__lte=end_date
        )

        mock_answers = mock_answers.filter(
            study_day__lte=end_date
        )

    # Group normal practice answers by date
    practice_records = (
        practice_answers.annotate(
            study_day=TruncDate("answered_at")
        ).values(
            "study_day"
        ).annotate(
            total=Count("id")
        ).order_by()
    )

    # Group mock exam activity by date
    mock_records = (
        mock_answers.values(
            "study_day"
        ).annotate(
            total=Count("id")
        ).order_by()
    )

    # Store the combined daily activity
    daily_counts = {}

    # Add normal question bank activity
    for record in practice_records:

        day = record["study_day"]

        daily_counts[day] = record["total"]

    # Add mock examination activity
    for record in mock_records:

        day = record["study_day"]

        daily_counts[day] = (
            daily_counts.get(day, 0) +
            record["total"]
        )

    return daily_counts


# =========================================
# CALCULATE STUDENT STUDY STREAK
# =========================================

def get_study_streak(user):

    if not user.is_authenticated:

        return 0

    today = timezone.localdate()

    # Retrieve dates containing either practice
    # or mock examination activity
    study_dates = set(
        get_daily_study_counts(
            user,
            end_date=today
        )
    )

    current_date = today

    streak = 0

    # Preserve yesterday's streak if the student
    # has not started studying today
    if current_date not in study_dates:

        current_date -= timedelta(days=1)

    # Count consecutive active study days
    while current_date in study_dates:

        streak += 1

        current_date -= timedelta(days=1)

    return streak


# =========================================
# WEEKLY STUDY ACTIVITY FOR NAVBAR
# =========================================

def get_weekly_study_activity(user):

    today = timezone.localdate()

    # Identify Monday of the current calendar week
    week_start = today - timedelta(
        days=today.weekday()
    )

    # Retrieve combined activity for this week
    daily_counts = get_daily_study_counts(
        user,
        start_date=week_start,
        end_date=today
    )

    weekly_days = []

    # Generate all seven days of the week
    for offset in range(7):

        day = week_start + timedelta(
            days=offset
        )

        weekly_days.append({

            "date": day,

            "label": day.strftime("%a")[0],

            "is_active": daily_counts.get(day, 0) > 0,

            "is_today": day == today,

            "is_future": day > today,

        })

    # Return information used by the navbar
    return {

        "days": weekly_days,

        "active_days": len(daily_counts),

        "studied_today": daily_counts.get(today, 0) > 0,

    }
