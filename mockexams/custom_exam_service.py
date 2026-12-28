import random

from django.core.exceptions import ValidationError

from django.db import transaction

from django.db.models import (
    Count,
    Q,
    F,
    Exists,
    OuterRef,
)

from django.utils import timezone

from django.contrib.auth import get_user_model

# Import question bank models
from questionbank.models import (
    Question,
    StudentAnswer,
    BookmarkedQuestion,
)

# Import mock examination models
from .models import (
    MockExam,
    MockExamQuestion,
    MockExamAttemptQuestion,
)
from .models import (
    MockExam,
    MockExamQuestion,
)

from .exam_service import start_or_resume_exam


# =========================================
# RETRIEVE ELIGIBLE EXAMINATION QUESTIONS
# =========================================


# =========================================
# RETRIEVE ELIGIBLE EXAMINATION QUESTIONS
# =========================================

def get_eligible_questions(
    topics,
    subtopics,
    difficulty,
    *,
    user,
    question_source="all"
):

    # Include selected topics and subtopics
    questions = Question.objects.filter(
        Q(subtopic__topic__in=topics)
        |
        Q(subtopic__in=subtopics)
    )

    # Apply the selected difficulty
    if difficulty != "mixed":

        questions = questions.filter(
            difficulty=difficulty
        )


    # =====================================
    # STUDENT ANSWER HISTORY
    # =====================================

    # Retrieve the current student's practice answers
    practice_answers = StudentAnswer.objects.filter(
        attempt__user=user,
        question_id=OuterRef("pk")
    )

    # Retrieve the student's saved mock exam answers
    mock_answers = MockExamAttemptQuestion.objects.filter(
        attempt__user=user,
        source_question_id=OuterRef("pk"),
        selected_option_number__isnull=False
    )


    # =====================================
    # PREVIOUSLY INCORRECT QUESTIONS
    # =====================================

    if question_source == "incorrect":

        # Incorrect answers from normal practice
        incorrect_practice = practice_answers.filter(
            is_correct=False
        )

        # Only use correctness information from
        # finished or expired mock examinations
        incorrect_mock = mock_answers.filter(
            Q(attempt__status__in=["submitted", "expired"])
            |
            Q(
                attempt__status="in_progress",
                attempt__expires_at__lte=timezone.now()
            )
        ).exclude(
            selected_option_number=F("correct_option_number")
        )

        # Include questions answered incorrectly
        # in either examination or practice history
        questions = questions.filter(
            Exists(incorrect_practice)
            |
            Exists(incorrect_mock)
        )


    # =====================================
    # UNANSWERED QUESTIONS
    # =====================================

    elif question_source == "unanswered":

        # Exclude questions with an existing
        # practice answer or saved mock exam answer
        questions = questions.filter(
            ~Exists(practice_answers),
            ~Exists(mock_answers)
        )


    # =====================================
    # BOOKMARKED QUESTIONS
    # =====================================

    elif question_source == "bookmarked":

        # Retrieve bookmarks belonging to this student
        bookmarks = BookmarkedQuestion.objects.filter(
            user=user,
            question_id=OuterRef("pk")
        )

        questions = questions.filter(
            Exists(bookmarks)
        )


    # =====================================
    # VALIDATE QUESTION QUALITY
    # =====================================

    # Include questions with at least two options
    # and exactly one correct answer
    questions = questions.annotate(

        option_count=Count("options"),

        correct_option_count=Count(
            "options",
            filter=Q(options__is_correct=True)
        )

    ).filter(

        option_count__gte=2,

        correct_option_count=1

    )

    return questions


# =========================================
# GENERATE A PRIVATE CUSTOM EXAMINATION
# =========================================

@transaction.atomic
def generate_custom_exam(user, cleaned_data):

    # Lock the student record while creating an exam
    get_user_model().objects.select_for_update().get(
        pk=user.pk
    )

    # Retrieve validated form selections
    topics = cleaned_data["topics"]

    subtopics = cleaned_data["subtopics"]

    difficulty = cleaned_data["difficulty"]

    question_source = cleaned_data["question_source"]

    question_count = cleaned_data["question_count"]

    duration_minutes = cleaned_data["duration_minutes"]

    title = cleaned_data["title"]


    # =====================================
    # BUILD THE ELIGIBLE QUESTION POOL
    # =====================================

        # Apply the student's personalized selection filters
    questions = get_eligible_questions(
        topics,
        subtopics,
        difficulty,
        user=user,
        question_source=question_source
    )

    # Retrieve unique eligible question IDs
    available_question_ids = list(

        questions.order_by().values_list(
            "id",
            flat=True
        ).distinct()

    )

    available_count = len(
        available_question_ids
    )


    # =====================================
    # VALIDATE QUESTION AVAILABILITY
    # =====================================

    if available_count < question_count:

        raise ValidationError(

            f"Only {available_count} eligible questions "
            f"are available for your selections. "
            f"Please reduce the number of questions "
            f"or select additional topics."

        )


    # =====================================
    # RANDOMLY SELECT QUESTIONS
    # =====================================

    # random.sample selects questions without replacement
    # so no question can appear twice in the same exam
    selected_question_ids = random.sample(

        available_question_ids,

        question_count

    )


    # =====================================
    # PREPARE EXAMINATION INFORMATION
    # =====================================

    # Generate a default name when none is provided
    if not title:

        title = (
            "Custom Mock Exam — "
            + timezone.localtime().strftime(
                "%d %b %Y, %H:%M"
            )
        )

    description = (

        f"Personalized examination containing "
        f"{question_count} questions. "
        f"Difficulty: {difficulty.title()}."

    )


    # =====================================
    # CREATE THE PRIVATE EXAMINATION
    # =====================================

    exam = MockExam.objects.create(

        title=title,

        description=description,

        duration_minutes=duration_minutes,

        is_custom=True,

        owner=user,

        is_published=False

    )


    # =====================================
    # ASSIGN THE SELECTED QUESTIONS
    # =====================================

    exam_questions = [

        MockExamQuestion(

            exam=exam,

            question_id=question_id,

            position=position

        )

        for position, question_id in enumerate(
            selected_question_ids,
            start=1
        )

    ]

    MockExamQuestion.objects.bulk_create(
        exam_questions
    )


    # =====================================
    # CREATE THE TIMED EXAMINATION ATTEMPT
    # =====================================

    # Reuse our existing question snapshots,
    # deadline enforcement and examination player
    attempt = start_or_resume_exam(

        user=user,

        exam_id=exam.id

    )

    return attempt