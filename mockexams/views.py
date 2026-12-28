from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Count, OuterRef, Subquery
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from django.core.exceptions import ValidationError
from django.http import Http404
from django.utils import timezone

from .models import MockExam, MockExamAttempt
from .exam_service import start_or_resume_exam
import math

from django.db import transaction
from django.http import HttpResponseBadRequest
from django.views.decorators.http import require_http_methods
from django.urls import reverse
from django.core.paginator import Paginator

from django.db.models import (
    Case,
    F,
    IntegerField,
    Q,
    Value,
    When,
)

from django.db.models.functions import (
    Cast,
    Coalesce,
    Floor,
    NullIf,
)

from datetime import timedelta
from .performance import get_exam_performance
from django.http import JsonResponse
from .study_activity import record_mock_answer_activity

from .access import (
    public_mock_exams,
    accessible_mock_exams,
)

from .forms import CustomMockExamForm

from .custom_exam_service import (
    generate_custom_exam,
    get_eligible_questions,
)

# =========================================
# AVAILABLE MOCK EXAMINATIONS
# =========================================

@login_required
def exam_list(request):

    # Retrieve published examinations containing questions
    exams = public_mock_exams().annotate(
        question_count=Count("exam_questions")
    ).filter(
        question_count__gt=0
    ).order_by("title")

    return render(
        request,
        "mockexams/exam_list.html",
        {
            "exams": exams,
        }
    )


# =========================================
# MOCK EXAM OVERVIEW
# =========================================

@login_required
@never_cache
def exam_overview(request, exam_id):

    # Retrieve an examination the student can access
    exam = get_object_or_404(

        accessible_mock_exams(request.user).annotate(
            question_count=Count("exam_questions")
        ).filter(
            question_count__gt=0
        ),

        pk=exam_id

    )
    # Check whether the student has an active attempt
    active_attempt = MockExamAttempt.objects.filter(
        user=request.user,
        exam=exam,
        status=MockExamAttempt.Status.IN_PROGRESS,
        expires_at__gt=timezone.now()
    ).first()

    return render(
        request,
        "mockexams/exam_overview.html",
        {
            "exam": exam,
            "active_attempt": active_attempt,
        }
    )


# =========================================
# START A MOCK EXAMINATION
# =========================================

@login_required
@require_POST
def start_exam(request, exam_id):

    # Validate student access before starting an exam
    exam = get_object_or_404(

        accessible_mock_exams(request.user).annotate(
            question_count=Count("exam_questions")
        ).filter(
            question_count__gt=0
        ),

        pk=exam_id

    )

    try:

        # Create a new attempt or resume an existing one
        attempt = start_or_resume_exam(
            user=request.user,
            exam_id=exam.id
        )

    except ValidationError as error:

        # Display examination configuration errors safely
        return render(
            request,
            "mockexams/exam_overview.html",
            {
                "exam": exam,
                "start_error": " ".join(error.messages),
            },
            status=400
        )

    except MockExam.DoesNotExist:

        # The examination may have been unpublished
        raise Http404("Examination unavailable.")

    # Redirect the student to their examination attempt
    return redirect(
        "mockexams:exam_player",
        attempt_id=attempt.id
    )


# =========================================
# FINALISE EXPIRED EXAMINATIONS
# =========================================

def finalise_expired_attempt(attempt):

    # Use the server clock to enforce the deadline
    now = timezone.now()

    if (
        attempt.status == MockExamAttempt.Status.IN_PROGRESS
        and now >= attempt.expires_at
    ):

        MockExamAttempt.objects.filter(
            id=attempt.id,
            status=MockExamAttempt.Status.IN_PROGRESS,
            expires_at__lte=now
        ).update(
            status=MockExamAttempt.Status.EXPIRED,
            submitted_at=attempt.expires_at
        )

        attempt.refresh_from_db()

    return attempt


# =========================================
# MOCK EXAMINATION PLAYER
# =========================================

