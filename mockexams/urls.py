from django.urls import path

from . import views


# Mock examination URL namespace
app_name = "mockexams"


urlpatterns = [

    # Available examinations
    path(
        "",
        views.exam_list,
        name="exam_list"
    ),

    # Individual examination overview
    path(
        "<int:exam_id>/",
        views.exam_overview,
        name="exam_overview"
    ),

    # Start a new examination attempt
    path(
        "<int:exam_id>/start/",
        views.start_exam,
        name="start_exam"
    ),

    # Student examination player
    path(
        "attempt/<int:attempt_id>/",
        views.exam_player,
        name="exam_player"
    ),
    
    # Navigate to individual examination questions
    path(
        "attempt/<int:attempt_id>/question/<int:question_number>/",
        views.exam_player,
        name="exam_question"
    ),

    # Completed examination results
    path(
        "attempt/<int:attempt_id>/results/",
        views.exam_results,
        name="exam_results"
    ),

    # Student mock examination history
    path(
        "history/",
        views.exam_history,
        name="exam_history"
    ),
    # Automatically save examination answers
    path(
        "attempt/<int:attempt_id>/question/<int:question_number>/autosave/",
        views.autosave_answer,
        name="autosave_answer"
    ),
    # Generate a personalized mock examination
    path(
        "custom/create/",
        views.create_custom_exam,
        name="create_custom_exam"
    ),

    # Live available question counter
    path(
        "custom/available-questions/",
        views.available_question_count,
        name="available_question_count"
    ),

    # Personal custom examination library
    path(
        "custom/my-exams/",
        views.my_custom_exams,
        name="my_custom_exams"
    ),

]