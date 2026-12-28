
from django.conf import settings
from django.shortcuts import redirect
from django.http import JsonResponse
from django.contrib.auth.views import redirect_to_login
from django.utils.cache import add_never_cache_headers

from .access import has_learning_access


# =========================================
# LEARNING PLATFORM ACCESS MIDDLEWARE
# =========================================

class LearningAccessMiddleware:

    def __init__(self, get_response):

        self.get_response = get_response


    def __call__(self, request):

        response = self.get_response(request)

        # Prevent protected learning pages from
        # being stored in the browser cache
        if getattr(request, "protected_learning_page", False):

            add_never_cache_headers(response)

        return response


    # =====================================
    # CHECK ACCESS BEFORE EXECUTING A VIEW
    # =====================================

    def process_view(
        self,
        request,
        view_func,
        view_args,
        view_kwargs
    ):

        # Identify the requested view
        resolver = request.resolver_match

        if resolver is None:

            return None

        view_name = resolver.url_name

        view_module = getattr(
            view_func,
            "__module__",
            ""
        )


        # =================================
        # PROTECTED ACCOUNT FEATURES
        # =================================

        protected_account_views = {

            "dashboard",

            "attempt_review",

            "practice_history",

        }


        # =================================
        # IDENTIFY PROTECTED APPLICATIONS
        # =================================

        is_questionbank_view = (
            view_module.startswith("questionbank.")
            or "questionbank" in resolver.app_names
        )

        is_mockexam_view = (
            view_module.startswith("mockexams.")
            or "mockexams" in resolver.app_names
        )

        is_protected = (

            # Protect question bank features,
            # except the public homepage
            (
                is_questionbank_view
                and view_name != "home"
            )

            # Protect all mock examination features
            or is_mockexam_view

            # Protect dashboard and practice history
            or view_name in protected_account_views

        )


        # Allow public and account management pages
        if not is_protected:

            return None


        # Mark the response as protected
        request.protected_learning_page = True


        # =================================
        # IDENTIFY AJAX AND JSON REQUESTS
        # =================================

        json_views = {

            "autosave_answer",

            "available_question_count",

        }

        expects_json = (

            view_name in json_views

            or request.headers.get(
                "X-Requested-With"
            ) == "XMLHttpRequest"

            or "application/json" in request.headers.get(
                "Accept",
                ""
            )

        )


        # =================================
        # REQUIRE AUTHENTICATION
        # =================================

        if not request.user.is_authenticated:

            if expects_json:

                return JsonResponse(
                    {
                        "error": "authentication_required",
                        "message": "Please log in again."
                    },
                    status=401
                )

            return redirect_to_login(
                request.get_full_path(),
                settings.LOGIN_URL
            )


        # =================================
        # CHECK TRIAL OR PAID MEMBERSHIP
        # =================================

        if has_learning_access(request.user):

            # Allow Django to execute the requested view
            return None


        # =================================
        # RESTRICT UNAUTHORIZED AJAX REQUESTS
        # =================================

        if expects_json:

            return JsonResponse(
                {
                    "error": "learning_access_required",

                    "message": (
                        "Your learning access is inactive "
                        "or has expired."
                    )
                },
                status=403
            )


        # =================================
        # REDIRECT TO MEMBERSHIP PAGE
        # =================================

        return redirect("trial_access")