@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def exam_player(request, attempt_id, question_number=None):

    # Retrieve only examinations owned by this student
    attempt = get_object_or_404(
        MockExamAttempt,
        id=attempt_id,
        user=request.user
    )

    # Finalise expired attempts before displaying questions
    attempt = finalise_expired_attempt(attempt)

    # Prevent changes to finished examinations
    # Redirect submitted or expired examinations to results
    if attempt.status != MockExamAttempt.Status.IN_PROGRESS:

        return redirect(
            "mockexams:exam_results",
            attempt_id=attempt.id
        )

    # Resume from the first unanswered question
    if question_number is None:

        first_unanswered = attempt.questions.filter(
            selected_option_number__isnull=True
        ).order_by("position").first()

        position = (
            first_unanswered.position
            if first_unanswered else 1
        )

        return redirect(
            "mockexams:exam_question",
            attempt_id=attempt.id,
            question_number=position
        )

    # Retrieve the requested question
    question = get_object_or_404(
        attempt.questions,
        position=question_number
    )
    # Remember the answer before processing changes
    previous_option = question.selected_option_number
    # =====================================
    # SAVE ANSWERS AND NAVIGATION
    # =====================================

    if request.method == "POST":

        with transaction.atomic():

            # Lock the attempt where supported by the database
            attempt = get_object_or_404(
                MockExamAttempt.objects.select_for_update(),
                id=attempt_id,
                user=request.user
            )

            # Recheck the deadline before accepting changes
            attempt = finalise_expired_attempt(attempt)

            if attempt.status != MockExamAttempt.Status.IN_PROGRESS:

                return redirect(
                    "mockexams:exam_player",
                    attempt_id=attempt.id
                )

            # Retrieve the latest saved question
            question = get_object_or_404(
                attempt.questions.select_for_update(),
                position=question_number
            )

            action = request.POST.get("action", "save")

            # Default to remaining on the current question
            next_position = question_number

            # Validate the requested navigation action
            if action == "next":

                next_position = min(
                    question_number + 1,
                    attempt.total_questions
                )

            elif action == "previous":

                next_position = max(
                    question_number - 1,
                    1
                )

            elif action.startswith("jump:"):

                try:
                    next_position = int(action.split(":")[1])

                except ValueError:
                    return HttpResponseBadRequest(
                        "Invalid question number."
                    )

                if not 1 <= next_position <= attempt.total_questions:

                    return HttpResponseBadRequest(
                        "Invalid question number."
                    )

            elif action not in (
                "save", "flag", "clear", "finish"
            ):

                return HttpResponseBadRequest("Invalid action.")

            # Retrieve the selected answer
            selected = request.POST.get("selected_option")

            if selected is not None:

                try:
                    selected = int(selected)

                except ValueError:
                    return HttpResponseBadRequest(
                        "Invalid answer option."
                    )

                # Prevent invalid answer numbers
                if not 1 <= selected <= len(question.options):

                    return HttpResponseBadRequest(
                        "Invalid answer option."
                    )

                question.selected_option_number = selected

            # Allow students to clear an existing answer
            if action == "clear":

                question.selected_option_number = None

            # Toggle the flagged status
            if action == "flag":

                question.is_flagged = not question.is_flagged

            # Perform a final deadline check before saving
            attempt = finalise_expired_attempt(attempt)

            if attempt.status != MockExamAttempt.Status.IN_PROGRESS:

                return redirect(
                    "mockexams:exam_player",
                    attempt_id=attempt.id
                )

            # Save the answer and flag status
            question.save(
                update_fields=[
                    "selected_option_number",
                    "is_flagged",
                    "updated_at"
                ]
            )
            # Record study activity after successfully saving
            record_mock_answer_activity(
                question,
                previous_option
            )

            # Submit the entire examination
            if action == "finish":

                attempt.status = MockExamAttempt.Status.SUBMITTED

                attempt.submitted_at = timezone.now()

                attempt.save(
                    update_fields=["status", "submitted_at"]
                )

                return redirect(
                    "mockexams:exam_player",
                    attempt_id=attempt.id
                )

        # Generate the URL for the requested examination question
        question_url = reverse(
            "mockexams:exam_question",
            kwargs={
                "attempt_id": attempt.id,
                "question_number": next_position,
            }
        )

        # Return directly to the question instead of the page top
        return redirect(
            f"{question_url}#mock-question-start"
        )

    # =====================================
    # EXAMINATION PROGRESS
    # =====================================

    navigator = list(
        attempt.questions.values(
            "position",
            "selected_option_number",
            "is_flagged"
        )
    )

    answered_count = sum(
        item["selected_option_number"] is not None
        for item in navigator
    )

    flagged_count = sum(
        item["is_flagged"]
        for item in navigator
    )

    unanswered_count = (
        attempt.total_questions - answered_count
    )

    # Calculate remaining time from the original deadline
    remaining_ms = max(
        0,
        math.ceil(
            (attempt.expires_at - timezone.now())
            .total_seconds() * 1000
        )
    )

    return render(
        request,
        "mockexams/exam_player.html",
        {
            "attempt": attempt,
            "question": question,
            "navigator": navigator,
            "answered_count": answered_count,
            "unanswered_count": unanswered_count,
            "flagged_count": flagged_count,
            "remaining_ms": remaining_ms,
        }
    )

