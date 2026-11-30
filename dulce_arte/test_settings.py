"""Pruebas rápidas locales. No constituye evidencia de RDS ni de concurrencia."""
import os
os.environ.setdefault('DJANGO_SECRET_KEY', 'test-only-' + 'x' * 60)
os.environ.setdefault('DJANGO_DEBUG', 'true')
from .settings import *
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
GATEWAY_ORIGIN_SECRET = ''
PASSWORD_HASHERS = ['django.contrib.auth.hashers.PBKDF2PasswordHasher']
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'] = {'auth': '10000/hour', 'refresh': '10000/hour', 'tracking': '10000/hour'}
