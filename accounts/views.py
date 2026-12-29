from django.contrib.auth.views import (
    PasswordResetView,
    PasswordResetDoneView,
    PasswordResetConfirmView,
    PasswordResetCompleteView,
)

from django.shortcuts import render, get_object_or_404, redirect
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import (
    Count, Q, F, Case, When, Value, IntegerField
)
from django.db.models.functions import TruncDate, Cast, Floor
from django.utils import timezone
from django.core.paginator import Paginator

from questionbank.models import (
    QuizAttempt,
    StudentAnswer,
    BookmarkedQuestion,
    Question,
)

from django.contrib import messages
from .forms import (
    RegistrationForm,
    AccountDetailsForm,
    VerifiedPasswordResetForm,
    can_recover_password,
    email_already_registered,
    DUPLICATE_EMAIL_MESSAGE,
)

from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy

import hashlib
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction, IntegrityError
from django.urls import reverse
from django.views.decorators.http import (
    require_POST,
    require_http_methods
)

from .models import EmailVerification
from mockexams.dashboard_stats import get_mock_exam_summary

from .study_activity import (
    get_study_streak,
    get_daily_study_counts,
)

from django.core.exceptions import ValidationError

from django.views.decorators.cache import never_cache

from django.views.decorators.http import require_http_methods

from .access import (
    get_access_summary,
    activate_free_trial,
)
from decimal import Decimal, ROUND_HALF_UP

from .models import MembershipPlan

from .access import get_access_summary, get_trial_settings



# Allow new students to create an account

# =========================================
# SECURE STUDENT REGISTRATION
# =========================================

def register(request):

    # Redirect authenticated users
    if request.user.is_authenticated:

        return redirect("home")

    if request.method == "POST":

        form = RegistrationForm(request.POST)

        if form.is_valid():

            try:

                # Save the account securely
                with transaction.atomic():

                    form.save()

            except IntegrityError:

                # Handle simultaneous registrations
                if email_already_registered(
                    form.cleaned_data["email"]
                ):

                    form.add_error(
                        "email",
                        DUPLICATE_EMAIL_MESSAGE
                    )

                else:

                    raise

            else:

                return redirect("login")

    else:

        form = RegistrationForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form}
    )
# =========================================
# PERSONAL STUDENT DASHBOARD
# =========================================

