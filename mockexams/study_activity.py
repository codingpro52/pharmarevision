from django.utils import timezone

from .models import MockExamAnswerActivity


# =========================================
# RECORD MOCK EXAM STUDY ACTIVITY
# =========================================

def record_mock_answer_activity(
    question,
    previous_option
):

    # Do not count unanswered or cleared questions
    if question.selected_option_number is None:

        return

    # Do not count navigation or flagging when
    # the selected answer has not changed
    if question.selected_option_number == previous_option:

        return

    # Record activity only once per question per day
    MockExamAnswerActivity.objects.get_or_create(

        question=question,

        study_day=timezone.localdate()

    )