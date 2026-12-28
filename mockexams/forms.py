from django import forms

from questionbank.models import Topic, Subtopic


# =========================================
# CUSTOM MOCK EXAMINATION FORM
# =========================================

class CustomMockExamForm(forms.Form):

    # Available question quantities
    QUESTION_CHOICES = [
        (5, "5 questions"),
        (10, "10 questions"),
        (20, "20 questions"),
        (30, "30 questions"),
        (50, "50 questions"),
        (100, "100 questions"),
    ]

    # Available examination durations
    DURATION_CHOICES = [
        (5, "5 minutes"),
        (10, "10 minutes"),
        (15, "15 minutes"),
        (30, "30 minutes"),
        (45, "45 minutes"),
        (60, "60 minutes"),
        (90, "90 minutes"),
        (120, "120 minutes"),
    ]

    # Available difficulty levels
    DIFFICULTY_CHOICES = [
        ("mixed", "Mixed difficulty"),
        ("easy", "Easy"),
        ("medium", "Medium"),
        ("hard", "Hard"),
    ]

        # Available question selection modes
    QUESTION_SOURCE_CHOICES = [
        ("all", "All Questions"),
        ("incorrect", "Previously Incorrect"),
        ("unanswered", "Unanswered Questions"),
        ("bookmarked", "Bookmarked Questions"),
    ]

    # Optional personalized examination name
    title = forms.CharField(
        max_length=100,
        required=False,
        label="Examination name",
        widget=forms.TextInput(
            attrs={
                "placeholder": "e.g. My Pharmacy Law Revision"
            }
        )
    )


    # Select entire topics
    topics = forms.ModelMultipleChoiceField(
        queryset=Topic.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Select topics"
    )


    # Select individual subtopics
    subtopics = forms.ModelMultipleChoiceField(
        queryset=Subtopic.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Select individual subtopics"
    )

        # Select which questions to include
    question_source = forms.ChoiceField(
        choices=QUESTION_SOURCE_CHOICES,
        initial="all",
        label="Question Selection Mode",
        widget=forms.RadioSelect
    )

    # Select the difficulty level
    difficulty = forms.ChoiceField(
        choices=DIFFICULTY_CHOICES,
        initial="mixed"
    )


    # Select the number of questions
    question_count = forms.TypedChoiceField(
        choices=QUESTION_CHOICES,
        coerce=int,
        initial=10,
        label="Number of questions"
    )


    # Select the examination duration
    duration_minutes = forms.TypedChoiceField(
        choices=DURATION_CHOICES,
        coerce=int,
        initial=15,
        label="Examination duration"
    )


    # =====================================
    # LOAD AVAILABLE TOPICS AND SUBTOPICS
    # =====================================

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        # Only display topics containing questions
        self.fields["topics"].queryset = (
            Topic.objects.filter(
                subtopics__questions__isnull=False
            ).distinct().order_by("name")
        )

        # Only display subtopics containing questions
        self.fields["subtopics"].queryset = (
            Subtopic.objects.filter(
                questions__isnull=False
            ).select_related(
                "topic"
            ).distinct().order_by(
                "topic__name",
                "name"
            )
        )

        # Display the parent topic alongside each subtopic
        self.fields["subtopics"].label_from_instance = (
            lambda subtopic:
            f"{subtopic.topic.name} — {subtopic.name}"
        )


    # =====================================
    # VALIDATE STUDENT SELECTIONS
    # =====================================

    def clean(self):

        cleaned_data = super().clean()

        topics = cleaned_data.get("topics")

        subtopics = cleaned_data.get("subtopics")

        # Require at least one topic or subtopic
        if not topics and not subtopics:

            raise forms.ValidationError(
                "Please select at least one topic "
                "or subtopic."
            )

        return cleaned_data