@login_required
def dashboard(request):

    # Identify the currently logged-in student
    student = request.user

    # Retrieve the student's quiz attempts
    attempts = QuizAttempt.objects.filter(
        user=student
    )

    # Retrieve all submitted answers
    student_answers = StudentAnswer.objects.filter(
        attempt__user=student
    )


    # =====================================
    # OVERALL PERFORMANCE
    # =====================================

    total_answered = student_answers.count()

    total_correct = student_answers.filter(
        is_correct=True
    ).count()

    total_incorrect = total_answered - total_correct

    # Calculate overall accuracy
    overall_accuracy = (
        round(total_correct / total_answered * 100)
        if total_answered else 0
    )

    # Count completed quiz attempts
    completed_quizzes = attempts.filter(
        status="completed"
    ).count()

    # Count permanent bookmarks
    total_bookmarks = BookmarkedQuestion.objects.filter(
        user=student
    ).count()


    # =====================================
    # QUIZ ATTEMPT STATISTICS
    # =====================================

    attempt_stats = attempts.select_related(
        "subtopic",
        "subtopic__topic"
    ).annotate(

        answered_count=Count("answers"),

        correct_count=Count(
            "answers",
            filter=Q(answers__is_correct=True)
        )
    )

    # Retrieve unfinished practice sessions
    unfinished_attempts = list(
        attempt_stats.filter(
            status="in_progress"
        ).order_by("-updated_at")
    )

    # Calculate progress for unfinished quizzes
    for attempt in unfinished_attempts:

        attempt.progress = (
            round(
                attempt.answered_count /
                attempt.total_questions * 100
            )
            if attempt.total_questions else 0
        )


    # =====================================
    # RECENT ACTIVITY
    # =====================================

    recent_attempts = list(
        attempt_stats.order_by("-updated_at")[:5]
    )

    # Calculate scores for recent attempts
    for attempt in recent_attempts:

        attempt.score = (
            attempt.correct_count * 100 //
            attempt.total_questions
            if attempt.total_questions else 0
        )


    # =====================================
    # TOPIC PERFORMANCE
    # =====================================

    topic_performance = list(
        student_answers.values(
            "attempt__subtopic__topic__name"
        ).annotate(

            answered=Count("id"),

            correct=Count(
                "id",
                filter=Q(is_correct=True)
            )

        ).order_by("attempt__subtopic__topic__name")
    )

    # Calculate accuracy for each topic
    for topic in topic_performance:

        topic["accuracy"] = (
            round(topic["correct"] / topic["answered"] * 100)
            if topic["answered"] else 0
        )


    # =====================================
    # PERFORMANCE HISTORY
    # =====================================

    performance_history = list(
        attempt_stats.filter(
            status="completed"
        ).order_by("-ended_at")[:5]
    )

    for attempt in performance_history:

        attempt.score = (
            attempt.correct_count * 100 //
            attempt.total_questions
            if attempt.total_questions else 0
        )

    # Display oldest to newest
    performance_history.reverse()


    # =====================================
    # STUDY STREAK
    # =====================================


    # Calculate the combined question bank
    # and mock examination study streak
    study_streak = get_study_streak(student)


    # =====================================
    # SUBTOPIC PERFORMANCE
    # =====================================

    # Group submitted answers by individual subtopic
    subtopic_performance = list(
        student_answers.values(
            "attempt__subtopic_id",
            "attempt__subtopic__name",
            "attempt__subtopic__topic__name"
        ).annotate(

            answered=Count("id"),

            correct=Count(
                "id",
                filter=Q(is_correct=True)
            )

        ).order_by()
    )

    # Calculate accuracy for every subtopic
    for item in subtopic_performance:

        item["accuracy"] = round(
            item["correct"] / item["answered"] * 100
        )

        # Assign performance categories
        if item["answered"] < 10:

            item["level"] = "building"
            item["level_label"] = "More practice needed"

        elif item["accuracy"] >= 80:

            item["level"] = "strong"
            item["level_label"] = "Strong"

        elif item["accuracy"] >= 60:

            item["level"] = "developing"
            item["level_label"] = "Developing"

        else:

            item["level"] = "weak"
            item["level_label"] = "Needs attention"

    # Display lower-accuracy subtopics first
    subtopic_performance.sort(
        key=lambda item: item["accuracy"]
    )


    # =====================================
    # WEEKLY STUDY ACTIVITY
    # =====================================

    # Calculate the last seven calendar days
    today = timezone.localdate()

    week_start = today - timedelta(days=6)

    # Count answers submitted on each day
        # Retrieve combined practice and mock exam activity
    daily_counts = get_daily_study_counts(
        student,
        start_date=week_start,
        end_date=today
    )

    weekly_activity = []

    # Include all seven days, even inactive days
    for offset in range(7):

        day = week_start + timedelta(days=offset)

        weekly_activity.append({
            "date": day,
            "label": day.strftime("%a"),
            "total": daily_counts.get(day, 0),
            "is_today": day == today,
        })

    # Calculate total answers during the week
    weekly_total = sum(
        day["total"] for day in weekly_activity
    )

    # Count active revision days
    weekly_active_days = sum(
        1 for day in weekly_activity
        if day["total"] > 0
    )

    # Determine the chart's maximum value
    weekly_max = max(
        5,
        max(day["total"] for day in weekly_activity)
    )


    # =====================================
    # ACCURACY TREND - LAST 14 DAYS
    # =====================================

    trend_start = today - timedelta(days=13)

    # Group submitted answers by date
    trend_records = (
        student_answers.filter(
            answered_at__date__range=(trend_start, today)
        ).annotate(
            study_day=TruncDate("answered_at")
        ).values(
            "study_day"
        ).annotate(

            total=Count("id"),

            correct=Count(
                "id",
                filter=Q(is_correct=True)
            )

        ).order_by("study_day")
    )

    # Organize daily performance records
    trend_lookup = {
        record["study_day"]: record
        for record in trend_records
    }

    accuracy_trend = []
    trend_points = []

    # Create a chart covering 14 calendar days
    for offset in range(14):

        day = trend_start + timedelta(days=offset)

        record = trend_lookup.get(day)

        total = record["total"] if record else 0

        correct = record["correct"] if record else 0

        # Calculate the horizontal chart position
        x = round(48 + offset * (572 / 13), 2)

        accuracy = None
        y = None

        # Calculate accuracy only on active study days
        if total:

            accuracy = round(correct / total * 100)

            # Convert accuracy into a chart position
            y = round(180 - accuracy * 1.6, 2)

            trend_points.append(f"{x},{y}")

        accuracy_trend.append({
            "date": day,
            "total": total,
            "correct": correct,
            "accuracy": accuracy,
            "x": x,
            "y": y,
            "show_label": offset in [0, 6, 13],
        })

    # Prepare the line graph coordinates
    trend_line = " ".join(trend_points)

    # Prepare percentage labels and grid lines
    trend_ticks = [
        {
            "value": value,
            "y": 180 - value * 1.6,
        }
        for value in [0, 25, 50, 75, 100]
    ]


    # =====================================
    # QUESTION BANK COVERAGE
    # =====================================

    # Count all available questions
    bank_total = Question.objects.count()

    # Count unique questions attempted by the student
    unique_attempted = (
        student_answers.order_by()
        .values("question_id")
        .distinct()
        .count()
    )

    # Count questions not yet attempted
    bank_remaining = max(
        0,
        bank_total - unique_attempted
    )

    # Calculate question bank coverage
    bank_coverage = (
        round(unique_attempted / bank_total * 100)
        if bank_total else 0
    )


    # =====================================
    # PERSONALIZED REVISION RECOMMENDATIONS
    # =====================================

    # Identify weaker subtopics with sufficient practice data
    revision_recommendations = [
        item for item in subtopic_performance
        if item["answered"] >= 10
        and item["accuracy"] < 80
    ]

    # Prioritize the lowest-performing subtopics
    revision_recommendations.sort(
        key=lambda item: item["accuracy"]
    )

    # Display a maximum of three recommendations
    revision_recommendations = revision_recommendations[:3]


    # =====================================
    # STUDY ACTIVITY CALENDAR
    # =====================================

    # Identify Monday of the current week
    current_week_start = today - timedelta(
        days=today.weekday()
    )

    # Include the current week and 12 previous weeks
    calendar_start = current_week_start - timedelta(
        weeks=12
    )

    # Count submitted answers for each calendar day
        # Retrieve combined study activity for the calendar
    calendar_lookup = get_daily_study_counts(
        student,
        start_date=calendar_start,
        end_date=today
    )

    # Prepare chronological records for the
    # expandable daily activity details
    calendar_records = [

        {
            "study_day": day,
            "total": total,
        }

        for day, total in sorted(
            calendar_lookup.items()
        )

    ]

    calendar_weeks = []

    # Build 13 columns, each containing seven days
    for week_number in range(13):

        week = {
            "month": "",
            "days": [],
        }

        for day_number in range(7):

            day = calendar_start + timedelta(
                weeks=week_number,
                days=day_number
            )

            # Display month labels above the calendar
            if day <= today and (
                day.day == 1 or day == calendar_start
            ):

                week["month"] = day.strftime("%b")

            # Retrieve the number of submitted answers
            total = calendar_lookup.get(day, 0)

            # Assign a color intensity level
            if total == 0:

                level = 0

            elif total < 10:

                level = 1

            elif total < 25:

                level = 2

            elif total < 50:

                level = 3

            else:

                level = 4

            # Store information for each calendar square
            week["days"].append({
                "date": day,
                "total": total,
                "level": level,
                "is_today": day == today,
                "is_future": day > today,
            })

        calendar_weeks.append(week)

    # Calculate calendar summary statistics
    calendar_total = sum(calendar_lookup.values())

    calendar_active_days = len(calendar_lookup)


    # =====================================
    # MOCK EXAMINATION PERFORMANCE
    # =====================================

    # Retrieve mock exam analytics separately
    # from normal question bank performance
    mock_exam_summary = get_mock_exam_summary(student)

        # =====================================
    # DASHBOARD TAB NAVIGATION
    # =====================================

    # Retrieve the selected dashboard tab
    dashboard_tab = request.GET.get("tab", "overview")

    # Validate the selected tab
    if dashboard_tab not in (
        "overview",
        "practice",
        "mock"
    ):
        dashboard_tab = "overview"
    # =====================================
    # DISPLAY THE DASHBOARD
    # =====================================

    return render(
        request,
        "accounts/dashboard.html",
        {

            # Overall performance
            "total_answered": total_answered,
            "total_correct": total_correct,
            "total_incorrect": total_incorrect,
            "overall_accuracy": overall_accuracy,
            "completed_quizzes": completed_quizzes,
            "total_bookmarks": total_bookmarks,

            # Quiz attempts
            "unfinished_attempts": unfinished_attempts,
            "recent_attempts": recent_attempts,

            # Topic performance
            "topic_performance": topic_performance,
            "performance_history": performance_history,

            # Study streak
            "study_streak": study_streak,

            # Detailed subtopic performance
            "subtopic_performance": subtopic_performance,

            # Weekly study activity
            "weekly_activity": weekly_activity,
            "weekly_total": weekly_total,
            "weekly_active_days": weekly_active_days,
            "weekly_max": weekly_max,

            # Accuracy trend
            "accuracy_trend": accuracy_trend,
            "trend_line": trend_line,
            "trend_ticks": trend_ticks,

            # Question bank coverage
            "bank_total": bank_total,
            "unique_attempted": unique_attempted,
            "bank_remaining": bank_remaining,
            "bank_coverage": bank_coverage,

            # Personalized revision recommendations
            "revision_recommendations": revision_recommendations,

            # Study activity calendar
            "calendar_weeks": calendar_weeks,
            "calendar_total": calendar_total,
            "calendar_active_days": calendar_active_days,
            "calendar_records": calendar_records,

            # Mock examination performance
            "mock_exam_summary": mock_exam_summary,
            # Currently selected dashboard tab
            "dashboard_tab": dashboard_tab,

        }
    )

