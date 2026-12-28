
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse

from questionbank.models import (
    Topic,
    Subtopic,
    Question,
    AnswerOption,
    BookmarkedQuestion,
)

from .models import (
    MockExam,
    MockExamQuestion,
)

from .access import (
    public_mock_exams,
    accessible_mock_exams,
)

from .custom_exam_service import get_eligible_questions


# =========================================
# CUSTOM EXAMINATION AUTOMATED TESTS
# =========================================

class CustomExamTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        # Create two separate student accounts
        User = get_user_model()

        cls.student = User.objects.create_user(
            username="teststudent",
            password="TestPassword123!"
        )

        cls.other_student = User.objects.create_user(
            username="otherstudent",
            password="TestPassword123!"
        )

        # Create a sample topic
        cls.topic = Topic.objects.create(
            name="Test Pharmacy Law"
        )

        # Create a sample subtopic
        cls.subtopic = Subtopic.objects.create(
            topic=cls.topic,
            name="Test Controlled Drugs"
        )

        # Create a valid multiple-choice question
        cls.question = Question.objects.create(
            subtopic=cls.subtopic,
            question_text="Sample test question",
            explanation="Sample explanation",
            reference="Sample reference",
            difficulty="medium"
        )

        # Create one correct and one incorrect option
        AnswerOption.objects.create(
            question=cls.question,
            answer_text="Correct option",
            is_correct=True
        )

        AnswerOption.objects.create(
            question=cls.question,
            answer_text="Incorrect option",
            is_correct=False
        )

        # Create a standard published examination
        cls.standard_exam = MockExam.objects.create(
            title="Standard Test Exam",
            duration_minutes=10,
            is_published=True
        )

        # Create a private custom examination
        cls.custom_exam = MockExam.objects.create(
            title="Private Test Exam",
            duration_minutes=10,
            is_custom=True,
            owner=cls.student,
            is_published=False
        )

        # Assign questions to both examinations
        for exam in [
            cls.standard_exam,
            cls.custom_exam
        ]:

            MockExamQuestion.objects.create(
                exam=exam,
                question=cls.question,
                position=1
            )


    # =====================================
    # TEST PUBLIC EXAMINATION PRIVACY
    # =====================================

    def test_public_library_excludes_custom_exams(self):

        exams = public_mock_exams()

        self.assertIn(
            self.standard_exam,
            exams
        )

        self.assertNotIn(
            self.custom_exam,
            exams
        )


    # =====================================
    # TEST CUSTOM EXAM OWNERSHIP
    # =====================================

    def test_owner_can_access_custom_exam(self):

        exams = accessible_mock_exams(
            self.student
        )

        self.assertIn(
            self.custom_exam,
            exams
        )


    def test_other_student_cannot_access_custom_exam(self):

        exams = accessible_mock_exams(
            self.other_student
        )

        self.assertNotIn(
            self.custom_exam,
            exams
        )


    # =====================================
    # TEST DIRECT URL ACCESS
    # =====================================

    def test_private_exam_overview_is_protected(self):

        self.client.force_login(
            self.other_student
        )

        response = self.client.get(
            reverse(
                "mockexams:exam_overview",
                args=[self.custom_exam.id]
            )
        )

        self.assertEqual(
            response.status_code,
            404
        )


    def test_private_exam_start_is_protected(self):

        self.client.force_login(
            self.other_student
        )

        response = self.client.post(
            reverse(
                "mockexams:start_exam",
                args=[self.custom_exam.id]
            )
        )

        self.assertEqual(
            response.status_code,
            404
        )


    # =====================================
    # TEST DUPLICATE QUESTION PREVENTION
    # =====================================

    def test_overlapping_topics_do_not_duplicate_questions(self):

        questions = get_eligible_questions(
            topics=[self.topic],
            subtopics=[self.subtopic],
            difficulty="mixed",
            user=self.student
        )

        self.assertEqual(
            questions.count(),
            1
        )


    # =====================================
    # TEST DIFFICULTY FILTER
    # =====================================

    def test_difficulty_filter(self):

        questions = get_eligible_questions(
            topics=[self.topic],
            subtopics=[],
            difficulty="hard",
            user=self.student
        )

        self.assertEqual(
            questions.count(),
            0
        )


    # =====================================
    # TEST BOOKMARK PRIVACY
    # =====================================

    def test_bookmarked_questions_are_private(self):

        BookmarkedQuestion.objects.create(
            user=self.other_student,
            question=self.question
        )

        questions = get_eligible_questions(
            topics=[self.topic],
            subtopics=[],
            difficulty="mixed",
            user=self.student,
            question_source="bookmarked"
        )

        self.assertEqual(
            questions.count(),
            0
        )

        # Bookmark the same question for the current student
        BookmarkedQuestion.objects.create(
            user=self.student,
            question=self.question
        )

        self.assertEqual(
            questions.count(),
            1
        )


    # =====================================
    # TEST LIVE QUESTION AVAILABILITY
    # =====================================

    def test_live_available_question_count(self):

        self.client.force_login(
            self.student
        )

        response = self.client.get(
            reverse(
                "mockexams:available_question_count"
            ),
            {
                "topics": [self.topic.id],
                "difficulty": "mixed",
                "question_source": "all",
            }
        )

        self.assertEqual(
            response.status_code,
            200
        )

        self.assertEqual(
            response.json()["available_count"],
            1
        )
