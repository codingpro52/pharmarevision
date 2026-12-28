# Import tools for displaying pages, retrieving records and redirecting
# Django tools for displaying pages and retrieving records
from django.shortcuts import render, get_object_or_404, redirect

# Require students to log in
from django.contrib.auth.decorators import login_required

# Record completion dates and activity
from django.utils import timezone

# Keep related database operations together
from django.db import transaction

# Restrict restart requests to POST
from django.views.decorators.http import require_POST

# Import question bank and student progress models
from .models import (
    Topic,
    Subtopic,
    Question,
    AnswerOption,
    QuizAttempt,
    StudentAnswer,
    FlaggedQuestion,
    BookmarkedQuestion,
)
# Display the homepage
def home(request):
    return render(request, "questionbank/home.html")


# Display all available revision topics
def topics(request):

    # Retrieve all topics from the database
    all_topics = Topic.objects.all()

    # Pass the topics to the HTML template
    return render(request, "questionbank/topics.html", {
        "topics": all_topics
    })


# Display subtopics belonging to a selected topic
def subtopics(request, topic_id):

    # Retrieve the selected topic using its ID
    topic = get_object_or_404(Topic, id=topic_id)

    # Retrieve all subtopics linked to the selected topic
    all_subtopics = topic.subtopics.all()

    # Pass the data to the HTML template
    return render(request, "questionbank/subtopics.html", {
        "topic": topic,
        "subtopics": all_subtopics
    })

# =========================================
# QUIZ OVERVIEW PAGE
# =========================================

@login_required
def quiz_overview(request, subtopic_id):

    # Retrieve the selected subtopic
    subtopic = get_object_or_404(Subtopic, id=subtopic_id)

    # Retrieve all questions in a consistent order
    questions = list(subtopic.questions.order_by("id"))

    total_questions = len(questions)

    # Retrieve all previous attempts by this student
    attempts = QuizAttempt.objects.filter(
        user=request.user,
        subtopic=subtopic
    )

    # Prioritize an unfinished attempt
    attempt = attempts.filter(
        status="in_progress"
    ).first()

    # Otherwise, retrieve the most recent completed attempt
    if attempt is None:
        attempt = attempts.filter(
            status="completed"
        ).first()

    # Set default values for new students
    status = "not_started"
    answered_count = 0
    correct_count = 0
    incorrect_count = 0
    accuracy = 0
    score = 0
    progress = 0
    resume_question = 1

    # Calculate previous performance if an attempt exists
    if attempt is not None:

        status = attempt.status

        saved_answers = attempt.answers.filter(
            question__in=questions
        )

        answered_count = saved_answers.count()

        correct_count = saved_answers.filter(
            is_correct=True
        ).count()

        incorrect_count = answered_count - correct_count

        # Calculate accuracy
        if answered_count:
            accuracy = round(
                correct_count / answered_count * 100
            )

        # Calculate overall score and progress
        if total_questions:

            score = (correct_count * 100) // total_questions

            progress = round(
                answered_count / total_questions * 100
            )

        # Identify previously answered questions
        answered_ids = set(
            saved_answers.values_list(
                "question_id", flat=True
            )
        )

        # Find the first unanswered question
        resume_question = total_questions + 1

        for number, question in enumerate(questions, start=1):

            if question.id not in answered_ids:

                resume_question = number
                break

    # Count permanently flagged questions
    flagged_count = FlaggedQuestion.objects.filter(
        user=request.user,
        question__subtopic=subtopic
    ).count()

    # Display the quiz overview
    return render(request, "questionbank/quiz_overview.html", {
        "subtopic": subtopic,
        "attempt": attempt,
        "status": status,
        "total_questions": total_questions,
        "answered_count": answered_count,
        "correct_count": correct_count,
        "incorrect_count": incorrect_count,
        "accuracy": accuracy,
        "score": score,
        "progress": progress,
        "resume_question": resume_question,
        "finish_question": total_questions + 1,
        "flagged_count": flagged_count,
        "attempt_count": attempts.count(),
    })


# =========================================
# RETRIEVE OR CREATE A STUDENT QUIZ ATTEMPT
# =========================================

