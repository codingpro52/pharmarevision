
from django.contrib import admin
from django.forms.models import BaseInlineFormSet
from django.core.exceptions import ValidationError
from .models import Topic, Subtopic, Question, AnswerOption
from .models import QuizAttempt, StudentAnswer, FlaggedQuestion

@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Subtopic)
class SubtopicAdmin(admin.ModelAdmin):
    list_display = ("name", "topic")
    list_filter = ("topic",)
    search_fields = ("name",)


class AnswerOptionFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()

        if any(self.errors):
            return

        options = [
            form.cleaned_data
            for form in self.forms
            if form.cleaned_data
            and not form.cleaned_data.get("DELETE")
        ]

        if len(options) != 5:
            raise ValidationError(
                "Please provide exactly five answer options."
            )

        correct_count = sum(
            option.get("is_correct", False)
            for option in options
        )

        if correct_count != 1:
            raise ValidationError(
                "Please select exactly one correct answer."
            )


class AnswerOptionInline(admin.TabularInline):
    model = AnswerOption
    formset = AnswerOptionFormSet
    extra = 5
    max_num = 5


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = (
        "question_text",
        "subtopic",
        "difficulty",
        "created_at",
    )

    list_filter = (
        "difficulty",
        "subtopic__topic",
        "subtopic",
    )

    search_fields = (
        "question_text",
        "explanation",
    )

    inlines = [AnswerOptionInline]


admin.site.site_header = "Pharmacy Revision Administration"
admin.site.site_title = "Pharmacy Revision"
admin.site.index_title = "Question Bank Management"

# =========================================
# STUDENT QUIZ ATTEMPT ADMIN
# =========================================

@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):

    # Columns displayed in the admin panel
    list_display = (
        "user",
        "subtopic",
        "status",
        "total_questions",
        "started_at",
        "ended_at",
    )

    # Filter quiz attempts
    list_filter = ("status", "subtopic")

    # Search for students or subtopics
    search_fields = (
        "user__username",
        "subtopic__name",
    )


# =========================================
# STUDENT ANSWER ADMIN
# =========================================

@admin.register(StudentAnswer)
class StudentAnswerAdmin(admin.ModelAdmin):

    # Display saved student answers
    list_display = (
        "attempt",
        "question",
        "selected_option",
        "is_correct",
        "answered_at",
    )

    # Filter correct and incorrect answers
    list_filter = ("is_correct",)

    # Search student answers
    search_fields = (
        "attempt__user__username",
        "question__question_text",
    )


# =========================================
# FLAGGED QUESTION ADMIN
# =========================================

@admin.register(FlaggedQuestion)
class FlaggedQuestionAdmin(admin.ModelAdmin):

    # Display permanently flagged questions
    list_display = (
        "user",
        "question",
        "flagged_at",
    )

    # Search flagged questions
    search_fields = (
        "user__username",
        "question__question_text",
    )


# =========================================
# ANSWER OPTION ADMIN
# =========================================

@admin.register(AnswerOption)
class AnswerOptionAdmin(admin.ModelAdmin):

    # Display answer details
    list_display = ("question", "answer_text", "is_correct")

    # Filter correct and incorrect options
    list_filter = ("is_correct",)

    # Search questions and answers
    search_fields = ("question__question_text", "answer_text")