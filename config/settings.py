
"""
Django settings for PharmaRevision.

Supports both local development and production
deployment on Render.
"""

from pathlib import Path
import os
import dj_database_url


# =========================================
# PROJECT DIRECTORY
# =========================================

BASE_DIR = Path(__file__).resolve().parent.parent


# =========================================
# ENVIRONMENT CONFIGURATION
# =========================================

# Detect whether Django is running on Render
IS_PRODUCTION = (
    os.environ.get("RENDER") == "true"
    or os.environ.get("DJANGO_ENV") == "production"
)

# Enable debug mode only during local development
DEBUG = not IS_PRODUCTION


# =========================================
# DJANGO SECRET KEY
# =========================================

if IS_PRODUCTION:

    # Production key must be supplied securely
    # through the Render environment settings
    SECRET_KEY = os.environ["SECRET_KEY"]

else:

    # Retrieve the private local development key
    SECRET_KEY = (
        BASE_DIR / ".django-secret.key"
    ).read_text().strip()


# =========================================
# ALLOWED HOSTS
# =========================================

ALLOWED_HOSTS = []

CSRF_TRUSTED_ORIGINS = []

if IS_PRODUCTION:

    # Render automatically provides the hostname
    RENDER_HOSTNAME = os.environ["RENDER_EXTERNAL_HOSTNAME"]

    ALLOWED_HOSTS.append(RENDER_HOSTNAME)

    CSRF_TRUSTED_ORIGINS.append(
        f"https://{RENDER_HOSTNAME}"
    )

else:

    # Allow local development
    ALLOWED_HOSTS = [
        "localhost",
        "127.0.0.1",
        "[::1]",
    ]


# =========================================
# INSTALLED APPLICATIONS
# =========================================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # PharmaRevision applications
    "questionbank",
    "accounts",
    "mockexams",
]


# =========================================
# MIDDLEWARE
# =========================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",

    # Serve static files in production
    "whitenoise.middleware.WhiteNoiseMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",

    # Enforce trial and paid membership access
    "accounts.middleware.LearningAccessMiddleware",

    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# =========================================
# URL CONFIGURATION
# =========================================

ROOT_URLCONF = "config.urls"


# =========================================
# TEMPLATE CONFIGURATION
# =========================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",

        "DIRS": [],

        "APP_DIRS": True,

        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",

                # Global study streak indicator
                "accounts.context_processors.student_study_streak",

                # Global membership status indicator
                "accounts.context_processors.membership_status",
            ],
        },
    },
]


# =========================================
# WSGI APPLICATION
# =========================================

WSGI_APPLICATION = "config.wsgi.application"


# =========================================
# DATABASE CONFIGURATION
# =========================================

if IS_PRODUCTION:

    # Use the persistent PostgreSQL database
    # hosted on Neon
    DATABASES = {
        "default": dj_database_url.parse(
            os.environ["DATABASE_URL"],
            conn_max_age=0,
            ssl_require=True,
        )
    }

else:

    # Continue using the existing local SQLite database
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# =========================================
# PASSWORD VALIDATION
# =========================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# =========================================
# INTERNATIONALIZATION
# =========================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


# =========================================
# STATIC FILES
# =========================================

# Public URL for CSS, JavaScript and images
STATIC_URL = "/static/"

# Directory containing collected static files
STATIC_ROOT = BASE_DIR / "staticfiles"


# Configure static file storage
STORAGES = {
    "default": {
        "BACKEND": (
            "django.core.files.storage.FileSystemStorage"
        ),
    },

    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage."
            "CompressedManifestStaticFilesStorage"
        ),
    },
}


# =========================================
# DEFAULT PRIMARY KEY
# =========================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# =========================================
# USER AUTHENTICATION SETTINGS
# =========================================

# Page used when authentication is required
LOGIN_URL = "login"

# Redirect students after successful login
LOGIN_REDIRECT_URL = "dashboard"

# Redirect students after logout
LOGOUT_REDIRECT_URL = "home"


# =========================================
# BREVO EMAIL CONFIGURATION
# =========================================

# Retrieve the API key from environment variables
BREVO_API_KEY = os.environ.get("BREVO_API_KEY")

# Use our existing custom Brevo email backend
MAILERS = {
    "default": {
        "BACKEND": "accounts.email_backend.BrevoEmailBackend",

        "OPTIONS": {
            "api_key": BREVO_API_KEY,
            "timeout": 20,
        },
    },
}

# Default sender for PharmaRevision emails
DEFAULT_FROM_EMAIL = (
    "PharmaRevision <pharmarevis@gmail.com>"
)


# =========================================
# PASSWORD RECOVERY SECURITY
# =========================================

# Password reset links expire after one hour
PASSWORD_RESET_TIMEOUT = 3600


# =========================================
# GENERAL SECURITY SETTINGS
# =========================================

# Prevent JavaScript from reading session cookies
SESSION_COOKIE_HTTPONLY = True

# Prevent unauthorized iframe embedding
X_FRAME_OPTIONS = "DENY"

# Prevent browser MIME type guessing
SECURE_CONTENT_TYPE_NOSNIFF = True


# =========================================
# PRODUCTION HTTPS SECURITY
# =========================================

if IS_PRODUCTION:

    # Recognize HTTPS requests forwarded by Render
    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https",
    )

    # Redirect insecure requests to HTTPS
    SECURE_SSL_REDIRECT = True

    # Send authentication cookies only over HTTPS
    SESSION_COOKIE_SECURE = True

    # Send CSRF cookies only over HTTPS
    CSRF_COOKIE_SECURE = True

    # Initial HTTP Strict Transport Security policy
    SECURE_HSTS_SECONDS = 3600

    # Expand these settings after HTTPS testing
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False

    SECURE_HSTS_PRELOAD = False

# =========================================
# CSRF SECURITY ERROR LOGGING
# =========================================

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,

    "handlers": {
        "csrf_console": {
            "class": "logging.StreamHandler",
            "level": "WARNING",
        },
    },

    "loggers": {
        "django.security.csrf": {
            "handlers": ["csrf_console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}