# =========================================
# HISTORICAL QUIZ ATTEMPT REVIEW
# =========================================

@login_required
def attempt_review(request, attempt_id):

    # Retrieve the selected attempt belonging to the current user
    attempt = get_object_or_404(
        QuizAttempt.objects.select_related(
            "subtopic",
            "subtopic__topic"
        ),
        id=attempt_id,
        user=request.user
    )

    # Retrieve answers submitted during this specific attempt
    answers = list(
        attempt.answers.select_related(
            "question",
            "selected_option"
        ).prefetch_related(
            "question__options"
        ).order_by("question_id")
    )

    # Calculate historical performance
    total_questions = attempt.total_questions

    answered_count = len(answers)

    correct_count = sum(
        1 for answer in answers
        if answer.is_correct
    )

    incorrect_count = answered_count - correct_count

    unanswered_count = max(
        0,
        total_questions - answered_count
    )

    # Calculate accuracy based on submitted answers
    accuracy = (
        round(correct_count / answered_count * 100)
        if answered_count else 0
    )

    # Calculate overall score
    score = (
        correct_count * 100 // total_questions
        if total_questions else 0
    )
    # =====================================
    # FILTER HISTORICAL ANSWERS
    # =====================================

    # Retrieve the selected answer filter
    selected_filter = request.GET.get("filter", "all")

    # Prevent invalid filter values
    if selected_filter not in ["all", "correct", "incorrect"]:
        selected_filter = "all"

    # Preserve the original answer numbering
    for number, answer in enumerate(answers, start=1):
        answer.review_number = number

    # Display only correct answers
    if selected_filter == "correct":

        filtered_answers = [
            answer for answer in answers
            if answer.is_correct
        ]

    # Display only incorrect answers
    elif selected_filter == "incorrect":

        filtered_answers = [
            answer for answer in answers
            if not answer.is_correct
        ]

    # Display all submitted answers
    else:

        filtered_answers = answers

    # Display the selected historical attempt

    return render(request, "accounts/attempt_review.html", {

        "attempt": attempt,
        # Display answers matching the selected filter
        "answers": filtered_answers,

        # Preserve the current filter
        "selected_filter": selected_filter,

        # Number of displayed answers
        "filtered_count": len(filtered_answers),
        "total_questions": total_questions,
        "answered_count": answered_count,
        "correct_count": correct_count,
        "incorrect_count": incorrect_count,
        "unanswered_count": unanswered_count,
        "accuracy": accuracy,
        "score": score,

    })


