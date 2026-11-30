from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, identify_hasher
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from .models import Insumo
from unittest.mock import patch


class SeguridadEVA4Tests(TestCase):
    def setUp(self):
        self.secret = 'UnaClaveDePruebaSegura!2026'
        self.user = get_user_model().objects.create_user('cliente@example.com', 'cliente@example.com', self.secret)
        self.staff = get_user_model().objects.create_user('staff@example.com', 'staff@example.com', self.secret, is_staff=True)
        self.client = APIClient(enforce_csrf_checks=True)

    def csrf(self):
        result = self.client.get('/api/cuenta/')
        self.assertEqual(result.status_code, 200)
        return {'HTTP_X_CSRFTOKEN': result.json()['csrfToken']}

    def login(self, team=False):
        headers = self.csrf()
        if team:
            headers['HTTP_X_DULCE_ROL'] = 'equipo'
        result = self.client.post('/api/cuenta/', {'email': 'staff@example.com' if team else 'cliente@example.com',
                                  'password': self.secret}, format='json', **headers)
        self.assertEqual(result.status_code, 200, result.content)
        headers['HTTP_X_CSRFTOKEN'] = self.client.get('/api/cuenta/', **({'HTTP_X_DULCE_ROL': 'equipo'} if team else {})).json()['csrfToken']
        return headers

    def test_password_hash_and_unique_salt(self):
        self.assertNotEqual(self.user.password, self.secret)
        self.assertNotEqual(self.user.password, self.staff.password)
        self.assertTrue(check_password(self.secret, self.user.password))
        self.assertEqual(identify_hasher(self.user.password).algorithm, 'pbkdf2_sha256')

    def test_html_routes_reject_unsafe_methods(self):
        # Las páginas no son endpoints de escritura, incluso con CSRF válido.
        from django.test import Client
        browser = Client()
        for path in ['/', '/cuenta/', '/equipo/', '/mis-pedidos/', '/producto/1/']:
            self.assertEqual(browser.post(path).status_code, 405)

    @patch('api.payments.webpay_transaction')
    def test_payment_return_rejects_unknown_token_without_using_session(self, gateway):
        from .models import PagoWebpay, Pedido
        before = (PagoWebpay.objects.count(), Pedido.objects.count())
        response = self.client.post('/api/pagos/retorno/', {'token_ws': 'forged-unknown-token'})
        self.assertEqual(response.status_code, 302)
        self.assertIn('pago=rechazado', response['Location'])
        self.assertEqual((PagoWebpay.objects.count(), Pedido.objects.count()), before)
        gateway.assert_not_called()

    def test_login_requires_csrf(self):
        result = self.client.post('/api/cuenta/', {'email': self.user.email, 'password': self.secret}, format='json')
        self.assertEqual(result.status_code, 403)

    def test_cookie_jwt_and_server_authorization(self):
        self.login()
        self.assertTrue(self.client.cookies['dulce_access']['httponly'])
        self.assertEqual(self.client.get('/api/insumos/').status_code, 403)
        # Una cabecera elegida por el navegador no concede el rol de equipo.
        self.assertIn(self.client.get('/api/insumos/', HTTP_X_DULCE_ROL='equipo').status_code, [401, 403])

    def test_cookie_writes_require_csrf(self):
        self.login(team=True)
        result = self.client.post('/api/insumos/', {'nombre': 'Azúcar', 'unidad': 'g'},
                                  format='json', HTTP_X_DULCE_ROL='equipo')
        self.assertEqual(result.status_code, 403)

    def test_refresh_rotation_and_logout(self):
        headers = self.login()
        previous = self.client.cookies['dulce_refresh'].value
        result = self.client.post('/api/auth/refresh/', {}, format='json', **headers)
        self.assertEqual(result.status_code, 200)
        current = self.client.cookies['dulce_refresh'].value
        self.assertNotEqual(previous, current)
        self.client.cookies['dulce_refresh'] = previous
        self.assertEqual(self.client.post('/api/auth/refresh/', {}, format='json', **headers).status_code, 401)
        self.client.cookies['dulce_refresh'] = current
        self.assertEqual(self.client.post('/api/cuenta/', {'modo': 'logout'}, format='json', **headers).status_code, 200)
        self.assertFalse(self.client.cookies['dulce_access'].value)

    def test_staff_crud_persistence(self):
        headers = self.login(team=True)
        data = {'nombre': 'Insumo temporal', 'unidad': 'g', 'minimo': '10.00'}
        created = self.client.post('/api/insumos/', data, format='json', **headers)
        self.assertEqual(created.status_code, 201, created.content)
        pk = created.json()['id']
        self.assertTrue(Insumo.objects.filter(pk=pk).exists())
        url = f'/api/insumos/{pk}/'
        self.assertEqual(self.client.patch(url, {'minimo': '25.00'}, format='json', **headers).status_code, 200)
        self.assertEqual(self.client.put(url, {**data, 'minimo': '30.00'}, format='json', **headers).status_code, 200)
        self.assertEqual(self.client.get(url, **headers).json()['minimo'], '30.00')
        self.assertEqual(self.client.delete(url, **headers).status_code, 204)

    def test_bearer_token_protects_resources(self):
        result = self.client.post('/api/token/', {'username': self.user.username, 'password': self.secret}, format='json')
        self.assertEqual(result.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + result.json()['access'])
        self.assertEqual(self.client.get('/api/pedidos/').status_code, 200)
        self.assertEqual(self.client.get('/api/insumos/').status_code, 403)

    def test_csrf_get_does_not_log_out_and_stale_access_does_not_block_login(self):
        self.login()
        self.assertEqual(self.client.get('/api/auth/csrf/').status_code, 200)
        self.assertTrue(self.client.get('/api/cuenta/').json()['usuario'])
        self.client.cookies['dulce_access'] = 'invalid-old-access'
        self.assertEqual(self.client.get('/api/cuenta/').status_code, 401)
        csrf = self.client.get('/api/auth/csrf/').json()['csrfToken']
        result = self.client.post('/api/cuenta/', {'email': self.user.email, 'password': self.secret},
                                  format='json', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(result.status_code, 200)

    @override_settings(GATEWAY_ORIGIN_SECRET='a' * 48)
    def test_gateway_origin_cannot_be_bypassed(self):
        self.assertEqual(self.client.get('/api/health/').status_code, 403)
        self.assertEqual(self.client.get('/api/health/', HTTP_X_DULCE_ORIGIN='origen-no-válido').status_code, 403)
        self.assertEqual(self.client.get('/api/health/', HTTP_X_DULCE_ORIGIN='a' * 48).status_code, 200)