def get_quiz_attempt(user, subtopic, total_questions):

    # Look for an unfinished quiz attempt
    active_attempt = QuizAttempt.objects.filter(
        user=user,
        subtopic=subtopic,
        status="in_progress"
    ).first()

    # Resume an existing unfinished attempt
    if active_attempt:
        return active_attempt

    # Retrieve the student's most recent attempt
    latest_attempt = QuizAttempt.objects.filter(
        user=user,
        subtopic=subtopic
    ).first()

    # Allow students to review their completed attempt
    if latest_attempt and latest_attempt.status == "completed":
        return latest_attempt

    # Create a new attempt if no suitable attempt exists
    attempt, created = QuizAttempt.objects.get_or_create(
        user=user,
        subtopic=subtopic,
        status="in_progress",
        defaults={
            "total_questions": total_questions
        }
    )

    return attempt

# Display questions, process answers and track quiz performance
# =========================================
# STUDENT QUIZ FUNCTION
# =========================================

@login_required
def quiz(request, subtopic_id, question_number=1):

    # Retrieve the selected subtopic
    subtopic = get_object_or_404(Subtopic, id=subtopic_id)

    # Retrieve questions in a consistent order
    questions = list(
        Question.objects.filter(
            subtopic=subtopic
        ).order_by("id")
    )

    total_questions = len(questions)

    # Handle empty quizzes
    if total_questions == 0:
        return render(request, "questionbank/quiz.html", {
            "subtopic": subtopic,
            "empty_quiz": True,
        })

    # Prevent invalid question numbers
    if question_number < 1:
        return redirect("quiz", subtopic_id=subtopic.id)

    # Retrieve or create the student's quiz attempt
    attempt = get_quiz_attempt(
        request.user,
        subtopic,
        total_questions
    )

    # Retrieve permanently saved student answers
    saved_answers = StudentAnswer.objects.filter(
        attempt=attempt,
        question__subtopic=subtopic
    ).select_related("selected_option")

    # Organize saved answers using question IDs
    answers = {
        answer.question_id: answer
        for answer in saved_answers
    }

    # Calculate student performance
    answered_count = len(answers)

    correct_count = sum(
        1 for answer in answers.values()
        if answer.is_correct
    )

    incorrect_count = answered_count - correct_count
    unanswered_count = total_questions - answered_count

    # Calculate accuracy and overall score
    accuracy = round(
        correct_count / answered_count * 100
    ) if answered_count else 0

    score = (correct_count * 100) // total_questions

    finish_question = total_questions + 1

    # Retrieve permanently flagged questions
    flagged_questions = set(
        FlaggedQuestion.objects.filter(
            user=request.user,
            question__subtopic=subtopic
        ).values_list("question_id", flat=True)
    )

    # =========================================
    # QUIZ RESULTS
    # =========================================

    if question_number > total_questions:

        incorrect_questions = []
        unanswered_questions = []

        # Identify incorrect and unanswered questions
        for number, question in enumerate(questions, start=1):

            saved_answer = answers.get(question.id)

            if saved_answer is None:
                unanswered_questions.append(number)

            elif not saved_answer.is_correct:
                incorrect_questions.append({
                    "number": number,
                    "text": question.question_text,
                })

        # Find the first unanswered question
        resume_question = (
            unanswered_questions[0]
            if unanswered_questions
            else None
        )

        # Determine the student's performance level
        if score < 40:

            practice_level = "Level 1 — Foundation"
            next_level = "Level 2 — Developing"
            next_level_threshold = 40

        elif score < 60:

            practice_level = "Level 2 — Developing"
            next_level = "Level 3 — Proficient"
            next_level_threshold = 60

        elif score < 80:

            practice_level = "Level 3 — Proficient"
            next_level = "Level 4 — Advanced"
            next_level_threshold = 80

        elif score < 90:

            practice_level = "Level 4 — Advanced"
            next_level = "Level 5 — Mastery"
            next_level_threshold = 90

        else:

            practice_level = "Level 5 — Mastery"
            next_level = None
            next_level_threshold = None

        # Calculate answers required for the next level
        if next_level_threshold is not None:

            required_correct = (
                next_level_threshold * total_questions + 99
            ) // 100

            questions_to_next_level = max(
                0,
                required_correct - correct_count
            )

        else:
            questions_to_next_level = 0

        # Display the results page
        return render(request, "questionbank/quiz.html", {
            "subtopic": subtopic,
            "attempt": attempt,
            "quiz_finished": True,
            "total_questions": total_questions,
            "answered_count": answered_count,
            "correct_count": correct_count,
            "incorrect_count": incorrect_count,
            "unanswered_count": unanswered_count,
            "accuracy": accuracy,
            "score": score,
            "incorrect_questions": incorrect_questions,
            "resume_question": resume_question,
            "finish_question": finish_question,
            "practice_level": practice_level,
            "next_level": next_level,
            "next_level_threshold": next_level_threshold,
            "questions_to_next_level": questions_to_next_level,
        })

    # =========================================
    # CURRENT QUESTION
    # =========================================

    question = questions[question_number - 1]

    # Retrieve available answer options
    options = question.options.all()

    # Check whether this question was previously answered
    saved_answer = answers.get(question.id)

    selected_option = None
    correct_option = None
    is_correct = None
    submitted = False
    error = None

    # Restore the previously submitted answer
    if saved_answer is not None:

        selected_option = saved_answer.selected_option
        is_correct = saved_answer.is_correct
        submitted = True

        correct_option = options.filter(
            is_correct=True
        ).first()

    # =========================================
    # PERMANENT QUESTION FLAGGING
    # =========================================

    if (
        request.method == "POST"
        and request.POST.get("action") == "toggle_flag"
    ):

        # Check whether the flag already exists
        flag, created = FlaggedQuestion.objects.get_or_create(
            user=request.user,
            question=question
        )

        # Remove an existing flag
        if not created:
            flag.delete()

        return redirect(
            "quiz_question",
            subtopic_id=subtopic.id,
            question_number=question_number
        )

    # Check current question flag status
    is_flagged = question.id in flagged_questions
    # =========================================
    # PERMANENT QUESTION BOOKMARKING
    # =========================================

    # Process the bookmark button
    if (
        request.method == "POST"
        and request.POST.get("action") == "toggle_bookmark"
    ):

        # Create a bookmark if one does not already exist
        bookmark, created = BookmarkedQuestion.objects.get_or_create(
            user=request.user,
            question=question
        )

        # Remove the bookmark if it already exists
        if not created:
            bookmark.delete()

        # Return to the current question
        return redirect(
            "quiz_question",
            subtopic_id=subtopic.id,
            question_number=question_number
        )

    # Check whether the current question is bookmarked
    is_bookmarked = BookmarkedQuestion.objects.filter(
        user=request.user,
        question=question
    ).exists()
    # =========================================
    # SAVE STUDENT ANSWERS PERMANENTLY
    # =========================================

    if request.method == "POST" and not submitted:

        # Prevent changes to closed quiz attempts
        if attempt.status != "in_progress":

            error = "Restart the quiz to begin a new attempt."

        else:

            selected_option_id = request.POST.get("answer")

            # Validate the selected answer
            if selected_option_id and selected_option_id.isdigit():

                selected_option = options.filter(
                    pk=selected_option_id
                ).first()

            if selected_option is not None:

                with transaction.atomic():

                    # Retrieve the current attempt for updating
                    locked_attempt = QuizAttempt.objects.select_for_update().get(
                        pk=attempt.pk,
                        user=request.user
                    )

                    if locked_attempt.status == "in_progress":

                        # Save the answer and prevent duplicates
                        StudentAnswer.objects.get_or_create(
                            attempt=locked_attempt,
                            question=question,
                            defaults={
                                "selected_option": selected_option,
                                "is_correct": selected_option.is_correct,
                            }
                        )

                        # Count saved answers
                        completed_answers = locked_attempt.answers.filter(
                            question__subtopic=subtopic
                        ).count()

                        # Mark the attempt completed when all questions are answered
                        if completed_answers >= total_questions:

                            locked_attempt.status = "completed"
                            locked_attempt.ended_at = timezone.now()

                        # Update attempt information
                        locked_attempt.save()

                # Redirect to display answer feedback
                return redirect(
                    "quiz_question",
                    subtopic_id=subtopic.id,
                    question_number=question_number
                )

            else:

                error = "Please select a valid answer."

    # =========================================
    # QUIZ PROGRESS AND NAVIGATION
    # =========================================

    progress = round(
        answered_count / total_questions * 100
    )

    question_navigation = []

    for number, quiz_question in enumerate(questions, start=1):

        # Assume the question is unanswered
        status = "unanswered"

        previous_answer = answers.get(quiz_question.id)

        # Determine answer status
        if previous_answer is not None:

            if previous_answer.is_correct:
                status = "correct"
            else:
                status = "incorrect"

        # Create navigation information
        question_navigation.append({
            "number": number,
            "status": status,
            "is_current": number == question_number,
            "is_flagged": quiz_question.id in flagged_questions,
        })

    # =========================================
    # DISPLAY THE QUIZ
    # =========================================

    return render(request, "questionbank/quiz.html", {
        "subtopic": subtopic,
        "attempt": attempt,
        "question": question,
        "options": options,
        "question_number": question_number,
        "total_questions": total_questions,
        "selected_option": selected_option,
        "correct_option": correct_option,
        "is_correct": is_correct,
        "submitted": submitted,
        "progress": progress,
        "next_question": question_number + 1,
        "previous_question": question_number - 1,
        "finish_question": finish_question,
        "quiz_finished": False,
        "answered_count": answered_count,
        "correct_count": correct_count,
        "incorrect_count": incorrect_count,
        "unanswered_count": unanswered_count,
        "accuracy": accuracy,
        "score": score,
        "error": error,
        "question_navigation": question_navigation,
        "is_flagged": is_flagged,
        "is_bookmarked": is_bookmarked
    })