# =========================================
# FULL PRACTICE HISTORY
# =========================================

@login_required
def practice_history(request):

    # Retrieve only the current student's attempts
    attempts = QuizAttempt.objects.filter(
        user=request.user
    )

    # Retrieve available topics
    available_topics = list(
        attempts.values_list(
            "subtopic__topic_id",
            "subtopic__topic__name"
        ).order_by(
            "subtopic__topic__name"
        ).distinct()
    )

    # Retrieve selected filters
    search = request.GET.get("q", "").strip()
    selected_topic = request.GET.get("topic", "")
    selected_subtopic = request.GET.get("subtopic", "")
    selected_status = request.GET.get("status", "")
    selected_period = request.GET.get("period", "")
    selected_sort = request.GET.get("sort", "recent")

    # Filter by topic
    valid_topics = {
        str(topic[0]) for topic in available_topics
    }

    if selected_topic in valid_topics:

        attempts = attempts.filter(
            subtopic__topic_id=selected_topic
        )

    else:
        selected_topic = ""

    # Retrieve available subtopics
    available_subtopics = list(
        attempts.values_list(
            "subtopic_id",
            "subtopic__name"
        ).order_by(
            "subtopic__name"
        ).distinct()
    )

    # Filter by subtopic
    valid_subtopics = {
        str(subtopic[0])
        for subtopic in available_subtopics
    }

    if selected_subtopic in valid_subtopics:

        attempts = attempts.filter(
            subtopic_id=selected_subtopic
        )

    else:
        selected_subtopic = ""

    # Search topic and subtopic names
    if search:

        attempts = attempts.filter(
            Q(subtopic__name__icontains=search) |
            Q(subtopic__topic__name__icontains=search)
        )

    # Filter by attempt status
    if selected_status in [
        "completed",
        "in_progress",
        "abandoned"
    ]:

        attempts = attempts.filter(
            status=selected_status
        )

    # Filter by last activity date
    if selected_period in ["7", "30", "90"]:

        start_date = timezone.localdate() - timedelta(
            days=int(selected_period) - 1
        )

        attempts = attempts.filter(
            updated_at__date__gte=start_date
        )

    # Calculate performance for each attempt
    attempts = attempts.select_related(
        "subtopic",
        "subtopic__topic"
    ).annotate(

        answered_count=Count("answers"),

        correct_count=Count(
            "answers",
            filter=Q(answers__is_correct=True)
        )

    ).annotate(

        # Calculate score without rounding upwards
        score=Case(
            When(
                total_questions__gt=0,
                then=Cast(
                    Floor(
                        100.0 * F("correct_count") /
                        F("total_questions")
                    ),
                    IntegerField()
                )
            ),
            default=Value(0),
            output_field=IntegerField()
        )

    )

    # Define available sorting options
    sorting_options = {
        "recent": "-updated_at",
        "oldest": "updated_at",
        "highest": "-score",
        "lowest": "score",
    }

    # Apply the selected sorting method
    attempts = attempts.order_by(
        sorting_options.get(
            selected_sort,
            "-updated_at"
        ),
        "-id"
    )

    # Display ten attempts per page
    paginator = Paginator(attempts, 10)

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    # Preserve filters when changing pages
    query_params = request.GET.copy()
    query_params.pop("page", None)

    return render(
        request,
        "accounts/practice_history.html",
        {
            "page_obj": page_obj,
            "total_attempts": paginator.count,
            "available_topics": available_topics,
            "available_subtopics": available_subtopics,
            "search": search,
            "selected_topic": selected_topic,
            "selected_subtopic": selected_subtopic,
            "selected_status": selected_status,
            "selected_period": selected_period,
            "selected_sort": selected_sort,
            "query_string": query_params.urlencode(),
        }
    )


