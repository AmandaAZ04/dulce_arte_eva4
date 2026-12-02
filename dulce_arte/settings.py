from pathlib import Path
import os
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')
SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
DEBUG = os.getenv('DJANGO_DEBUG', 'False').lower() == 'true'
ALLOWED_HOSTS = os.getenv('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
INSTALLED_APPS = ['django.contrib.admin','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles','rest_framework','api']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware','dulce_arte.sessions.SesionesPorRol','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'dulce_arte.urls'
TEMPLATES = [{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[BASE_DIR/'templates'],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION = 'dulce_arte.wsgi.application'
DATABASES = {'default': {'ENGINE':'django.db.backends.postgresql','NAME':os.getenv('DB_NAME','dulce_arte'),'USER':os.getenv('DB_USER','postgres'),'PASSWORD':os.getenv('DB_PASSWORD',''),'HOST':os.getenv('DB_HOST','127.0.0.1'),'PORT':os.getenv('DB_PORT','5432')}}
AUTH_PASSWORD_VALIDATORS = [{'NAME':'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'},{'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},{'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'}]
LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR/'static']
STATIC_ROOT = BASE_DIR/'staticfiles'
LOGIN_URL = '/cuenta/'
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES':['rest_framework.authentication.SessionAuthentication'],'DEFAULT_PERMISSION_CLASSES':['rest_framework.permissions.IsAuthenticated'],'DEFAULT_THROTTLE_CLASSES':['rest_framework.throttling.ScopedRateThrottle'],'DEFAULT_THROTTLE_RATES':{'auth':'20/hour','tracking':'120/hour'}}
PUBLIC_BASE_URL = os.getenv('PUBLIC_BASE_URL','http://127.0.0.1:8000').rstrip('/')
LOCAL_ADDRESS = os.getenv('LOCAL_ADDRESS','Retiro en el mesón de Dulce Arte')
CSRF_TRUSTED_ORIGINS = [v for v in os.getenv('CSRF_TRUSTED_ORIGINS','').split(',') if v]
SESSION_COOKIE_NAME = 'dulce_sesion'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = os.getenv('HTTPS','False').lower() == 'true'
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_SSL_REDIRECT = SESSION_COOKIE_SECURE
if SESSION_COOKIE_SECURE:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO','https')

# EVA 4: secretos fuera del repositorio, JWT, RDS TLS y almacenamiento S3 privado.
from datetime import timedelta
from django.core.exceptions import ImproperlyConfigured

INSTALLED_APPS += ['rest_framework_simplejwt.token_blacklist', 'drf_spectacular']
MIDDLEWARE.insert(1, 'api.operations.GatewayOriginMiddleware')
GATEWAY_ORIGIN_SECRET = os.getenv('GATEWAY_ORIGIN_SECRET', '')
if not DEBUG and len(SECRET_KEY) < 50:
    raise ImproperlyConfigured('DJANGO_SECRET_KEY debe tener al menos 50 caracteres en producción.')
if os.getenv('AWS_DEPLOYMENT', 'false').lower() == 'true' and len(GATEWAY_ORIGIN_SECRET) < 32:
    raise ImproperlyConfigured('AWS requiere GATEWAY_ORIGIN_SECRET aleatorio de al menos 32 caracteres.')

DATABASES['default']['CONN_MAX_AGE'] = 60
DATABASES['default']['CONN_HEALTH_CHECKS'] = True
DATABASES['default']['OPTIONS'] = {'connect_timeout': 10}
if os.getenv('DB_SSLMODE'):
    DATABASES['default']['OPTIONS']['sslmode'] = os.environ['DB_SSLMODE']
if os.getenv('DB_SSLROOTCERT'):
    DATABASES['default']['OPTIONS']['sslrootcert'] = os.environ['DB_SSLROOTCERT']
if os.getenv('AWS_DEPLOYMENT', 'false').lower() == 'true':
    if os.getenv('DB_SSLMODE') != 'verify-full' or not os.getenv('DB_SSLROOTCERT'):
        raise ImproperlyConfigured('RDS requiere DB_SSLMODE=verify-full y su certificado CA.')
    if not SESSION_COOKIE_SECURE:
        raise ImproperlyConfigured('El despliegue AWS requiere HTTPS=true.')

PASSWORD_HASHERS = ['django.contrib.auth.hashers.PBKDF2PasswordHasher']
REST_FRAMEWORK.update({
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'api.authentication.CookieJWTAuthentication',
    ],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
})
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'].update({'refresh': '120/hour'})
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=5),
    'REFRESH_TOKEN_LIFETIME': timedelta(hours=8),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': False,
    'CHECK_REVOKE_TOKEN': True,
}
SPECTACULAR_SETTINGS = {
    'TITLE': 'Dulce Arte - EVA 4', 'VERSION': '4.0.0',
    'DESCRIPTION': 'Pedidos, recetas, inventario y retiros. JWT con permisos por usuario.',
    'SERVE_PERMISSIONS': ['rest_framework.permissions.IsAdminUser'],
}
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_AGE = 8 * 3600
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
if SESSION_COOKIE_SECURE:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

AWS_STORAGE_BUCKET_NAME = os.getenv('AWS_STORAGE_BUCKET_NAME', '')
if AWS_STORAGE_BUCKET_NAME:
    INSTALLED_APPS += ['storages']
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'storages.backends.s3.S3Storage', 'OPTIONS': {
            'bucket_name': AWS_STORAGE_BUCKET_NAME,
            'region_name': os.getenv('AWS_DEFAULT_REGION', 'us-east-2'),
            'location': 'static', 'default_acl': None,
            'querystring_auth': True, 'querystring_expire': 900,
            'object_parameters': {'ServerSideEncryption': 'AES256'},
            'file_overwrite': True,
        }},
    }
LOGGING = {
    'version': 1, 'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'INFO'},
    'loggers': {'django.security': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False}},
}


# Respaldos portátiles del negocio. La clave de cifrado se deriva en el servidor.
BACKUP_DIRECTORY = Path(os.getenv('BACKUP_DIRECTORY', str(BASE_DIR / 'var' / 'backups')))
BACKUP_PG_BIN = os.getenv('BACKUP_PG_BIN', '')
BACKUP_RDS_RETENTION_DAYS = int(os.getenv('BACKUP_RDS_RETENTION_DAYS', '7' if os.getenv('AWS_DEPLOYMENT', 'false').lower() == 'true' else '0'))
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']['backups'] = '30/hour'
FILE_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024
MIDDLEWARE.insert(2, 'api.backups.MaintenanceMiddleware')
