from django.urls import path,include
from rest_framework.routers import DefaultRouter
from . import views,payment_views
from .auth_views import CuentaJWTView, RenovarCookieView, ObtenerTokenView, RenovarTokenView, CsrfView
from .operations import health, persistence
from .backup_views import BackupListView, BackupImportView, BackupRestoreView, BackupDownloadView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
router=DefaultRouter()
router.register('recetas',views.RecetaViewSet,basename='receta')
router.register('insumos',views.InsumoViewSet)
router.register('pedidos',views.PedidoViewSet,basename='pedido')
router.register('movimientos',views.MovimientoViewSet)
urlpatterns=[path('cuenta/',views.cuenta),path('seguimiento/<uuid:token>/',views.seguimiento),path('pagos/disponibilidad/',payment_views.disponibilidad),path('pagos/iniciar/',payment_views.iniciar),path('pagos/pedido/<int:pedido_id>/iniciar/',payment_views.iniciar_pedido),path('pagos/<int:pago_id>/verificar/',payment_views.verificar),path('pagos/retorno/',payment_views.retorno,name='webpay-return'),path('',include(router.urls))]
urlpatterns[0] = path('cuenta/', CuentaJWTView.as_view(), name='cuenta-jwt')
urlpatterns = [
    path('respaldos/', BackupListView.as_view(), name='backup-list'),
    path('respaldos/importar/', BackupImportView.as_view(), name='backup-import'),
    path('respaldos/restaurar/', BackupRestoreView.as_view(), name='backup-restore'),
    path('respaldos/<str:identifier>/descargar/', BackupDownloadView.as_view(), name='backup-download'),
    path('health/', health, name='health'),
    path('health', health, name='health-gateway'),
    path('evidencia/persistencia/', persistence, name='persistence'),
    path('auth/refresh/', RenovarCookieView.as_view(), name='cookie-refresh'),
    path('auth/csrf/', CsrfView.as_view(), name='csrf'),
    path('token/', ObtenerTokenView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', RenovarTokenView.as_view(), name='token_refresh'),
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
] + urlpatterns