# =========================================
# PERSONAL ACCOUNT MANAGEMENT
# =========================================

@login_required
def my_account(request):

    if request.method == "POST":

        with transaction.atomic():

            # Lock the account while updating personal details
            student = get_user_model().objects.select_for_update().get(
                pk=request.user.pk
            )

            # Preserve the original email before form validation
            previous_email = student.email.strip().casefold()

            form = AccountDetailsForm(
                request.POST,
                instance=student
            )

            if form.is_valid():

                updated_student = form.save(commit=False)

                updated_student.save(
                    update_fields=[
                        "first_name",
                        "last_name",
                        "email",
                    ]
                )

                # Check whether the email address has changed
                new_email = updated_student.email.strip().casefold()

                if previous_email != new_email:

                    # Invalidate the old verification record
                    EmailVerification.objects.filter(
                        user=student
                    ).delete()

                messages.success(
                    request,
                    "Your account details have been updated."
                )

                return redirect("my_account")

    else:

        form = AccountDetailsForm(
            instance=request.user
        )

    # Check the current email verification status
    current_email = request.user.email.strip().casefold()

    email_verified = bool(current_email) and (
        EmailVerification.objects.filter(
            user=request.user,
            verified_email=current_email
        ).exists()
    )

    return render(
        request,
        "accounts/my_account.html",
        {
            "form": form,
            "email_verified": email_verified,
        }
    )

