import hashlib
import secrets
import json
import struct
import tempfile
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from . import backups
from .models import Insumo, Movimiento


class BackupCryptoTests(SimpleTestCase):
    def test_archive_is_authenticated_and_bound_to_installation(self):
        dump = b'PGDMP-data-de-prueba'
        manifest = {'version': 1, 'alcance': backups.SCOPE, 'sha256': hashlib.sha256(dump).hexdigest()}
        header = json.dumps(manifest).encode()
        content = backups.MAGIC + backups._cipher().encrypt(struct.pack('>I', len(header)) + header + dump)
        self.assertNotIn(dump, content)
        self.assertEqual(backups._decode(content, validate_environment=False)[1], dump)
        with self.assertRaises(backups.BackupError):
            backups._decode(content[:-8] + b'tampered', validate_environment=False)
        with override_settings(SECRET_KEY='another-isolated-test-key', SECRET_KEY_FALLBACKS=[]):
            with self.assertRaises(backups.BackupError):
                backups._decode(content, validate_environment=False)

    def test_paths_cannot_escape_backup_directory(self):
        with tempfile.TemporaryDirectory() as directory, override_settings(BACKUP_DIRECTORY=directory):
            with self.assertRaises(backups.BackupError) as result:
                backups.stored('../../runtime.env')
            self.assertEqual(result.exception.status, 404)

    def test_operations_are_serialized_across_file_handles(self):
        with tempfile.TemporaryDirectory() as directory, override_settings(BACKUP_DIRECTORY=directory):
            with backups.operation_lock():
                with self.assertRaises(backups.BackupError) as result:
                    with backups.operation_lock():
                        self.fail('The second operation must be rejected')
                self.assertEqual(result.exception.status, 409)


class BackupAuthorizationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.settings_override = override_settings(BACKUP_DIRECTORY=self.directory.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.password = secrets.token_urlsafe(24)
        User = get_user_model()
        self.staff = User.objects.create_user('backup-staff@example.invalid', password=self.password, is_staff=True)
        self.customer = User.objects.create_user('backup-client@example.invalid', password=self.password)
        self.client = APIClient(enforce_csrf_checks=True)

    def test_only_staff_can_read_or_create_backups(self):
        self.assertEqual(self.client.get('/api/respaldos/').status_code, 401)
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get('/api/respaldos/', HTTP_X_DULCE_ROL='equipo').status_code, 403)
        self.assertEqual(self.client.post('/api/respaldos/', {'password': self.password}).status_code, 403)

    @patch('api.backups.create_backup')
    def test_password_is_checked_again(self, create):
        self.client.force_authenticate(self.staff)
        response = self.client.post('/api/respaldos/', {'password': 'wrong'}, format='json')
        self.assertEqual(response.status_code, 403)
        create.assert_not_called()
        create.return_value = {'id': 'test', 'tipo': 'manual'}
        self.assertEqual(self.client.post('/api/respaldos/', {'password': self.password}, format='json').status_code, 201)

    @patch('api.backups.restore_backup')
    def test_restore_requires_explicit_confirmation_and_current_password(self, restore):
        self.client.force_authenticate(self.staff)
        identifier = '22222222-2222-4222-8222-222222222222'
        self.assertEqual(self.client.post('/api/respaldos/restaurar/', {
            'password': self.password, 'respaldo_id': identifier}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/respaldos/restaurar/', {
            'password': 'wrong', 'respaldo_id': identifier, 'confirmacion': 'RESTAURAR'}, format='json').status_code, 403)
        restore.assert_not_called()
        restore.return_value = {'detail': 'ok'}
        self.assertEqual(self.client.post('/api/respaldos/restaurar/', {
            'password': self.password, 'respaldo_id': identifier, 'confirmacion': 'RESTAURAR'}, format='json').status_code, 200)

    def test_invalid_import_is_rejected_without_storing_data(self):
        self.client.force_authenticate(self.staff)
        response = self.client.post('/api/respaldos/importar/', {
            'password': self.password, 'archivo': SimpleUploadedFile('fake.dar', b'not-a-backup')}, format='multipart')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(backups.list_backups(), [])

    @patch('api.backups.create_backup')
    def test_cookie_backup_operation_requires_csrf(self, create):
        csrf = self.client.get('/api/cuenta/?equipo=1').json()['csrfToken']
        result = self.client.post('/api/cuenta/', {
            'email': self.staff.username, 'password': self.password}, format='json',
            HTTP_X_CSRFTOKEN=csrf, HTTP_X_DULCE_ROL='equipo')
        self.assertEqual(result.status_code, 200)
        result = self.client.post('/api/respaldos/', {'password': self.password},
                                  format='json', HTTP_X_DULCE_ROL='equipo')
        self.assertEqual(result.status_code, 403)
        create.assert_not_called()

    def test_customer_cannot_download_an_archive(self):
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get('/api/respaldos/22222222222242228222222222222222/descargar/').status_code, 403)


@skipUnless(connection.vendor == 'postgresql', 'Round trip requires the isolated PostgreSQL test database')
class BackupPostgresRoundTripTests(TransactionTestCase):
    def test_real_dump_and_restore_keep_credentials_and_allow_undo(self):
        User = get_user_model()
        password = secrets.token_urlsafe(24)
        staff = User.objects.create_user('roundtrip@example.invalid', password=password, is_staff=True)
        item = Insumo.objects.create(nombre='Ingrediente roundtrip', unidad='g', stock=100)
        Movimiento.objects.create(insumo=item, cantidad=100, motivo='Prueba aislada', usuario=staff)
        with tempfile.TemporaryDirectory() as directory, override_settings(BACKUP_DIRECTORY=directory):
            initial = backups.create_backup(staff.pk)
            archive = backups.stored(initial['id'])
            self.assertNotIn(b'Ingrediente roundtrip', archive)
            Insumo.objects.filter(pk=item.pk).update(stock=7)
            after = Insumo.objects.create(nombre='Posterior a la copia', unidad='u')
            retained = User.objects.create_user('retained@example.invalid', password=password)
            result = backups.restore_backup(initial['id'], staff.pk)
            item.refresh_from_db()
            staff.refresh_from_db()
            self.assertEqual(item.stock, 100)
            self.assertFalse(Insumo.objects.filter(pk=after.pk).exists())
            self.assertTrue(User.objects.filter(pk=retained.pk).exists())
            self.assertTrue(staff.check_password(password))
            self.assertFalse(backups.maintenance_active())
            backups.restore_backup(result['respaldo_previo']['id'], staff.pk)
            item.refresh_from_db()
            self.assertEqual(item.stock, 7)
            self.assertTrue(Insumo.objects.filter(pk=after.pk).exists())
            imported = backups.import_backup(archive, staff.pk)
            self.assertEqual(imported['tipo'], 'importado')
            self.assertEqual(imported['conteos']['insumo'], 1)