# =========================================
# MOCK EXAMINATION RESULTS AND ANSWER REVIEW
# =========================================

@login_required
@never_cache
@require_http_methods(["GET"])
def exam_results(request, attempt_id):

    # Retrieve only attempts belonging to the current student
    attempt = get_object_or_404(
        MockExamAttempt,
        id=attempt_id,
        user=request.user
    )

    # Finalise the examination if its deadline has passed
    attempt = finalise_expired_attempt(attempt)

    # Prevent students viewing correct answers
    # before completing the examination
    if attempt.status == MockExamAttempt.Status.IN_PROGRESS:

        return redirect(
            "mockexams:exam_player",
            attempt_id=attempt.id
        )

    # Retrieve the original question snapshots
    questions = list(
        attempt.questions.order_by("position")
    )
    # Analyse performance across all examination questions
    exam_performance = get_exam_performance(questions)

    # =====================================
    # CALCULATE EXAMINATION STATISTICS
    # =====================================

    total_questions = attempt.total_questions

    answered_count = sum(
        question.is_answered
        for question in questions
    )

    correct_count = sum(
        question.is_correct
        for question in questions
    )

    incorrect_count = answered_count - correct_count

    unanswered_count = total_questions - answered_count

    # Calculate the overall examination score
    score = (
        correct_count * 100 // total_questions
        if total_questions else 0
    )

    # Calculate accuracy among answered questions
    accuracy = (
        round(correct_count / answered_count * 100)
        if answered_count else 0
    )

    # =====================================
    # ANSWER REVIEW FILTERS
    # =====================================

    review_filter = request.GET.get("filter", "all")

    # Prevent unsupported filter values
    if review_filter not in (
        "all",
        "correct",
        "incorrect",
        "unanswered"
    ):

        review_filter = "all"

    # Display correct answers only
    if review_filter == "correct":

        review_questions = [
            question for question in questions
            if question.is_correct
        ]

    # Display incorrect answers only
    elif review_filter == "incorrect":

        review_questions = [
            question for question in questions
            if question.is_answered
            and not question.is_correct
        ]

    # Display unanswered questions only
    elif review_filter == "unanswered":

        review_questions = [
            question for question in questions
            if not question.is_answered
        ]

    # Display all questions
    else:

        review_questions = questions

    # Check whether this examination can be retaken
        # Allow retakes of accessible examinations
    can_retake = (

        accessible_mock_exams(request.user).filter(
            pk=attempt.exam_id
        ).exists()

        and attempt.exam.exam_questions.exists()

    )

    return render(
        request,
        "mockexams/exam_results.html",
        {
            "attempt": attempt,
            "total_questions": total_questions,
            "answered_count": answered_count,
            "correct_count": correct_count,
            "incorrect_count": incorrect_count,
            "unanswered_count": unanswered_count,
            "score": score,
            "accuracy": accuracy,
            "review_questions": review_questions,
            "review_filter": review_filter,
            "can_retake": can_retake,
            # Topic and subtopic performance analysis
            "exam_performance": exam_performance,
        }
    )


# =========================================
# MOCK EXAMINATION HISTORY
# =========================================

