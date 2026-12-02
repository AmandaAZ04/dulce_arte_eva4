"""Copias completas de datos del negocio; las cuentas y claves se conservan."""
import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time
import uuid

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.db.migrations.recorder import MigrationRecorder

MAGIC = b'DULCEARTE-BACKUP-V1\n'
MAX_FILE = 6 * 1024 * 1024
MAX_DUMP = 4 * 1024 * 1024
MAX_COPIES = 30
SCOPE = 'datos_del_negocio'


class BackupError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def directory():
    path = Path(settings.BACKUP_DIRECTORY)
    path.mkdir(parents=True, exist_ok=True, mode=0o750)
    return path


def maintenance_active():
    flag = Path(settings.BACKUP_DIRECTORY) / '.restaurando'
    try:
        return time.time() - flag.stat().st_mtime < 90
    except FileNotFoundError:
        return False


@contextmanager
def operation_lock():
    # Bloqueo compartido por los workers y compatible con desarrollo en Windows.
    with (directory() / '.operacion.lock').open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            lock.write(b'\0')
            lock.flush()
            lock.seek(0)
            acquire = lambda: msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            release = lambda: (lock.seek(0), msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1))
        else:
            import fcntl
            acquire = lambda: fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            release = lambda: fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        try:
            acquire()
        except OSError as exc:
            raise BackupError('Ya hay una operación de respaldo en curso.', 409) from exc
        try:
            if maintenance_active():
                raise BackupError('La recuperación anterior todavía está finalizando.', 409)
            yield
        finally:
            release()


def _cipher():
    keys = [settings.SECRET_KEY, *settings.SECRET_KEY_FALLBACKS]
    return MultiFernet([
        Fernet(base64.urlsafe_b64encode(hmac.new(
            key.encode(), b'dulce-business-backup-v1', hashlib.sha256).digest()))
        for key in keys
    ])


def _tool(name):
    configured = settings.BACKUP_PG_BIN
    executable = str(Path(configured) / name) if configured else shutil.which(name)
    if not executable or not os.path.isfile(executable) or not os.access(executable, os.X_OK):
        raise BackupError('El servicio de respaldos necesita los clientes PostgreSQL configurados.', 503)
    return executable


def _require_postgres():
    if connection.vendor != 'postgresql':
        raise BackupError('Los respaldos del panel requieren PostgreSQL.', 503)


