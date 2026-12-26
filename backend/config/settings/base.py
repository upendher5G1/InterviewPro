from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
env = environ.Env()
environ.Env.read_env(BASE_DIR.parent / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "corsheaders",
    "django_filters",
    "channels",
    # local
    "apps.common",
    "apps.accounts",
    "apps.companies",
    "apps.candidates",
    "apps.job_roles",
    "apps.resumes",
    "apps.jobs",
    "apps.applications",
    "apps.question_bank",
    "apps.interviews",
    "apps.evaluations",
    "apps.ai_interviewer",
    "apps.communications",
    "apps.notifications",
    "apps.subscriptions",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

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
            ],
        },
    },
]

DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"]["CONN_MAX_AGE"] = 60

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- Private file storage (resumes, recordings). Never served from a public URL. -------------------------
PRIVATE_MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", default=str(BASE_DIR / "private_media")))
_private_storage = {
    "BACKEND": "django.core.files.storage.FileSystemStorage",
    "OPTIONS": {"location": str(PRIVATE_MEDIA_ROOT)},
}
if env("AWS_STORAGE_BUCKET_NAME", default=""):
    _private_storage = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("AWS_STORAGE_BUCKET_NAME"),
            "endpoint_url": env("AWS_S3_ENDPOINT_URL", default=None),
            "access_key": env("AWS_ACCESS_KEY_ID", default=None),
            "secret_key": env("AWS_SECRET_ACCESS_KEY", default=None),
            "region_name": env("AWS_S3_REGION_NAME", default=None),
            "default_acl": "private",
            "querystring_auth": True,
            "file_overwrite": False,
        },
    }
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    "private": _private_storage,
}

# ---- Redis / Channels / Celery ------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL")
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_URL]},
    }
}
# Shared cache (throttle counters, single-use WebSocket tickets) must be visible to every worker process.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL,
                      "KEY_PREFIX": "interviewpro"}}
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300
CELERY_BEAT_SCHEDULE = {
    "purge-expired-recordings": {"task": "apps.common.tasks.purge_expired_recordings", "schedule": 6 * 60 * 60},
}

# ---- Email / auth behaviour ---------------------------------------------------------------------------
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="InterviewPro AI <no-reply@interviewpro.local>")
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173")
EMAIL_VERIFICATION_MAX_AGE = 60 * 60 * 48  # seconds
PASSWORD_RESET_TIMEOUT = 60 * 60  # seconds
REQUIRE_VERIFIED_EMAIL_FOR_LOGIN = env.bool("REQUIRE_VERIFIED_EMAIL_FOR_LOGIN", default=False)
TRUST_PROXY_HEADERS = env.bool("TRUST_PROXY_HEADERS", default=False)  # read X-Forwarded-For for audit IPs
WS_TICKET_TTL = 60  # seconds; short-lived ticket used to open WebSocket connections

# ---- CORS / CSRF --------------------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:5173"])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# ---- DRF ----------------------------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "600/min",
        "auth": "10/min",
        "auth_email": "5/min",
        "upload": "20/min",
        "ai": "120/min",
        "code_run": "30/min",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "InterviewPro AI API",
    "DESCRIPTION": "AI-powered and human-to-human interview platform",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

# ---- Resumes ------------------------------------------------------------------------------------------
RESUME_MAX_BYTES = 5 * 1024 * 1024
RESUME_MAX_PAGES = 15
RESUME_TEXT_MAX_CHARS = 30000
RECORDING_RETENTION_DAYS = env.int("RECORDING_RETENTION_DAYS", default=30)
RECORDING_MAX_BYTES = env.int("RECORDING_MAX_BYTES", default=300 * 1024 * 1024)

# ---- Interview engine ---------------------------------------------------------------------------------
INTERVIEW_ANSWER_GRACE_SECONDS = 5
INTERVIEW_HISTORY_WINDOW_DEFAULT = 5
INTERVIEW_DEFAULT_PASSING_SCORE = 70

# ---- Provider selection (all provider-independent; see services/*) ------------------------------------
AI_PROVIDER = env("AI_PROVIDER", default="mock")  # mock | openai_compatible | anthropic
AI_API_KEY = env("AI_API_KEY", default="")
AI_BASE_URL = env("AI_BASE_URL", default="https://api.openai.com/v1")
AI_MODEL = env("AI_MODEL", default="")
AI_TIMEOUT_SECONDS = env.int("AI_TIMEOUT_SECONDS", default=60)
AI_JSON_MODE = env.bool("AI_JSON_MODE", default=True)  # ask OpenAI-compatible APIs for JSON-only replies

STT_PROVIDER = env("STT_PROVIDER", default="browser")  # browser | openai_compatible
TTS_PROVIDER = env("TTS_PROVIDER", default="browser")  # browser | openai_compatible
SPEECH_API_KEY = env("SPEECH_API_KEY", default="")
SPEECH_BASE_URL = env("SPEECH_BASE_URL", default="https://api.openai.com/v1")
STT_MODEL = env("STT_MODEL", default="whisper-1")
TTS_MODEL = env("TTS_MODEL", default="tts-1")
TTS_VOICE = env("TTS_VOICE", default="alloy")
AVATAR_PROVIDER = env("AVATAR_PROVIDER", default="none")  # none (no provider integrated yet)

VIDEO_STUN_URLS = env.list("VIDEO_STUN_URLS", default=["stun:stun.l.google.com:19302"])
VIDEO_TURN_URLS = env.list("VIDEO_TURN_URLS", default=[])  # e.g. turn:turn.example.com:3478
VIDEO_TURN_SECRET = env("VIDEO_TURN_SECRET", default="")  # coturn static-auth-secret
VIDEO_TURN_TTL = env.int("VIDEO_TURN_TTL", default=3600)

CODE_EXECUTOR = env("CODE_EXECUTOR", default="disabled")  # disabled | sandbox | judge0
SANDBOX_URL = env("SANDBOX_URL", default="http://localhost:8081")
SANDBOX_TOKEN = env("SANDBOX_TOKEN", default="")
JUDGE0_URL = env("JUDGE0_URL", default="")
JUDGE0_API_KEY = env("JUDGE0_API_KEY", default="")

PAYMENT_PROVIDER = env("PAYMENT_PROVIDER", default="mock")  # mock | razorpay
RAZORPAY_KEY_ID = env("RAZORPAY_KEY_ID", default="")
RAZORPAY_KEY_SECRET = env("RAZORPAY_KEY_SECRET", default="")
RAZORPAY_WEBHOOK_SECRET = env("RAZORPAY_WEBHOOK_SECRET", default="")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