# =========================================
# RESTART QUIZ WITHOUT DELETING HISTORY
# =========================================

@login_required
@require_POST
def restart_quiz(request, subtopic_id):

    # Retrieve the selected subtopic
    subtopic = get_object_or_404(Subtopic, id=subtopic_id)

    # Count available questions
    total_questions = subtopic.questions.count()

    if total_questions == 0:
        return redirect("quiz", subtopic_id=subtopic.id)

    with transaction.atomic():
            # Clear flags for this student and subtopic
        FlaggedQuestion.objects.filter(
            user=request.user,
            question__subtopic=subtopic
        ).delete()

        # Close any unfinished attempts
        QuizAttempt.objects.filter(
            user=request.user,
            subtopic=subtopic,
            status="in_progress"
        ).update(
            status="abandoned",
            ended_at=timezone.now(),
            updated_at=timezone.now()
        )

        # Create a fresh quiz attempt
        QuizAttempt.objects.get_or_create(
            user=request.user,
            subtopic=subtopic,
            status="in_progress",
            defaults={
                "total_questions": total_questions
            }
        )

    # Return to the first question
    return redirect(
        "quiz",
        subtopic_id=subtopic.id
    )



# =========================================
# Bookmarked QUESTIONS PAGE
# =========================================

@login_required
def bookmarked_questions(request):

    # Retrieve all questions bookmarked by the current student
    bookmarks = BookmarkedQuestion.objects.filter(
        user=request.user
    ).select_related(
        "question",
        "question__subtopic",
        "question__subtopic__topic"
    )

    # Count all saved questions before applying filters
    total_bookmarks = bookmarks.count()

    # Retrieve available topics containing saved questions
    available_topics = Topic.objects.filter(
        subtopics__questions__bookmarked_by__user=request.user
    ).distinct().order_by("name")

    # Retrieve selected filters from the URL
    selected_topic = request.GET.get("topic", "")
    selected_difficulty = request.GET.get("difficulty", "")

    # Filter bookmarks by topic
    if selected_topic in {str(topic.id) for topic in available_topics}:

        bookmarks = bookmarks.filter(
            question__subtopic__topic_id=selected_topic
        )

    # Filter bookmarks by difficulty
    if selected_difficulty in ["easy", "medium", "hard"]:

        bookmarks = bookmarks.filter(
            question__difficulty=selected_difficulty
        )

    # Display saved questions and filters
    return render(request, "questionbank/bookmarked_questions.html", {
        "bookmarks": bookmarks,
        "total_bookmarks": total_bookmarks,
        "filtered_count": bookmarks.count(),
        "available_topics": available_topics,
        "selected_topic": selected_topic,
        "selected_difficulty": selected_difficulty,
    })


# =========================================
# REMOVE A Bookmarked QUESTION
# =========================================

@login_required
@require_POST
def remove_bookmark(request, question_id):

    # Remove only the current student's bookmark
    BookmarkedQuestion.objects.filter(
        user=request.user,
        question_id=question_id
    ).delete()

    # Return to the bookmarked questions page
    return redirect("bookmarked_questions")


# =========================================
# BOOKMARKED QUESTION DETAILS
# =========================================

@login_required
def bookmarked_question_detail(request, question_id):

    # Retrieve a question bookmarked by the current student
    bookmark = get_object_or_404(
        BookmarkedQuestion.objects.select_related(
            "question",
            "question__subtopic",
            "question__subtopic__topic"
        ),
        user=request.user,
        question_id=question_id
    )

    # Retrieve the bookmarked question
    question = bookmark.question

    # Retrieve all available answer options
    options = question.options.all()

    # Retrieve the correct answer
    correct_options = options.filter(is_correct=True)

    # Display the question details
    return render(
        request,
        "questionbank/bookmarked_question_detail.html",
        {
            "bookmark": bookmark,
            "question": question,
            "options": options,
            "correct_options": correct_options,
        }
    )