def _run(name, arguments, *, data=None):
    _require_postgres()
    config = connection.settings_dict
    env = os.environ.copy()
    env.update(PGHOST=str(config.get('HOST') or 'localhost'),
               PGPORT=str(config.get('PORT') or '5432'), PGDATABASE=config['NAME'],
               PGUSER=config['USER'], PGPASSWORD=config['PASSWORD'],
               PGCONNECT_TIMEOUT='3', PGOPTIONS='-c lock_timeout=3000 -c statement_timeout=8000')
    for key, value in config.get('OPTIONS', {}).items():
        if key in ('sslmode', 'sslrootcert'):
            env['PG' + key.upper()] = str(value)
    try:
        result = subprocess.run([_tool(name), *arguments], input=data, capture_output=True,
                                env=env, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BackupError('La operación no terminó a tiempo; la recuperación es transaccional.', 503) from exc
    if result.returncode:
        # No registrar stderr: PostgreSQL puede incluir valores de registros.
        raise BackupError('PostgreSQL no pudo completar la operación. No se aplicó una recuperación parcial.', 503)
    return result.stdout


def _schema():
    return sorted(app + ':' + name for app, name in MigrationRecorder(connection).applied_migrations()
                  if app in ('api', 'auth', 'contenttypes'))


def _major():
    with connection.cursor() as cursor:
        cursor.execute('SHOW server_version_num')
        return int(cursor.fetchone()[0]) // 10000


def _users():
    User = get_user_model()
    ids = set()
    for model in apps.get_app_config('api').get_models():
        for field in model._meta.fields:
            if field.is_relation and field.related_model == User:
                ids.update(model.objects.exclude(**{field.name: None})
                           .values_list(field.attname, flat=True).distinct())
    return list(User.objects.filter(pk__in=ids).order_by('pk').values_list('pk', 'username'))


def _audit(action, user_id, backup_id, success=True):
    event = {'fecha': datetime.now(timezone.utc).isoformat(), 'accion': action,
             'usuario_id': user_id, 'respaldo_id': backup_id, 'correcto': success}
    with (directory() / 'auditoria.jsonl').open('a', encoding='utf-8') as output:
        output.write(json.dumps(event) + '\n')


def _decode(content, *, validate_environment=True):
    if not isinstance(content, bytes) or len(content) > MAX_FILE or not content.startswith(MAGIC):
        raise BackupError('Selecciona una copia .dar válida de Dulce Arte (máximo 6 MB).')
    try:
        payload = _cipher().decrypt(content[len(MAGIC):])
        length = struct.unpack('>I', payload[:4])[0]
        if not 1 <= length <= 131072:
            raise ValueError('manifest length')
        manifest = json.loads(payload[4:4 + length])
        dump = payload[4 + length:]
        if (manifest['version'] != 1 or manifest['alcance'] != SCOPE
                or not dump.startswith(b'PGDMP') or len(dump) > MAX_DUMP
                or not hmac.compare_digest(manifest['sha256'], hashlib.sha256(dump).hexdigest())):
            raise ValueError('manifest')
    except (InvalidToken, ValueError, KeyError, TypeError, struct.error) as exc:
        raise BackupError('La copia está dañada o pertenece a otra instalación. No se cambiaron datos.') from exc
    if validate_environment:
        _require_postgres()
        if manifest['schema'] != _schema() or manifest['postgres_major'] != _major():
            raise BackupError('La copia requiere la misma versión de datos y PostgreSQL de esta instalación.')
        expected = {int(pk): username for pk, username in manifest['usuarios_referenciados']}
        actual = dict(get_user_model().objects.filter(pk__in=expected).values_list('pk', 'username'))
        if actual != expected:
            raise BackupError('Faltan cuentas asociadas a esta copia. Se requiere una recuperación completa de RDS.')
    return manifest, dump


def _store(content, manifest, mode):
    if len(list(directory().glob('*.json'))) >= MAX_COPIES:
        raise BackupError('Se alcanzó el límite de 30 copias. Conserva tus descargas y solicita mantenimiento.', 409)
    identifier = uuid.uuid4().hex
    created = manifest['creado']
    meta = {'id': identifier, 'creado': created, 'guardado': datetime.now(timezone.utc).isoformat(),
            'tipo': mode, 'alcance': SCOPE, 'bytes': len(content), 'conteos': manifest['conteos'],
            'archivo': 'dulce-arte-' + created[:19].replace(':', '').replace('-', '') + '-' + identifier[:8] + '.dar'}
    archive = directory() / (identifier + '.dar')
    index = directory() / (identifier + '.json')
    with archive.open('xb') as output:
        os.chmod(archive, 0o600)
        output.write(content)
    with index.open('x', encoding='utf-8') as output:
        os.chmod(index, 0o600)
        json.dump(meta, output)
    return meta


def stored(identifier):
    try:
        identifier = uuid.UUID(str(identifier)).hex
    except (ValueError, AttributeError) as exc:
        raise BackupError('No se encontró ese respaldo.', 404) from exc
    path = directory() / (identifier + '.dar')
    if not path.is_file():
        raise BackupError('No se encontró ese respaldo.', 404)
    if path.stat().st_size > MAX_FILE:
        raise BackupError('La copia supera el límite permitido.')
    return path.read_bytes()


def list_backups():
    result = []
    for path in directory().glob('*.json'):
        try:
            meta = json.loads(path.read_text(encoding='utf-8'))
            if (directory() / (meta['id'] + '.dar')).is_file():
                result.append(meta)
        except (ValueError, KeyError):
            continue
    return sorted(result, key=lambda item: item['guardado'], reverse=True)


def _create(user_id, mode):
    _require_postgres()
    _tool('pg_dump')
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            cursor.execute("SELECT COALESCE(SUM(pg_total_relation_size(oid)),0) FROM pg_class "
                           "WHERE relnamespace='public'::regnamespace AND relname LIKE 'api_%' AND relkind='r'")
            if cursor.fetchone()[0] > 16 * 1024 * 1024:
                raise BackupError('El volumen de datos supera el respaldo portátil. Utiliza la recuperación completa de RDS.')
            cursor.execute('SELECT pg_export_snapshot()')
            snapshot = cursor.fetchone()[0]
        manifest = {'version': 1, 'alcance': SCOPE, 'creado': datetime.now(timezone.utc).isoformat(),
                    'schema': _schema(), 'postgres_major': _major(), 'usuarios_referenciados': _users(),
                    'conteos': {model._meta.model_name: model.objects.count()
                                for model in apps.get_app_config('api').get_models()}}
        dump = _run('pg_dump', ['--format=custom', '--no-owner', '--no-privileges',
                               '--strict-names', '--table=public.api_*', '--snapshot=' + snapshot])
    if len(dump) > MAX_DUMP:
        raise BackupError('La copia supera los 4 MB comprimidos del formato portátil. Utiliza los respaldos de RDS.')
    manifest['sha256'] = hashlib.sha256(dump).hexdigest()
    header = json.dumps(manifest, separators=(',', ':')).encode()
    content = MAGIC + _cipher().encrypt(struct.pack('>I', len(header)) + header + dump)
    meta = _store(content, manifest, mode)
    _audit('crear', user_id, meta['id'])
    return meta


def create_backup(user_id):
    with operation_lock():
        return _create(user_id, 'manual')


def import_backup(content, user_id):
    with operation_lock():
        manifest, _ = _decode(content)
        meta = _store(content, manifest, 'importado')
        _audit('importar', user_id, meta['id'])
        return meta


def restore_backup(identifier, user_id):
    with operation_lock():
        manifest, dump = _decode(stored(identifier))
        _tool('pg_restore')
        # La copia previa permanece disponible para deshacer la recuperación.
        safety = _create(user_id, 'antes_de_restaurar')
        flag = directory() / '.restaurando'
        flag.touch(mode=0o600)
        try:
            _run('pg_restore', ['--single-transaction', '--exit-on-error', '--clean', '--if-exists',
                                '--no-owner', '--no-privileges', '--dbname=' + connection.settings_dict['NAME']], data=dump)
        except BackupError:
            _audit('restaurar', user_id, str(identifier), False)
            raise
        finally:
            flag.unlink(missing_ok=True)
        _audit('restaurar', user_id, str(identifier))
        return {'detail': 'Datos del negocio restaurados. Las cuentas y contraseñas se conservaron.',
                'respaldo_previo': safety, 'fecha_recuperada': manifest['creado']}


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (request.path.startswith('/api/') and not request.path.startswith('/api/respaldos/')
                and request.path not in ('/api/health', '/api/health/') and maintenance_active()):
            from django.http import JsonResponse
            response = JsonResponse({'detail': 'Estamos recuperando los datos. Espera un momento y vuelve a intentar.'}, status=503)
            response['Retry-After'] = '10'
            response['Cache-Control'] = 'no-store'
            return response
        return self.get_response(request)
