import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("SECRET_KEY", False)

DEBUG = os.getenv("DEBUG", "False").strip().lower() in {"1", "true", "yes", "on"}
PRODUCTION = os.getenv("DJANGO_PRODUCTION", "False").strip().lower() in {"1", "true", "yes", "on"}
if PRODUCTION and (not SECRET_KEY or DEBUG):
    raise RuntimeError("Production requires SECRET_KEY and DEBUG=False")

ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

CSRF_TRUSTED_ORIGINS = [origin.strip() for origin in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if origin.strip()]
if PRODUCTION:
    if not CSRF_TRUSTED_ORIGINS or not os.getenv("ALLOWED_HOSTS"):
        raise RuntimeError("Production requires ALLOWED_HOSTS and CSRF_TRUSTED_ORIGINS")
    if not os.getenv("POSTGRES_PASSWORD_FILE"):
        raise RuntimeError("Production requires POSTGRES_PASSWORD_FILE")
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_CONTENT_TYPE_NOSNIFF = True

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt',
    'django_prometheus',
    'django_filters',
    'accounts',
    'goals',
    'ia',
]

MIDDLEWARE = [
    'django_prometheus.middleware.PrometheusBeforeMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django_prometheus.middleware.PrometheusAfterMiddleware',
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'


DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('POSTGRES_DB', 'metas'),
        'USER': os.getenv('POSTGRES_USER', 'postgres'),
        'PASSWORD': (Path(os.environ['POSTGRES_PASSWORD_FILE']).read_text().strip()
                     if os.getenv('POSTGRES_PASSWORD_FILE') else os.getenv('POSTGRES_PASSWORD', 'postgres')),
        'HOST': os.getenv('POSTGRES_HOST', 'db'),
        'PORT': os.getenv('POSTGRES_PORT', '5432'),
    },
    'def': {
        'ENGINE': 'django_prometheus.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_USER_MODEL = 'accounts.CustomUser'

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend'],
    'PAGE_SIZE': 100, 
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_THROTTLE_RATES': {'ia': '10/min', 'login': '5/min', 'auth_email': '10/min'},
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=59, days=1),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "CHECK_REVOKE_TOKEN": True,
}

PASSWORD_RESET_TIMEOUT = 60 * 60 * 24
FRONTEND_URL = os.getenv('FRONTEND_URL', 'https://metas.raulcamargo.com.br' if PRODUCTION else 'http://localhost:5173').rstrip('/')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'Metas <no-reply@metas.raulcamargo.com.br>')

LANGUAGE_CODE = 'pt-br'

TIME_ZONE = 'America/Sao_Paulo'

USE_I18N = True

USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static'] if (BASE_DIR / 'static').is_dir() else []
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

MAILERS = {
    'default': {
        'BACKEND': ('django.core.mail.backends.smtp.EmailBackend' if PRODUCTION
                    else 'django.core.mail.backends.console.EmailBackend'),
        **({'OPTIONS': {
            'host': os.getenv('EMAIL_HOST', 'localhost'),
            'port': int(os.getenv('EMAIL_PORT', '25')),
            'timeout': int(os.getenv('EMAIL_TIMEOUT', '10')),
            'username': os.getenv('EMAIL_HOST_USER', ''),
            'password': (Path(os.environ['EMAIL_HOST_PASSWORD_FILE']).read_text().strip()
                         if os.getenv('EMAIL_HOST_PASSWORD_FILE') else ''),
            'use_tls': os.getenv('EMAIL_USE_TLS', 'False').lower() == 'true',
        }} if PRODUCTION else {}),
    },
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {

        "console": {
            "class": "logging.StreamHandler",
            "level": os.getenv("LOGGING_LEVEL", "WARNING"),
            "formatter": "simple",
        },

    },
    "loggers": {
        "": {
            "handlers": ["console"],
            "level": os.getenv("LOGGING_LEVEL", "WARNING"),
            "propagate": True,
        },
    },
    "formatters": {
        "simple": {
            "format": "{asctime}:{levelname} {message}",
            "style": "{"
        },
        "verbose": {
            "format": "{asctime}:{levelname} - {name} {module}.py (line {lineno:d}). {message}",
            "style": "{"
        },
    }
}
if os.getenv('LOGGING_FILE'):
    LOGGING['handlers']['file'] = {
        'class': 'logging.FileHandler', 'level': os.getenv('LOGGING_LEVEL', 'WARNING'),
        'filename': os.path.join(BASE_DIR, os.environ['LOGGING_FILE']), 'formatter': 'verbose',
    }
    LOGGING['loggers']['']['handlers'].append('file')
if os.getenv('TOKEN_BETTER_STACK') and os.getenv('INGESTING_HOST'):
    LOGGING['handlers']['logtail'] = {
        'class': 'logtail.LogtailHandler', 'source_token': os.environ['TOKEN_BETTER_STACK'],
        'host': os.environ['INGESTING_HOST'],
    }
    LOGGING['loggers']['']['handlers'].append('logtail')

CACHES = {
    "default": {
        "BACKEND": "django_prometheus.cache.backends.redis.NativeRedisCache",
        "LOCATION": "redis://redis:6379",
        "OPTIONS": {
            "db": '0',
            "pool_class": "redis.BlockingConnectionPool",
            "protocol": 2 # Set 2 because redis instance in my computer uses RESP2 and does not support RESP3
        }
    }
}