@login_required
@never_cache
@require_http_methods(["GET"])
def exam_history(request):

    now = timezone.now()

    # Statuses that represent finished examinations
    finished_statuses = [
        MockExamAttempt.Status.SUBMITTED,
        MockExamAttempt.Status.EXPIRED,
    ]

    # Finalise any unfinished examinations whose
    # server-controlled deadline has passed
    MockExamAttempt.objects.filter(
        user=request.user,
        status=MockExamAttempt.Status.IN_PROGRESS,
        expires_at__lte=now
    ).update(
        status=MockExamAttempt.Status.EXPIRED,
        submitted_at=F("expires_at")
    )

    # =====================================
    # RETRIEVE STUDENT ATTEMPTS
    # =====================================

    all_attempts = MockExamAttempt.objects.filter(
        user=request.user
    ).annotate(

        # Number of questions answered
        answered_count=Count(
            "questions",
            filter=Q(
                questions__selected_option_number__isnull=False
            )
        ),

        # Number of correct answers
        correct_count=Count(
            "questions",
            filter=Q(
                questions__selected_option_number=
                F("questions__correct_option_number")
            )
        ),

    ).annotate(

        # Calculate scores only for finished examinations
        score=Case(

            When(
                status__in=finished_statuses,
                then=Coalesce(
                    Cast(
                        Floor(
                            100.0 * F("correct_count") /
                            NullIf(F("total_questions"), 0)
                        ),
                        IntegerField()
                    ),
                    Value(0)
                )
            ),

            default=Value(None),
            output_field=IntegerField()
        )

    )

    attempts = all_attempts

    # =====================================
    # AVAILABLE EXAMINATION FILTERS
    # =====================================

    exam_choices = list(
        MockExam.objects.filter(
            attempts__user=request.user
        ).distinct().order_by("title")
    )

    # Retrieve filter values from the URL
    exam_filter = request.GET.get("exam", "")
    status_filter = request.GET.get("status", "all")
    period_filter = request.GET.get("period", "all")
    performance_filter = request.GET.get("performance", "all")
    sort_filter = request.GET.get("sort", "recent")

    # Validate the examination filter
    selected_exam = next(
        (
            exam.id
            for exam in exam_choices
            if str(exam.id) == exam_filter
        ),
        None
    )

    if selected_exam is not None:

        attempts = attempts.filter(
            exam_id=selected_exam
        )

    # =====================================
    # STATUS FILTER
    # =====================================

    if status_filter in (
        "in_progress",
        "submitted",
        "expired"
    ):

        attempts = attempts.filter(
            status=status_filter
        )

    else:

        status_filter = "all"

    # =====================================
    # DATE RANGE FILTER
    # =====================================

    if period_filter in ("7", "30", "90"):

        start_date = now - timedelta(
            days=int(period_filter)
        )

        attempts = attempts.filter(
            started_at__gte=start_date
        )

    else:

        period_filter = "all"

    # =====================================
    # PERFORMANCE FILTER
    # =====================================

    if performance_filter == "high":

        attempts = attempts.filter(
            score__gte=80
        )

    elif performance_filter == "medium":

        attempts = attempts.filter(
            score__gte=60,
            score__lt=80
        )

    elif performance_filter == "low":

        attempts = attempts.filter(
            score__lt=60
        )

    else:

        performance_filter = "all"

    # =====================================
    # SORT EXAMINATION ATTEMPTS
    # =====================================

    if sort_filter == "oldest":

        attempts = attempts.order_by(
            "started_at", "id"
        )

    elif sort_filter == "highest":

        attempts = attempts.order_by(
            F("score").desc(nulls_last=True),
            "-started_at",
            "-id"
        )

    elif sort_filter == "lowest":

        attempts = attempts.order_by(
            F("score").asc(nulls_last=True),
            "-started_at",
            "-id"
        )

    else:

        sort_filter = "recent"

        attempts = attempts.order_by(
            "-started_at", "-id"
        )

    # =====================================
    # PAGINATION
    # =====================================

    # Display ten examination attempts per page
    paginator = Paginator(attempts, 10)

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    page_attempts = list(page_obj.object_list)

    # =====================================
    # PERSONAL BEST AND SCORE IMPROVEMENT
    # =====================================

    exam_ids = {
        attempt.exam_id
        for attempt in page_attempts
    }

    page_attempt_ids = {
        attempt.id
        for attempt in page_attempts
    }

    # Compare finished attempts from the same examination,
    # including attempts outside the selected filters
    completed_attempts = all_attempts.filter(

        status__in=finished_statuses,

        exam_id__in=exam_ids

    ).order_by(
        "exam_id",
        "started_at",
        "id"
    ).values_list(
        "id",
        "exam_id",
        "score"
    )

    best_scores = {}
    previous_scores = {}
    score_changes = {}

    for attempt_id, exam_id, score in completed_attempts:

        previous_score = previous_scores.get(
            exam_id
        )

        # Calculate improvement compared with the
        # previous completed attempt of the same exam
        if (
            previous_score is not None
            and attempt_id in page_attempt_ids
        ):

            score_changes[attempt_id] = (
                score - previous_score
            )

        # Record the highest score for this exam
        best_scores[exam_id] = max(
            best_scores.get(exam_id, 0),
            score
        )

        previous_scores[exam_id] = score

    # =====================================
    # PREPARE DISPLAY STATISTICS
    # =====================================

    for attempt in page_attempts:

        attempt.is_finished = (
            attempt.status in finished_statuses
        )

        attempt.unanswered_count = (
            attempt.total_questions -
            attempt.answered_count
        )

        # Only display correctness and scores
        # after the examination has finished
        if attempt.is_finished:

            attempt.incorrect_count = (
                attempt.answered_count -
                attempt.correct_count
            )

            attempt.accuracy = (

                round(
                    attempt.correct_count /
                    attempt.answered_count * 100
                )

                if attempt.answered_count else 0

            )

            attempt.personal_best = best_scores.get(
                attempt.exam_id,
                0
            )

            attempt.score_change = score_changes.get(
                attempt.id
            )

        # Calculate time taken or current elapsed time
        end_time = min(
            attempt.submitted_at or now,
            attempt.expires_at
        )

        elapsed_seconds = max(
            0,
            int(
                (end_time - attempt.started_at)
                .total_seconds()
            )
        )

        hours, remainder = divmod(
            elapsed_seconds, 3600
        )

        minutes, seconds = divmod(
            remainder, 60
        )

        # Format examination duration
        if hours:

            attempt.time_taken = (
                f"{hours}:{minutes:02d}:{seconds:02d}"
            )

        else:

            attempt.time_taken = (
                f"{minutes:02d}:{seconds:02d}"
            )

    # Preserve existing filters during pagination
    filter_params = request.GET.copy()

    filter_params.pop("page", None)

    return render(
        request,
        "mockexams/exam_history.html",
        {
            "attempts": page_attempts,
            "page_obj": page_obj,
            "exam_choices": exam_choices,
            "selected_exam": selected_exam,
            "status_filter": status_filter,
            "period_filter": period_filter,
            "performance_filter": performance_filter,
            "sort_filter": sort_filter,
            "filter_query": filter_params.urlencode(),
        }
    )

