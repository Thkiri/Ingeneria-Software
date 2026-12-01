from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ClienteViewSet,
    VehiculoViewSet,
    OrdenTrabajoViewSet,
    MecanicoViewSet,
    UsuarioTallerViewSet,
    DetalleRepuestoViewSet,
    RegistroHorasViewSet,
    ControlCalidadViewSet,
    consulta_publica_cliente,
    login_taller,
    logout_taller,
    sesion_actual,
)

router = DefaultRouter()
router.register(r'clientes', ClienteViewSet, basename='cliente')
router.register(r'vehiculos', VehiculoViewSet, basename='vehiculo')
router.register(r'ordenes', OrdenTrabajoViewSet, basename='ordentrabajo')
router.register(r'mecanicos', MecanicoViewSet, basename='mecanico')
router.register(r'usuarios', UsuarioTallerViewSet, basename='usuario')
router.register(r'repuestos', DetalleRepuestoViewSet, basename='repuesto')
router.register(r'horas', RegistroHorasViewSet, basename='horas')
router.register(r'controles-calidad', ControlCalidadViewSet, basename='control-calidad')

urlpatterns = [
    path('login/', login_taller, name='login-taller'),
    path('logout/', logout_taller, name='logout-taller'),
    path('sesion/', sesion_actual, name='sesion-actual'),
    path('consulta-publica/', consulta_publica_cliente, name='consulta-publica'),
    path('', include(router.urls)),
]
