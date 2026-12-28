from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model

from .models import (
    MockExam,
    MockExamAttempt,
    MockExamAttemptQuestion,
)
from .access import accessible_mock_exams

# =========================================
# START OR RESUME AN EXAMINATION
# =========================================

@transaction.atomic
def start_or_resume_exam(user, exam_id):

    # Lock the user record where the database supports it
    # to reduce simultaneous attempt creation
    get_user_model().objects.select_for_update().get(
        pk=user.pk
    )

    # Check whether the student already has an active attempt
    existing_attempt = (
        MockExamAttempt.objects
        .select_for_update()
        .filter(
            user=user,
            exam_id=exam_id,
            status=MockExamAttempt.Status.IN_PROGRESS
        )
        .first()
    )

    if existing_attempt:

        # Resume the existing attempt without resetting the timer
        if not existing_attempt.is_expired:

            return existing_attempt

        # Finalise an attempt whose time has expired
        existing_attempt.status = MockExamAttempt.Status.EXPIRED

        existing_attempt.submitted_at = (
            existing_attempt.expires_at
        )

        existing_attempt.save(
            update_fields=["status", "submitted_at"]
        )

    # Only allow new attempts for published examinations
    # Retrieve and lock an accessible examination
    exam = accessible_mock_exams(
        user
    ).select_for_update().get(
        pk=exam_id
    )

    # Retrieve questions in examination order
    exam_questions = list(
        exam.exam_questions
        .select_related(
            "question",
            "question__subtopic",
            "question__subtopic__topic"
        )
        .prefetch_related("question__options")
        .order_by("position")
    )

    # Prevent students starting an empty examination
    if not exam_questions:

        raise ValidationError(
            "This examination does not contain any questions."
        )

    # Prevent invalid examination durations
    if exam.duration_minutes < 1:

        raise ValidationError(
            "This examination has an invalid duration."
        )

    # Prepare all question snapshots before starting the timer
    snapshots = []

    for position, entry in enumerate(exam_questions, start=1):

        question = entry.question

        # Keep answer options in a consistent order
        options = sorted(
            question.options.all(),
            key=lambda option: option.pk
        )

        # Identify the correct answer number
        correct_numbers = [

            number

            for number, option in enumerate(options, start=1)

            if option.is_correct

        ]

        # Validate single-best-answer questions
        if len(options) < 2 or len(correct_numbers) != 1:

            raise ValidationError(
                f"Question {position} has invalid answer options."
            )

        # Prepare an independent copy of the question
        snapshots.append(

            MockExamAttemptQuestion(

                source_question=question,

                position=position,

                question_text=question.question_text,

                options=[
                    option.answer_text
                    for option in options
                ],

                correct_option_number=correct_numbers[0],

                explanation=question.explanation or "",

                reference=question.reference or "",

                topic_name=question.subtopic.topic.name,

                subtopic_name=question.subtopic.name,

            )

        )

    # Set the starting time using the server clock
    now = timezone.now()

    # Create the student's examination attempt
    attempt = MockExamAttempt.objects.create(

        user=user,

        exam=exam,

        exam_title=exam.title,

        duration_minutes=exam.duration_minutes,

        total_questions=len(snapshots),

        started_at=now,

        expires_at=now + timedelta(
            minutes=exam.duration_minutes
        ),

    )

    # Connect every question snapshot to the attempt
    for snapshot in snapshots:

        snapshot.attempt = attempt

    # Save all snapshots efficiently
    MockExamAttemptQuestion.objects.bulk_create(
        snapshots
    )

    return attempt