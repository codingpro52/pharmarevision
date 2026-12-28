

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth import get_user_model

from .models import (
    EmailVerification,
    FreeTrial,
    PremiumAccess,
    TrialSettings,
)

from .access import has_learning_access


# =========================================
# MEMBERSHIP ACCESS AUTOMATED TESTS
# =========================================

class MembershipAccessTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        # Create a temporary student account
        cls.student = get_user_model().objects.create_user(
            username="membership_test_student",
            email="student@example.com",
            password="TestPassword123!"
        )

        # Verify the student's email address
        EmailVerification.objects.create(
            user=cls.student,
            verified_email=cls.student.email,
            verified_at=timezone.now()
        )

        # Configure a three-day free trial
        TrialSettings.objects.update_or_create(
            pk=1,
            defaults={
                "is_enabled": True,
                "trial_days": 3,
            }
        )


    def setUp(self):

        # Log in before each test
        self.client.force_login(self.student)


    # =====================================
    # TEST 1: NO ACTIVE MEMBERSHIP
    # =====================================

    def test_no_access_without_membership(self):

        self.assertFalse(
            has_learning_access(self.student)
        )

        response = self.client.get(
            reverse("dashboard")
        )

        self.assertRedirects(
            response,
            reverse("trial_access"),
            fetch_redirect_response=False
        )


    # =====================================
    # TEST 2: VISITING THE TRIAL PAGE
    # =====================================

    def test_visiting_page_does_not_start_trial(self):

        response = self.client.get(
            reverse("trial_access")
        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            FreeTrial.objects.filter(
                user=self.student
            ).exists()
        )


    # =====================================
    # TEST 3: ACTIVATE FREE TRIAL
    # =====================================

    def test_student_can_activate_trial(self):

        response = self.client.post(
            reverse("trial_access")
        )

        self.assertRedirects(
            response,
            reverse("trial_access"),
            fetch_redirect_response=False
        )

        trial = FreeTrial.objects.get(
            user=self.student
        )

        self.assertTrue(trial.is_active)

        self.assertEqual(
            trial.expires_at - trial.starts_at,
            timedelta(days=3)
        )

        self.assertTrue(
            has_learning_access(self.student)
        )


    # =====================================
    # TEST 4: ACTIVE TRIAL ALLOWS STUDYING
    # =====================================

    def test_active_trial_allows_learning_access(self):

        FreeTrial.objects.create(
            user=self.student,
            starts_at=timezone.now(),
            expires_at=timezone.now() + timedelta(days=3)
        )

        # Check question bank access
        response = self.client.get(
            reverse("topics")
        )

        self.assertEqual(response.status_code, 200)

        # Check mock examination access
        response = self.client.get(
            reverse("mockexams:exam_list")
        )

        self.assertEqual(response.status_code, 200)


    # =====================================
    # TEST 5: EXPIRED TRIAL BLOCKS ACCESS
    # =====================================

    def test_expired_trial_blocks_learning_access(self):

        FreeTrial.objects.create(
            user=self.student,
            starts_at=timezone.now() - timedelta(days=4),
            expires_at=timezone.now() - timedelta(days=1)
        )

        self.assertFalse(
            has_learning_access(self.student)
        )

        protected_pages = [
            reverse("dashboard"),
            reverse("topics"),
            reverse("mockexams:exam_list"),
        ]

        for page in protected_pages:

            with self.subTest(page=page):

                response = self.client.get(page)

                self.assertRedirects(
                    response,
                    reverse("trial_access"),
                    fetch_redirect_response=False
                )


    # =====================================
    # TEST 6: PREVENT REPEATED FREE TRIALS
    # =====================================

    def test_student_cannot_restart_expired_trial(self):

        trial = FreeTrial.objects.create(
            user=self.student,
            starts_at=timezone.now() - timedelta(days=4),
            expires_at=timezone.now() - timedelta(days=1)
        )

        original_expiry = trial.expires_at

        # Attempt to activate another trial
        self.client.post(
            reverse("trial_access")
        )

        trial.refresh_from_db()

        # Ensure that the original expiry is unchanged
        self.assertEqual(
            trial.expires_at,
            original_expiry
        )

        self.assertEqual(
            FreeTrial.objects.filter(
                user=self.student
            ).count(),
            1
        )

        self.assertFalse(
            has_learning_access(self.student)
        )


    # =====================================
    # TEST 7: UNVERIFIED EMAIL
    # =====================================

    def test_unverified_student_cannot_start_trial(self):

        EmailVerification.objects.filter(
            user=self.student
        ).delete()

        self.client.post(
            reverse("trial_access")
        )

        self.assertFalse(
            FreeTrial.objects.filter(
                user=self.student
            ).exists()
        )


    # =====================================
    # TEST 8: ACTIVE PAID MEMBERSHIP
    # =====================================

    def test_active_membership_allows_access(self):

        PremiumAccess.objects.create(
            user=self.student,
            starts_at=timezone.now(),
            expires_at=timezone.now() + timedelta(days=30)
        )

        self.assertTrue(
            has_learning_access(self.student)
        )

        response = self.client.get(
            reverse("topics")
        )

        self.assertEqual(response.status_code, 200)


    # =====================================
    # TEST 9: EXPIRED PAID MEMBERSHIP
    # =====================================

    def test_expired_membership_blocks_access(self):

        PremiumAccess.objects.create(
            user=self.student,
            starts_at=timezone.now() - timedelta(days=40),
            expires_at=timezone.now() - timedelta(days=10)
        )

        self.assertFalse(
            has_learning_access(self.student)
        )

        response = self.client.get(
            reverse("dashboard")
        )

        self.assertRedirects(
            response,
            reverse("trial_access"),
            fetch_redirect_response=False
        )