# =========================================
# AUTOMATIC MOCK EXAM ANSWER SAVING
# =========================================

@login_required
@never_cache
@require_POST
def autosave_answer(request, attempt_id, question_number):

    with transaction.atomic():

        # Retrieve and lock the student's examination attempt
        attempt = get_object_or_404(
            MockExamAttempt.objects.select_for_update(),
            id=attempt_id,
            user=request.user
        )

        # Check whether the examination has expired
        attempt = finalise_expired_attempt(attempt)

        # Prevent changes to finished examinations
        if attempt.status != MockExamAttempt.Status.IN_PROGRESS:

            return JsonResponse(
                {
                    "saved": False,
                    "message": "This examination has ended."
                },
                status=409
            )

        # Retrieve the original examination question
        question = get_object_or_404(
            attempt.questions.select_for_update(),
            position=question_number
        )

        # Retrieve the student's selected answer
        selected_option = request.POST.get(
            "selected_option"
        )

        # Validate the selected answer
        try:

            selected_option = int(selected_option)

        except (TypeError, ValueError):

            return JsonResponse(
                {
                    "saved": False,
                    "message": "Invalid answer."
                },
                status=400
            )

        # Ensure the selected option belongs to this question
        if not 1 <= selected_option <= len(question.options):

            return JsonResponse(
                {
                    "saved": False,
                    "message": "Invalid answer option."
                },
                status=400
            )

        # Check the deadline again before saving
        attempt = finalise_expired_attempt(attempt)

        if attempt.status != MockExamAttempt.Status.IN_PROGRESS:

            return JsonResponse(
                {
                    "saved": False,
                    "message": "This examination has ended."
                },
                status=409
            )

        # Save the selected answer
        # Remember the previously saved answer
        previous_option = question.selected_option_number

        # Save the newly selected answer
        question.selected_option_number = selected_option

        question.save(
            update_fields=[
                "selected_option_number",
                "updated_at"
            ]
        )

        # Record successful study activity
        record_mock_answer_activity(
            question,
            previous_option
        )

        # Calculate updated examination progress
        answered_count = attempt.questions.filter(
            selected_option_number__isnull=False
        ).count()

        unanswered_count = (
            attempt.total_questions - answered_count
        )

        # Confirm that the answer has been saved
        return JsonResponse({
            "saved": True,
            "position": question.position,
            "answered_count": answered_count,
            "unanswered_count": unanswered_count,
        })
    

