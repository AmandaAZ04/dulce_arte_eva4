"""Operaciones de respaldo exclusivas del equipo; JWT, CSRF y reautenticación."""
import uuid
from django.conf import settings
from django.http import HttpResponse
from rest_framework import serializers
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from . import backups


class AuthorizationSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, min_length=1, max_length=256)
    confirmacion = serializers.CharField(required=False, max_length=20)
    respaldo_id = serializers.UUIDField(required=False)
    archivo = serializers.FileField(required=False)


class BackupView(APIView):
    permission_classes = [IsAdminUser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'backups'
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_throttles(self):
        return [] if self.request.method == 'GET' else super().get_throttles()

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    def authorize(self, request):
        serializer = AuthorizationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data['password']):
            raise backups.BackupError('La contraseña del administrador no es correcta.', 403)
        return serializer.validated_data

    def handle_exception(self, exc):
        if isinstance(exc, backups.BackupError):
            return Response({'detail': str(exc)}, status=exc.status)
        return super().handle_exception(exc)


class BackupListView(BackupView):
    def get(self, request):
        automatic = settings.BACKUP_RDS_RETENTION_DAYS
        return Response({'respaldos': backups.list_backups(),
                         'alcance': 'Pedidos, recetas, inventario, pagos e historial. Conserva las cuentas actuales.',
                         'automaticos': {'proveedor': 'Amazon RDS', 'retencion_dias': automatic} if automatic else None,
                         'maximo_archivo_mb': 6})

    def post(self, request):
        self.authorize(request)
        return Response(backups.create_backup(request.user.pk), status=201)


class BackupImportView(BackupView):
    def post(self, request):
        data = self.authorize(request)
        upload = data.get('archivo')
        if upload is None:
            raise serializers.ValidationError({'archivo': 'Selecciona una copia .dar.'})
        if upload.size > backups.MAX_FILE:
            raise serializers.ValidationError({'archivo': 'El máximo es 6 MB.'})
        content = upload.read(backups.MAX_FILE + 1)
        return Response(backups.import_backup(content, request.user.pk), status=201)


class BackupRestoreView(BackupView):
    def post(self, request):
        data = self.authorize(request)
        if data.get('confirmacion') != 'RESTAURAR' or not data.get('respaldo_id'):
            raise serializers.ValidationError('Escribe RESTAURAR y selecciona una copia válida.')
        return Response(backups.restore_backup(data['respaldo_id'], request.user.pk))


class BackupDownloadView(BackupView):
    def get(self, request, identifier):
        content = backups.stored(identifier)
        response = HttpResponse(content, content_type='application/octet-stream')
        response['Content-Disposition'] = 'attachment; filename="dulce-arte-' + uuid.UUID(str(identifier)).hex[:12] + '.dar"'
        response['X-Content-Type-Options'] = 'nosniff'
        return response
