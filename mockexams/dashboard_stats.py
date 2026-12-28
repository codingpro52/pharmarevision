from django.db.models import (
    Avg,
    Count,
    F,
    IntegerField,
    Max,
    Q,
    Value,
)

from django.db.models.functions import (
    Cast,
    Coalesce,
    Floor,
    NullIf,
)

from django.utils import timezone

from .models import MockExamAttempt


# =========================================
# STUDENT MOCK EXAM DASHBOARD ANALYTICS
# =========================================

def get_mock_exam_summary(user):

    now = timezone.now()

    # Retrieve only the current student's examinations
    attempts = MockExamAttempt.objects.filter(
        user=user
    )

    # Include submitted, expired and overdue examinations
    # without changing database records from the dashboard
    finished_attempts = attempts.filter(

        Q(
            status__in=[
                MockExamAttempt.Status.SUBMITTED,
                MockExamAttempt.Status.EXPIRED,
            ]
        )

        |

        Q(
            status=MockExamAttempt.Status.IN_PROGRESS,
            expires_at__lte=now
        )

    ).annotate(

        # Count correct answers from saved question snapshots
        correct_count=Count(
            "questions",
            filter=Q(
                questions__selected_option_number=
                F("questions__correct_option_number")
            )
        ),

    ).annotate(

        # Calculate examination scores consistently
        # with the results and history pages
        score=Coalesce(

            Cast(

                Floor(
                    100.0 * F("correct_count") /
                    NullIf(F("total_questions"), 0)
                ),

                IntegerField()

            ),

            Value(0)

        )

    )

    # =====================================
    # OVERALL PERFORMANCE STATISTICS
    # =====================================

    statistics = finished_attempts.aggregate(

        completed_count=Count("pk"),

        average_score=Avg("score"),

        best_score=Max("score"),

    )

    # Round the average examination score
    average_score = statistics["average_score"]

    if average_score is not None:

        average_score = round(average_score)

    # =====================================
    # ACTIVE EXAMINATIONS
    # =====================================

    active_attempts = attempts.filter(

        status=MockExamAttempt.Status.IN_PROGRESS,

        expires_at__gt=now

    ).order_by("-started_at", "-id")

    active_count = active_attempts.count()

    latest_active_attempt = active_attempts.first()

    # =====================================
    # RECENT FINISHED EXAMINATIONS
    # =====================================

    recent_attempts = list(

        finished_attempts.order_by(
            "-started_at",
            "-id"
        )[:3]

    )

    for attempt in recent_attempts:

        # Treat overdue examinations as expired for display
        if attempt.status == MockExamAttempt.Status.IN_PROGRESS:

            attempt.dashboard_status = "Time expired"

        else:

            attempt.dashboard_status = (
                attempt.get_status_display()
            )
        # =====================================
    # MOCK EXAM SCORE TREND
    # =====================================

    mock_trend = None

    # Analyse the most recently attempted finished exam
    if recent_attempts:

        latest_exam = recent_attempts[0]

        # Retrieve the last ten finished attempts
        # belonging to the same examination
        trend_attempts = list(
            finished_attempts.filter(
                exam_id=latest_exam.exam_id
            ).order_by(
                "-started_at",
                "-id"
            )[:10]
        )

        # Display attempts from oldest to newest
        trend_attempts.reverse()

        trend_points = []

        chart_points = []

        total_attempts = len(trend_attempts)

        # Calculate chart coordinates
        for index, attempt in enumerate(trend_attempts):

            # Centre the point if only one attempt exists
            if total_attempts == 1:

                x = 334

            else:

                x = round(
                    48 + index * (
                        572 / (total_attempts - 1)
                    )
                )

            # Convert examination score into vertical position
            y = round(
                180 - attempt.score * 1.6
            )

            trend_points.append(f"{x},{y}")

            chart_points.append({
                "number": index + 1,
                "x": x,
                "y": y,
                "score": attempt.score,
                "date": attempt.started_at,
                "attempt_id": attempt.id,
            })

        # Compare the oldest and newest displayed scores
        first_score = trend_attempts[0].score

        latest_score = trend_attempts[-1].score

        score_change = latest_score - first_score

        # Prepare percentage grid lines
        chart_ticks = [
            {
                "value": value,
                "y": round(180 - value * 1.6),
            }
            for value in [0, 25, 50, 75, 100]
        ]

        # Prepare chart data for the dashboard
        mock_trend = {
            "exam_title": latest_exam.exam_title,
            "total_attempts": total_attempts,
            "first_score": first_score,
            "latest_score": latest_score,
            "score_change": score_change,
            "points": chart_points,
            "line": " ".join(trend_points),
            "ticks": chart_ticks,
        }
    # Return all dashboard statistics
    return {

        "completed_count": statistics["completed_count"],

        "average_score": average_score,

        "best_score": statistics["best_score"],

        "active_count": active_count,

        "latest_active_attempt": latest_active_attempt,

        "recent_attempts": recent_attempts,

        "mock_trend": mock_trend,

    }