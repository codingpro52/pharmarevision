from django.urls import path
from . import views
from . import bookmark_practice

urlpatterns = [
    path("", views.home, name="home"),
    path("topics/", views.topics, name="topics"),
    path("topics/<int:topic_id>/", views.subtopics, name="subtopics"),
    path(
        "quiz/<int:subtopic_id>/",
        views.quiz,
        name="quiz"
    ),

    # Display a specific question within a quiz
    path(
        "quiz/<int:subtopic_id>/<int:question_number>/",
        views.quiz,
        name="quiz_question"
    ),

    # Reset saved quiz progress and restart the quiz
    path(
        "quiz/<int:subtopic_id>/restart/",
        views.restart_quiz,
        name="restart_quiz"
    ),
    # Quiz overview before starting practice
    path(
        "quiz/<int:subtopic_id>/overview/",
        views.quiz_overview,
        name="quiz_overview"
    ),
    # Display permanently bookmarked questions
    path(
        "bookmarked-questions/",
        views.bookmarked_questions,
        name="bookmarked_questions"
    ),

    # Remove a bookmarked question
    path(
        "bookmarked-questions/remove/<int:question_id>/",
        views.remove_bookmark,
        name="remove_bookmark"
    ),
    # View an individual bookmarked question
    path(
        "bookmarked-questions/<int:question_id>/",
        views.bookmarked_question_detail,
        name="bookmarked_question_detail"
    ),
    # Start independent bookmark practice
    path(
        "bookmarked-questions/practice/start/",
        bookmark_practice.start_bookmark_practice,
        name="start_bookmark_practice"
    ),

    # Display bookmark practice questions
    path(
        "bookmarked-questions/practice/<int:question_number>/",
        bookmark_practice.bookmark_practice,
        name="bookmark_practice"
    ),
]