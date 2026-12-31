"""Django settings for the Exposure Target Atlas.

Configuration comes from the environment so the same image runs in the dev
shell and under docker compose. Defaults point at the local development
Postgres exposed on 127.0.0.1:34182.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'dev-only-insecure-key-not-for-deployment')
DEBUG = os.environ.get('DJANGO_DEBUG', '1') == '1'

ALLOWED_HOSTS = [h.strip() for h in
                 os.environ.get('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in
                        os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'atlas',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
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

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('POSTGRES_DB', 'atlas'),
        'USER': os.environ.get('POSTGRES_USER', 'atlas'),
        'PASSWORD': os.environ.get('POSTGRES_PASSWORD', 'atlas_dev_pw'),
        'HOST': os.environ.get('POSTGRES_HOST', '127.0.0.1'),
        'PORT': os.environ.get('POSTGRES_PORT', '34182'),
        'CONN_MAX_AGE': 60,
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = False
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = Path(os.environ.get('DJANGO_STATIC_ROOT', BASE_DIR / 'staticfiles'))
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
FIGURES_DIR = Path(os.environ.get('ATLAS_FIGURES_DIR', PROJECT_DIR / 'data' / 'figures'))
ATLAS_DATA_OUT = Path(os.environ.get('ATLAS_DATA_OUT', PROJECT_DIR / 'data' / 'out'))

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.AllowAny'],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.ScopedRateThrottle',
    ],
    # A public read-only database still needs a ceiling: anonymous callers get
    # 120 requests/min, heavier export endpoints get their own lower scope.
    'DEFAULT_THROTTLE_RATES': {
        'anon': os.environ.get('ATLAS_THROTTLE_ANON', '120/min'),
        'download': os.environ.get('ATLAS_THROTTLE_DOWNLOAD', '12/min'),
    },
    # DRF's default ident is the whole X-Forwarded-For chain when any header is
    # present, and behind nginx that chain starts at 127.0.0.1 for every
    # visitor -- one shared bucket for the entire internet. Zero makes DRF read
    # REMOTE_ADDR, which RealClientIPMiddleware has already rewritten to the
    # CF-Connecting-IP value (see below).
    'NUM_PROXIES': 0,
    'DEFAULT_PAGINATION_CLASS': 'atlas.pagination.AtlasPagination',
    'PAGE_SIZE': 25,
}

# Behind Cloudflare Tunnel cloudflared talks to the loopback port, so every
# request would otherwise share the 127.0.0.1 throttle bucket. With this flag
# on, CF-Connecting-IP is promoted to REMOTE_ADDR. Only enable it when the
# service really is unreachable except through the tunnel.
if os.environ.get('ATLAS_TRUST_FORWARDED_FOR', '0') == '1':
    MIDDLEWARE.insert(
        MIDDLEWARE.index('django.middleware.common.CommonMiddleware'),
        'atlas.middleware.RealClientIPMiddleware')
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# DRF keeps its throttle counters in the cache. gunicorn runs several worker
# processes, and the default locmem cache is per-process, which would multiply
# every rate limit by the worker count. A file cache on a shared directory
# keeps one bucket per client across workers.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
        'LOCATION': os.environ.get('DJANGO_CACHE_DIR', '/tmp/atlas-django-cache'),
        'TIMEOUT': 3600,
        'OPTIONS': {'MAX_ENTRIES': 50000},
    }
}

CORS_ALLOWED_ORIGINS = [o for o in os.environ.get('ATLAS_CORS_ORIGINS', '').split(',') if o]

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': os.environ.get('DJANGO_LOG_LEVEL', 'INFO')},
}


# ---------------------------------------------------------------------------
# Uploaded-job queue. One worker container consumes jobs in created_at order.
# The container itself is limited to the CPU and memory values below; the
# values are also copied onto each job row so the result page can show them.
# ---------------------------------------------------------------------------
MEDIA_ROOT = Path(os.environ.get('ATLAS_JOB_ROOT', PROJECT_DIR / 'data' / 'jobs'))
JOB_ROOT = MEDIA_ROOT
ATLAS_PIPELINE_CMD = os.environ.get('ATLAS_PIPELINE_CMD', '')
ATLAS_JOB_TIMEOUT = int(os.environ.get('ATLAS_JOB_TIMEOUT', '21600'))
ATLAS_JOB_MAX_UPLOAD_MB = int(os.environ.get('ATLAS_JOB_MAX_UPLOAD_MB', '2048'))
ATLAS_JOB_CPU_LIMIT = int(os.environ.get('ATLAS_JOB_CPU_LIMIT', '4'))
ATLAS_JOB_MEMORY_LIMIT_MB = int(os.environ.get('ATLAS_JOB_MEMORY_LIMIT_MB', '30720'))
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'].update({
    'upload': os.environ.get('ATLAS_THROTTLE_UPLOAD', '3/min'),
    'job_read': os.environ.get('ATLAS_THROTTLE_JOB_READ', '120/min'),
})
