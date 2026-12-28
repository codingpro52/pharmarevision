from django.contrib import admin

from .models import MockExam, MockExamQuestion


# =========================================
# INLINE MOCK EXAM QUESTIONS
# =========================================

class MockExamQuestionInline(admin.TabularInline):

    model = MockExamQuestion

    # Display one additional empty question field
    extra = 1

    # Select questions from the existing question bank
    raw_id_fields = ("question",)

    # Display questions in examination order
    ordering = ("position",)

    fields = (
        "position",
        "question",
    )


# =========================================
# MOCK EXAM ADMINISTRATION
# =========================================

@admin.register(MockExam)
class MockExamAdmin(admin.ModelAdmin):

    # Columns displayed in the admin panel
    list_display = (
        "title",
        "duration_minutes",
        "is_published",
        "created_at",
    )

    # Allow filtering examinations
    list_filter = (
        "is_published",
        "created_at",
    )

    # Search for examinations by title
    search_fields = (
        "title",
        "description",
    )

    # Add questions directly inside the examination
    inlines = [
        MockExamQuestionInline,
    ]

    # Prevent editing automatically generated timestamps
    readonly_fields = (
        "created_at",
        "updated_at",
    )