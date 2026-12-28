from django.db.models import Q

from .models import MockExam


# =========================================
# PUBLIC MOCK EXAMINATIONS
# =========================================

def public_mock_exams():

    # Return only published standard examinations
    return MockExam.objects.filter(
        is_published=True,
        is_custom=False,
        owner__isnull=True
    )


# =========================================
# STUDENT EXAMINATION ACCESS
# =========================================

def accessible_mock_exams(user):

    # Prevent access by unauthenticated visitors
    if not user.is_authenticated:

        return MockExam.objects.none()

    # Students can access published standard exams
    # and custom exams belonging to themselves
    return MockExam.objects.filter(

        Q(
            is_published=True,
            is_custom=False,
            owner__isnull=True
        )

        |

        Q(
            is_custom=True,
            owner=user
        )

    )