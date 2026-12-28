from django.db import models
from django.conf import settings

# Create your models here.

class Topic(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name
    
class Subtopic(models.Model):

    # Connect each subtopic to its parent topic
    topic = models.ForeignKey(
        Topic,
        on_delete=models.CASCADE,
        related_name="subtopics"
    )

    # Store the subtopic name
    name = models.CharField(max_length=200)

    # Display the topic and subtopic names
    def __str__(self):
        return f"{self.topic.name} - {self.name}"

class Question(models.Model):

    DIFFICULTY_CHOICES = [
        ("easy", "Easy"),
        ("medium", "Medium"),
        ("hard", "Hard"),
    ]

    subtopic = models.ForeignKey(
        Subtopic,
        on_delete=models.CASCADE,
        related_name="questions"
    )

    question_text = models.TextField()
    explanation = models.TextField()
    reference = models.TextField()

    difficulty = models.CharField(
        max_length=10,
        choices=DIFFICULTY_CHOICES,
        default="medium"
    ) 

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.question_text[:80]
    
# 4. Answer options
class AnswerOption(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="options"
    )

    answer_text = models.TextField()
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return self.answer_text


# =========================================
# 5. STUDENT QUIZ ATTEMPTS
# =========================================

class QuizAttempt(models.Model):

    # Available statuses for each quiz attempt
    STATUS_CHOICES = [
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("abandoned", "Abandoned"),
    ]

    # Identify the student attempting the quiz
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quiz_attempts"
    )

    # Identify the subtopic being attempted
    subtopic = models.ForeignKey(
        Subtopic,
        on_delete=models.CASCADE,
        related_name="quiz_attempts"
    )

    # Track the current status of the attempt
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="in_progress"
    )

    # Record the number of questions when the attempt begins
    total_questions = models.PositiveIntegerField()

    # Record when the attempt started
    started_at = models.DateTimeField(auto_now_add=True)

    # Record the student's latest activity
    updated_at = models.DateTimeField(auto_now=True)

    # Record when the attempt ended
    ended_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:

        # Display the most recent attempts first
        ordering = ["-started_at"]

        # Prevent multiple active attempts for the same subtopic
        constraints = [
            models.UniqueConstraint(
                fields=["user", "subtopic"],
                condition=models.Q(status="in_progress"),
                name="unique_active_quiz_attempt"
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.subtopic.name} - {self.status}"
    


# =========================================
# 6. INDIVIDUAL STUDENT ANSWERS
# =========================================

class StudentAnswer(models.Model):

    # Connect the answer to a particular quiz attempt
    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name="answers"
    )

    # Identify the question being answered
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="student_answers"
    )

    # Store the student's selected answer
    selected_option = models.ForeignKey(
        AnswerOption,
        on_delete=models.CASCADE,
        related_name="student_answers"
    )

    # Record whether the answer was correct when submitted
    is_correct = models.BooleanField()

    # Record when the student submitted the answer
    answered_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        # Prevent answering the same question twice
        # within a single quiz attempt
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "question"],
                name="unique_answer_per_attempt"
            )
        ]

    def __str__(self):
        return f"{self.attempt.user.username} - Question {self.question.id}"
    


# =========================================
# 7. PERMANENT FLAGGED QUESTIONS
# =========================================

class FlaggedQuestion(models.Model):

    # Identify the student who flagged the question
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="flagged_questions"
    )

    # Identify the flagged question
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="flagged_by"
    )

    # Record when the question was flagged
    flagged_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        # Display recently flagged questions first
        ordering = ["-flagged_at"]

        # Prevent a student from flagging the same question twice
        constraints = [
            models.UniqueConstraint(
                fields=["user", "question"],
                name="unique_user_flagged_question"
            )
        ]

    def __str__(self):
        return f"{self.user.username} - Question {self.question.id}"
    

# =========================================
# 8. PERMANENT BOOKMARKED QUESTIONS
# =========================================

class BookmarkedQuestion(models.Model):

    # Identify the student who bookmarked the question
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookmarked_questions"
    )

    # Identify the bookmarked question
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="bookmarked_by"
    )

    # Record when the question was bookmarked
    bookmarked_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        # Display recently bookmarked questions first
        ordering = ["-bookmarked_at"]

        # Prevent duplicate bookmarks
        constraints = [
            models.UniqueConstraint(
                fields=["user", "question"],
                name="unique_user_bookmarked_question"
            )
        ]

    def __str__(self):
        return f"{self.user.username} - Question {self.question.id}"