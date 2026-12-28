import random

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST, require_http_methods

from .models import BookmarkedQuestion, Question


# =========================================
# START BOOKMARK PRACTICE
# =========================================

@login_required
@require_POST
def start_bookmark_practice(request):

    # Retrieve the student's bookmarked questions
    bookmarks = BookmarkedQuestion.objects.filter(
        user=request.user
    )

    # Identify the selected practice mode
    mode = request.POST.get("mode", "all")

    # Retrieve the selected filters
    topic = request.POST.get("topic", "")
    difficulty = request.POST.get("difficulty", "")

    # Apply filters for filtered or shuffled practice
    if mode in ["filtered", "shuffle"]:

        available_topic_ids = {
            str(topic_id)
            for topic_id in bookmarks.values_list(
                "question__subtopic__topic_id",
                flat=True
            )
        }

        if topic in available_topic_ids:

            bookmarks = bookmarks.filter(
                question__subtopic__topic_id=topic
            )

        if difficulty in ["easy", "medium", "hard"]:

            bookmarks = bookmarks.filter(
                question__difficulty=difficulty
            )

    # Practise one individual bookmarked question
    elif mode == "individual":

        question_id = request.POST.get("question_id", "")

        if not question_id.isdigit():
            return redirect("bookmarked_questions")

        bookmarks = bookmarks.filter(
            question_id=question_id
        )

    # Retrieve the selected question IDs
    question_ids = list(
        bookmarks.values_list("question_id", flat=True)
    )

    # Return if no questions are available
    if not question_ids:
        return redirect("bookmarked_questions")

    # Randomize the question order when requested
    if mode == "shuffle":
        random.shuffle(question_ids)

    # Create an independent bookmark practice session
    session_key = f"bookmark_practice_{request.user.id}"

    request.session[session_key] = {
        "question_ids": question_ids,
        "answers": {},
    }

    # Open the first question
    return redirect(
        "bookmark_practice",
        question_number=1
    )


# =========================================
# BOOKMARK PRACTICE QUIZ
# =========================================

@login_required
@require_http_methods(["GET", "POST"])
def bookmark_practice(request, question_number=1):

    # Retrieve the independent practice session
    session_key = f"bookmark_practice_{request.user.id}"

    practice = request.session.get(session_key)

    # Return to bookmarks if no practice exists
    if not practice:
        return redirect("bookmarked_questions")

    question_ids = practice["question_ids"]
    answers = practice["answers"]

    # Ensure the student still owns the bookmarks
    available_questions = Question.objects.filter(
        bookmarked_by__user=request.user
    ).in_bulk(question_ids)

    # Return if a question has been removed
    if len(available_questions) != len(question_ids):
        return redirect("bookmarked_questions")

    total_questions = len(question_ids)

    # Calculate practice statistics
    answered_count = len(answers)

    correct_count = sum(
        1 for answer in answers.values()
        if answer["is_correct"]
    )

    incorrect_count = answered_count - correct_count

    score = (
        correct_count * 100 // total_questions
        if total_questions else 0
    )

    progress = (
        round(answered_count / total_questions * 100)
        if total_questions else 0
    )

    # Prevent invalid question numbers
    if question_number < 1:
        return redirect(
            "bookmark_practice",
            question_number=1
        )

    # =====================================
    # DISPLAY PRACTICE RESULTS
    # =====================================

    if question_number > total_questions:

        # Return to unfinished questions before showing results
        for number, question_id in enumerate(
            question_ids, start=1
        ):

            if str(question_id) not in answers:

                return redirect(
                    "bookmark_practice",
                    question_number=number
                )

        return render(
            request,
            "questionbank/bookmarked_practice.html",
            {
                "quiz_finished": True,
                "total_questions": total_questions,
                "answered_count": answered_count,
                "correct_count": correct_count,
                "incorrect_count": incorrect_count,
                "score": score,
            }
        )

    # Retrieve the current question
    question_id = question_ids[question_number - 1]

    question = available_questions[question_id]

    options = question.options.all()

    question_key = str(question.id)

    # Check whether the question has already been answered
    saved_answer = answers.get(question_key)

    submitted = saved_answer is not None

    selected_option = None
    correct_option = None
    is_correct = None
    error = None

    # Restore previously submitted feedback
    if submitted:

        selected_option = options.filter(
            id=saved_answer["option_id"]
        ).first()

        is_correct = saved_answer["is_correct"]

        correct_option = options.filter(
            is_correct=True
        ).first()

    # =====================================
    # PROCESS STUDENT ANSWER
    # =====================================

    if request.method == "POST" and not submitted:

        option_id = request.POST.get("answer", "")

        if option_id.isdigit():

            selected_option = options.filter(
                id=option_id
            ).first()

        # Save a valid answer
        if selected_option is not None:

            answers[question_key] = {
                "option_id": selected_option.id,
                "is_correct": selected_option.is_correct,
            }

            practice["answers"] = answers

            request.session[session_key] = practice

            return redirect(
                "bookmark_practice",
                question_number=question_number
            )

        else:

            error = "Please select a valid answer."

    # Display the current question
    return render(
        request,
        "questionbank/bookmarked_practice.html",
        {
            "question": question,
            "options": options,
            "question_number": question_number,
            "total_questions": total_questions,
            "selected_option": selected_option,
            "correct_option": correct_option,
            "submitted": submitted,
            "is_correct": is_correct,
            "progress": progress,
            "error": error,
            "next_question": question_number + 1,
            "previous_question": question_number - 1,
        }
    )