import hmac
from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response


class GatewayOriginMiddleware:
    """La integración sobrescribe esta cabecera; evita omitir el Gateway."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        expected = settings.GATEWAY_ORIGIN_SECRET
        if expected and not hmac.compare_digest(request.headers.get('X-Dulce-Origin', '').encode('utf-8'), expected.encode('utf-8')):
            return JsonResponse({'detail': 'Acceso mediante API Gateway requerido.'}, status=403)
        return self.get_response(request)


@require_GET
def health(request):
    # Sin datos personales, direcciones internas ni credenciales.
    return JsonResponse({'status': 'ok', 'service': 'dulce-arte-api'})


@api_view(['GET'])
@permission_classes([IsAdminUser])
def persistence(request):
    """Evidencia del motor real, la conexión TLS y la persistencia."""
    from .models import Insumo, Receta, Pedido, Movimiento
    result = {'engine': connection.vendor,
              'counts': {'insumos': Insumo.objects.count(), 'recetas': Receta.objects.count(),
                         'pedidos': Pedido.objects.count(), 'movimientos': Movimiento.objects.count()}}
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            cursor.execute('SELECT ssl, version FROM pg_stat_ssl WHERE pid = pg_backend_pid()')
            row = cursor.fetchone()
        result['database_tls'] = {'enabled': bool(row and row[0]), 'version': row[1] if row else None}
    return Response(result)