# =========================================
# SECURE PASSWORD CHANGE
# =========================================

class AccountPasswordChangeView(
    SuccessMessageMixin,
    PasswordChangeView
):

    # Template used to display the password change form
    template_name = "accounts/change_password.html"

    # Return to My Account after a successful change
    success_url = reverse_lazy("my_account")

    # Display confirmation to the student
    success_message = "Your password has been changed successfully."


# =========================================
# SEND EMAIL VERIFICATION
# =========================================

@login_required
@require_POST
def send_verification_email(request):

    with transaction.atomic():

        # Retrieve and lock the current account
        student = get_user_model().objects.select_for_update().get(
            pk=request.user.pk
        )

        email = student.email.strip().casefold()

        # Ensure an email address has been saved
        if not email:

            messages.error(
                request,
                "Please save an email address first."
            )

            return redirect("my_account")

        verification, created = (
            EmailVerification.objects.get_or_create(
                user=student
            )
        )

        # Prevent unnecessary verification emails
        if verification.verified_email == email:

            messages.info(
                request,
                "Your email address is already verified."
            )

            return redirect("my_account")

        # Prevent repeated email requests within 60 seconds
        if verification.sent_at and (
            timezone.now() - verification.sent_at
            < timedelta(seconds=60)
        ):

            messages.warning(
                request,
                "Please wait one minute before requesting another email."
            )

            return redirect("my_account")

        # Generate a secure random verification token
        token = secrets.token_urlsafe(32)

        # Hash the token before storing it
        verification.token_digest = hashlib.sha256(
            token.encode()
        ).hexdigest()

        verification.pending_email = email

        verification.sent_at = timezone.now()

        verification.save(
            update_fields=[
                "token_digest",
                "pending_email",
                "sent_at",
            ]
        )

    # Generate the complete verification URL
    verification_url = request.build_absolute_uri(
        reverse(
            "verify_email",
            args=[token]
        )
    )

    # Prepare the verification email
    email_message = (
        f"Hello {student.first_name or student.username},\n\n"
        "Thank you for using PharmaRevision.\n\n"
        "Please verify your email address using the link below:\n\n"
        f"{verification_url}\n\n"
        "This link will expire after 24 hours.\n\n"
        "If you did not request this email, you can ignore it.\n\n"
        "The PharmaRevision Team"
    )

    # Send the verification email
    try:

        send_mail(
            subject="Verify your PharmaRevision email address",
            message=email_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[student.email],
            fail_silently=False
        )

    except OSError:

        messages.error(
            request,
            "Unable to send the verification email. "
            "Please try again in one minute."
        )

        return redirect("my_account")

    messages.success(
        request,
        "A verification email has been sent."
    )

    return redirect("my_account")


# =========================================
# CONFIRM EMAIL VERIFICATION
# =========================================

@login_required
@require_http_methods(["GET", "POST"])
def verify_email(request, token):

    try:

        with transaction.atomic():

            # Retrieve the currently authenticated account
            student = get_user_model().objects.select_for_update().get(
                pk=request.user.pk
            )

            email = student.email.strip().casefold()

            # Retrieve the student's verification record
            verification = EmailVerification.objects.filter(
                user=student
            ).first()

            # Hash the token received from the email link
            received_digest = hashlib.sha256(
                token.encode()
            ).hexdigest()

            # Validate the email, token and expiration time
            valid_token = (
                verification
                and email
                and verification.pending_email == email
                and verification.sent_at
                and verification.sent_at >= (
                    timezone.now() - timedelta(hours=24)
                )
                and secrets.compare_digest(
                    verification.token_digest,
                    received_digest
                )
            )

            if not valid_token:

                messages.error(
                    request,
                    "This verification link is invalid or has expired."
                )

                return redirect("my_account")

            # Display confirmation before verifying
            if request.method == "GET":

                return render(
                    request,
                    "accounts/verify_email.html",
                    {
                        "email": student.email,
                    }
                )

            # Mark the email address as verified
            verification.verified_email = email

            verification.verified_at = timezone.now()

            # Invalidate the token after successful verification
            verification.token_digest = ""
            verification.pending_email = ""
            verification.sent_at = None

            verification.save()

    except IntegrityError:

        # Another account has already verified this address
        messages.error(
            request,
            "This email address cannot be verified for your account."
        )

        return redirect("my_account")

    messages.success(
        request,
        "Your email address has been successfully verified."
    )

    return redirect("my_account")


