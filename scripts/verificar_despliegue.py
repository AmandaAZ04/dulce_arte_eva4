"""Verifica la API propia desplegada desde la EC2 backend, sin exportar tokens.

Crea dos usuarios de verificacion y datos identificables de inventario; desactiva
ambos usuarios al terminar. La receta creada se retira mediante borrado logico.
Ejecutar como administrador del host con la URL CloudFront de la misma pila.
"""
import argparse
from datetime import datetime, timezone
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('url')
    parser.add_argument('--output', default='evidencias/raw/aws/funcional.json')
    args = parser.parse_args()
    target = urllib.parse.urlparse(args.url)
    if target.scheme != 'https' or not (target.hostname or '').endswith('.cloudfront.net') or target.path not in ('', '/'):
        parser.error('Usa exclusivamente FrontendUrl de la pila propia.')
    base = args.url.rstrip('/')
    from dotenv import load_dotenv
    load_dotenv('/etc/dulce_arte/runtime.env', override=True)
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'dulce_arte.settings')
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    User = get_user_model()
    created = []
    checks = []
    tag = uuid.uuid4().hex[:10]

    def record(name, passed, **details):
        checks.append(dict(name=name, passed=bool(passed), **details))

    def request(method, path, data=None, token=None, opener=None, headers=None):
        time.sleep(0.15)
        h = {'Accept': 'application/json', 'Origin': base}
        if data is not None:
            h['Content-Type'] = 'application/json'
        if token:
            h['Authorization'] = 'Bearer ' + token
        h.update(headers or {})
        req = urllib.request.Request(base + path, method=method, headers=h,
                data=None if data is None else json.dumps(data).encode())
        try:
            response = (opener.open if opener else urllib.request.urlopen)(req, timeout=30)
        except urllib.error.HTTPError as exc:
            response = exc
        raw = response.read()
        try:
            body = json.loads(raw) if raw else None
        except ValueError:
            body = None
        return response.status, body, response.headers

    def account(staff):
        username = 'eva4-' + ('equipo-' if staff else 'cliente-') + tag + '@example.invalid'
        password = secrets.token_urlsafe(30)
        user = User.objects.create_user(username=username, email=username,
                password=password, first_name='Verificacion EVA4', is_staff=staff)
        created.append(user.pk)
        code, body, _ = request('POST', '/api/token/', {'username': username, 'password': password})
        record('JWT equipo' if staff else 'JWT cliente', code == 200 and bool(body.get('access')), status=code)
        return username, password, body

    try:
        code, _, _ = request('GET', '/api/recetas/')
        record('Catalogo publico', code == 200, status=code)
        code, _, _ = request('GET', '/api/insumos/')
        record('Inventario requiere autenticacion', code in (401, 403), status=code)
        _, _, staff = account(True)
        customer_name, customer_password, customer = account(False)
        token = staff['access']
        code, body, _ = request('GET', '/api/evidencia/persistencia/', token=token)
        record('PostgreSQL y TLS reales', code == 200 and body['engine'] == 'postgresql'
               and body['database_tls']['enabled'], status=code, persistence=body)
        code, _, _ = request('GET', '/api/insumos/', token=customer['access'])
        record('Cliente no accede a inventario', code == 403, status=code)
        code, _, _ = request('GET', '/api/insumos/', token='invalid-token')
        record('JWT invalido rechazado', code == 401, status=code)
        code, renewed, _ = request('POST', '/api/token/refresh/', {'refresh': staff['refresh']})
        record('Renovacion JWT', code == 200 and bool(renewed.get('access')), status=code)
        code, _, _ = request('POST', '/api/token/refresh/', {'refresh': staff['refresh']})
        record('Refresh anterior revocado', code == 401, status=code)
        code, item, _ = request('POST', '/api/insumos/',
            {'nombre': 'Verificacion EVA4 ' + tag, 'unidad': 'g', 'minimo': '1.00'}, token=token)
        record('Crear insumo', code == 201, status=code, id=(item or {}).get('id'))
        item_path = '/api/insumos/' + str(item['id']) + '/'
        code, _, _ = request('PATCH', item_path, {'minimo': '2.00'}, token=token)
        record('Actualizar insumo', code == 200, status=code)
        code, saved, _ = request('GET', item_path, token=token)
        record('Consultar cambio persistido', code == 200 and saved['minimo'] == '2.00', status=code)
        for amount in ('10.00', '-10.00'):
            code, _, _ = request('POST', item_path + 'ajustar/',
                {'cantidad': amount, 'motivo': 'Verificacion EVA4 ' + tag}, token=token)
            record('Movimiento inventario ' + amount, code == 200, status=code)
        code, recipe, _ = request('POST', '/api/recetas/', {
            'nombre': 'Verificacion EVA4 ' + tag, 'descripcion': 'Registro de comprobacion del despliegue.',
            'categoria': 'Galletas', 'precio': '1500', 'pasos': 'Comprobacion administrativa.',
            'imagen': 'cookies.svg', 'bom': [{'insumo': item['id'], 'cantidad': '1.00'}]}, token=token)
        record('Crear receta e ingrediente relacionado', code == 201, status=code)
        recipe_path = '/api/recetas/' + str(recipe['id']) + '/'
        code, _, _ = request('PATCH', recipe_path, {'precio': '1600'}, token=token)
        record('Actualizar receta', code == 200, status=code)
        code, _, _ = request('DELETE', recipe_path, token=token)
        record('Retirar receta con borrado logico recuperable', code == 204, status=code)
        code, _, _ = request('GET', recipe_path)
        record('Receta retirada oculta al publico', code == 404, status=code)
        code, body, _ = request('GET', recipe_path, token=token)
        record('Registro conservado para el equipo', code == 200 and body['activa'] is False, status=code)
        code, movements, _ = request('GET', '/api/movimientos/', token=token)
        rows = movements if isinstance(movements, list) else movements.get('results', [])
        record('Movimientos auditables', code == 200 and sum(tag in x['motivo'] for x in rows) == 2, status=code)
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        code, body, _ = request('GET', '/api/cuenta/', opener=opener)
        csrf = body['csrfToken']
        login = {'modo': 'login', 'email': customer_name, 'password': customer_password}
        code, _, _ = request('POST', '/api/cuenta/', login, opener=opener)
        record('Login exige CSRF', code == 403, status=code)
        code, _, headers = request('POST', '/api/cuenta/', login, opener=opener,
                headers={'X-CSRFToken': csrf})
        cookies = headers.get_all('Set-Cookie') or []
        auth_cookies = [x for x in cookies if x.startswith(('dulce_access=', 'dulce_refresh='))]
        record('Login web y cookies seguras', code == 200 and len(auth_cookies) == 2
               and all('HttpOnly' in x and 'Secure' in x and 'SameSite=Lax' in x for x in auth_cookies),
               status=code, auth_cookie_count=len(auth_cookies))
        code, _, _ = request('GET', '/api/pedidos/', opener=opener)
        record('Sesion web consulta pedidos propios', code == 200, status=code)
    finally:
        User.objects.filter(pk__in=created).update(is_active=False)
        record('Usuarios de verificacion desactivados', True, count=len(created))
        result = {'timestamp': datetime.now(timezone.utc).isoformat(), 'url': base,
                  'source_commit': os.popen('git -C ' + str(ROOT) + ' rev-parse HEAD').read().strip(),
                  'verified': bool(checks) and all(x['passed'] for x in checks), 'checks': checks,
                  'note': 'Sin credenciales ni JWT. Datos de verificacion identificados; receta retirada, historial conservado.'}
        path = ROOT / args.output
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result['verified'] else 1)


if __name__ == '__main__':
    main()