# =========================================
# CUSTOM MOCK EXAMINATION GENERATOR
# =========================================

@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def create_custom_exam(request):

    if request.method == "POST":

        # Retrieve the submitted examination settings
        form = CustomMockExamForm(request.POST)

        if form.is_valid():

            try:

                # Generate and start the private exam
                attempt = generate_custom_exam(

                    user=request.user,

                    cleaned_data=form.cleaned_data

                )

            except ValidationError as error:

                # Display validation errors on the form
                form.add_error(None, error)

            else:

                # Open the existing examination player
                return redirect(

                    "mockexams:exam_player",

                    attempt_id=attempt.id

                )

    else:

        # Display an empty examination configuration form
        form = CustomMockExamForm()


    return render(

        request,

        "mockexams/create_custom_exam.html",

        {
            "form": form,
        }

    )

# =========================================
# LIVE CUSTOM EXAM QUESTION AVAILABILITY
# =========================================

@login_required
@never_cache
@require_http_methods(["GET"])
def available_question_count(request):

    # Copy the student's selected filters
    form_data = request.GET.copy()

    # Supply valid defaults for fields that do not
    # affect question availability
    form_data["question_count"] = "5"

    form_data["duration_minutes"] = "5"

    form_data["title"] = ""
        
    # Default to all questions if no mode was supplied
    form_data.setdefault("question_source", "all")

    # Reuse the existing examination form validation
    form = CustomMockExamForm(form_data)

    if not form.is_valid():

        return JsonResponse(
            {
                "available_count": 0,
                "valid": False,
                "message": "Please select valid topics and difficulty."
            },
            status=400
        )

    # Retrieve validated selections
    topics = form.cleaned_data["topics"]

    subtopics = form.cleaned_data["subtopics"]

    difficulty = form.cleaned_data["difficulty"]

    question_source = form.cleaned_data["question_source"]

    # Use the same eligibility rules as the generator
        # Calculate personalized question availability
    questions = get_eligible_questions(
        topics,
        subtopics,
        difficulty,
        user=request.user,
        question_source=question_source
    )

    # Count unique eligible questions
    available_count = (
        questions.order_by()
        .values_list("id", flat=True)
        .distinct()
        .count()
    )

    # Return only the available question count
    return JsonResponse({
        "available_count": available_count,
        "valid": True,
    })


# =========================================
# PERSONAL CUSTOM EXAMINATION LIBRARY
# =========================================

@login_required
@never_cache
@require_http_methods(["GET"])
def my_custom_exams(request):

    student = request.user

    now = timezone.now()

    # =====================================
    # RETRIEVE ACTIVE EXAMINATION ATTEMPTS
    # =====================================

    active_attempts = MockExamAttempt.objects.filter(
        user=student,
        exam_id=OuterRef("pk"),
        status="in_progress",
        expires_at__gt=now
    ).order_by("-started_at")


    # =====================================
    # RETRIEVE PRIVATE CUSTOM EXAMINATIONS
    # =====================================

    exams = MockExam.objects.filter(
        is_custom=True,
        owner=student
    ).annotate(

        question_count=Count(
            "exam_questions",
            distinct=True
        ),

        attempt_count=Count(
            "attempts",
            distinct=True
        ),

        active_attempt_id=Subquery(
            active_attempts.values("id")[:1]
        )

    ).order_by("-created_at", "-id")


    # =====================================
    # LIBRARY SUMMARY STATISTICS
    # =====================================

    total_custom_exams = exams.count()

    active_custom_exams = exams.filter(
        active_attempt_id__isnull=False
    ).count()


    # =====================================
    # SEARCH CUSTOM EXAMINATIONS
    # =====================================

    search_query = request.GET.get(
        "q",
        ""
    ).strip()

    if search_query:

        exams = exams.filter(
            title__icontains=search_query
        )


    # =====================================
    # PAGINATION
    # =====================================

    paginator = Paginator(
        exams,
        9
    )

    page_obj = paginator.get_page(
        request.GET.get("page")
    )


    # =====================================
    # RENDER PERSONAL EXAMINATION LIBRARY
    # =====================================

    return render(

        request,

        "mockexams/my_custom_exams.html",

        {
            "page_obj": page_obj,

            "total_custom_exams": total_custom_exams,

            "active_custom_exams": active_custom_exams,

            "search_query": search_query,
        }

    )