# =========================================
# FORGOTTEN PASSWORD RECOVERY
# =========================================

class AccountPasswordResetView(PasswordResetView):

    # Display the password recovery form
    template_name = "accounts/password_reset.html"

    # Only allow verified email addresses
    form_class = VerifiedPasswordResetForm

    # Email content and subject
    email_template_name = "accounts/password_reset_email.txt"

    subject_template_name = (
        "accounts/password_reset_subject.txt"
    )

    # Redirect after requesting a reset link
    success_url = reverse_lazy("password_reset_done")


# =========================================
# PASSWORD RESET EMAIL REQUESTED
# =========================================

class AccountPasswordResetDoneView(PasswordResetDoneView):

    template_name = "accounts/password_reset_done.html"


# =========================================
# CONFIRM NEW PASSWORD
# =========================================

class AccountPasswordResetConfirmView(
    PasswordResetConfirmView
):

    template_name = "accounts/password_reset_confirm.html"

    success_url = reverse_lazy("password_reset_complete")

    # Require students to sign in after resetting
    post_reset_login = False

    # Recheck email verification and account eligibility
    def get_user(self, uidb64):

        user = super().get_user(uidb64)

        if user and can_recover_password(user):
            return user

        return None


# =========================================
# PASSWORD RESET COMPLETED
# =========================================

class AccountPasswordResetCompleteView(
    PasswordResetCompleteView
):

    template_name = "accounts/password_reset_complete.html"



# =========================================
# FREE TRIAL ACTIVATION PAGE
# =========================================

@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def trial_access(request):

    activation_error = None

    # Activate a trial only after the student
    # explicitly submits the activation form
    if request.method == "POST":

        try:

            activate_free_trial(request.user)

        except ValidationError as error:

            activation_error = error.messages[0]

        else:

            # Redirect after successful activation
            # to prevent repeated form submission
            return redirect("trial_access")

    # Retrieve the student's latest access information
    access = get_access_summary(request.user)

    return render(

        request,

        "accounts/trial_access.html",

        {
            "access": access,
            "activation_error": activation_error,
        }

    )

# =========================================
# PUBLIC MEMBERSHIP PRICING PAGE
# =========================================

@never_cache
@require_http_methods(["GET"])
def pricing(request):

    # Retrieve membership plans available for purchase
    plans = list(
        MembershipPlan.objects.filter(
            is_active=True
        )
    )

    # Display plans in order of membership duration
    plans.sort(
        key=lambda plan: plan.duration_months
    )

    # Retrieve the monthly plan for price comparisons
    monthly_plan = next(
        (
            plan for plan in plans
            if plan.code == "monthly"
        ),
        None
    )

    # Calculate savings compared with monthly payments
    for plan in plans:

        plan.savings_percentage = 0

        if monthly_plan and plan.duration_months > 1:

            normal_price = (
                monthly_plan.price *
                plan.duration_months
            )

            savings = (
                (normal_price - plan.price)
                / normal_price
            ) * Decimal("100")

            plan.savings_percentage = max(
                0,
                int(
                    savings.quantize(
                        Decimal("1"),
                        rounding=ROUND_HALF_UP
                    )
                )
            )

    # Retrieve current trial configuration
    trial_settings = get_trial_settings()

    # Retrieve the visitor's membership status
    access = get_access_summary(request.user)

    # Render the public pricing page
    return render(
        request,
        "accounts/pricing.html",
        {
            "plans": plans,
            "trial_settings": trial_settings,
            "access": access,
        }
    )


# =========================================
# PERSONAL MEMBERSHIP MANAGEMENT
# =========================================

@login_required
@never_cache
@require_http_methods(["GET"])
def my_membership(request):

    # Retrieve the current user's membership status
    access = get_access_summary(request.user)

    # Calculate remaining membership days
    remaining_days = 0

    if access["has_access"] and access["expires_at"]:

        remaining_seconds = max(
            0,
            (
                access["expires_at"] - timezone.now()
            ).total_seconds()
        )

        # Round upwards to include partial days
        remaining_days = int(
            (remaining_seconds + 86399) // 86400
        )

    # Display the personal membership page
    return render(
        request,
        "accounts/my_membership.html",
        {
            "access": access,
            "remaining_days": remaining_days,
        }
    )