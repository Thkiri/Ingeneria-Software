from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db.models import Count, F, Q, Value
from django.db.models.functions import Concat, Replace
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError as DRFValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import (
    Cliente,
    Vehiculo,
    OrdenTrabajo,
    HistorialEstadoOT,
    PerfilUsuario,
    DetalleRepuesto,
    RegistroHoras,
    ControlCalidad,
)
from .permissions import (
    CAMPOS_EDICION_MECANICO,
    CAMPOS_EDICION_RECEPCIONISTA,
    ROLES_GESTION,
    TRANSICIONES_MECANICO,
    TRANSICIONES_RECEPCIONISTA,
    EsAtencionTaller,
    EsGestionTaller,
    EsPersonalTaller,
    PermisoHorasOT,
    PermisoOrdenTrabajo,
    PermisoRepuestoOT,
    obtener_rol_usuario,
)
from .serializers import (
    ClienteSerializer,
    VehiculoSerializer,
    OrdenTrabajoSerializer,
    HistorialEstadoOTSerializer,
    UserSimpleSerializer,
    UsuarioTallerSerializer,
    DetalleRepuestoSerializer,
    RegistroHorasSerializer,
    ControlCalidadSerializer,
    ConsultaPublicaOTSerializer,
)


from .validators import es_busqueda_rut, limpiar_rut


class ClienteViewSet(viewsets.ModelViewSet):
    """
    CRUD para Clientes con baja lógica (activo = True/False).
    Soporta filtros detallados:
      - ?search= (RUT con/sin puntos, nombre, apellido, nombre completo, teléfono, correo)
      - ?nombre=, ?rut=, ?telefono=, ?patente=
      - ?activo=true / false y ?solo_activos=true
      - ?rut_exacto= (verificación exacta de duplicados)
      - ?page= y ?page_size= (paginación, ej. 10 por hoja)
    """
    serializer_class = ClienteSerializer
    permission_classes = [IsAuthenticated, EsAtencionTaller]

    def get_queryset(self):
        queryset = Cliente.objects.all().order_by('-activo', 'nombre', 'apellido', 'rut')
        if self.request.query_params.get('solo_activos') == 'true':
            queryset = queryset.filter(activo=True)

        activo_param = (self.request.query_params.get('activo') or '').strip().lower()
        if activo_param == 'true':
            queryset = queryset.filter(activo=True)
        elif activo_param == 'false':
            queryset = queryset.filter(activo=False)

        rut_exacto = self.request.query_params.get('rut_exacto', '').strip()
        if rut_exacto:
            rut_limpio = limpiar_rut(rut_exacto)
            queryset = queryset.annotate(
                rut_normalizado=Replace(Replace(F('rut'), Value('.'), Value('')), Value('-'), Value(''))
            ).filter(rut_normalizado__iexact=rut_limpio)
            return queryset

        nombre_param = self.request.query_params.get('nombre', '').strip()
        rut_param = self.request.query_params.get('rut', '').strip()
        telefono_param = self.request.query_params.get('telefono', '').strip()
        patente_param = self.request.query_params.get('patente', '').strip()
        search = self.request.query_params.get('search', '').strip()

        if nombre_param or rut_param or search:
            queryset = queryset.annotate(
                nombre_completo_db=Concat('nombre', Value(' '), 'apellido'),
                rut_normalizado=Replace(Replace(F('rut'), Value('.'), Value('')), Value('-'), Value('')),
            )

        if nombre_param:
            queryset = queryset.filter(
                Q(nombre__icontains=nombre_param) |
                Q(apellido__icontains=nombre_param) |
                Q(nombre_completo_db__icontains=nombre_param)
            )

        if rut_param:
            filtro_rut = Q(rut__icontains=rut_param)
            if es_busqueda_rut(rut_param):
                filtro_rut |= Q(rut_normalizado__icontains=limpiar_rut(rut_param))
            queryset = queryset.filter(filtro_rut)

        if telefono_param:
            queryset = queryset.filter(telefono__icontains=telefono_param)

        if patente_param:
            patente_limpia = ''.join(ch for ch in patente_param.upper() if ch.isalnum())
            filtro_pat = Q(vehiculos__patente__icontains=patente_param)
            if patente_limpia and patente_limpia != patente_param.upper():
                filtro_pat |= Q(vehiculos__patente__icontains=patente_limpia)
            queryset = queryset.filter(filtro_pat).distinct()

        if search:
            filtro = (
                Q(rut__icontains=search) |
                Q(nombre__icontains=search) |
                Q(apellido__icontains=search) |
                Q(nombre_completo_db__icontains=search) |
                Q(telefono__icontains=search) |
                Q(email__icontains=search)
            )
            if es_busqueda_rut(search):
                filtro |= Q(rut_normalizado__icontains=limpiar_rut(search))
            queryset = queryset.filter(filtro)
        if not patente_param:
            queryset = queryset.annotate(vehiculos_count=Count('vehiculos', distinct=True))
        return queryset

    def destroy(self, request, *args, **kwargs):
        cliente = self.get_object()
        cliente.activo = False
        cliente.save(update_fields=['activo'])
        serializer = self.get_serializer(cliente)
        return Response(serializer.data, status=status.HTTP_200_OK)


class VehiculoViewSet(viewsets.ModelViewSet):
    """
    CRUD para Vehículos con baja lógica (activo = True/False).
    Soporta filtros detallados:
      - ?cliente=<id>, ?solo_activos=true, ?cliente_activo=true, ?activo=true / false
      - ?patente=, ?marca=, ?modelo=, ?anio=, ?propietario= (nombre o RUT del dueño)
      - ?patente_exacta= (verificación exacta de duplicados)
      - ?search= (patente, marca, modelo, marca+modelo o propietario)
      - ?page= y ?page_size= (paginación, ej. 10 por hoja)
    """
    serializer_class = VehiculoSerializer
    permission_classes = [IsAuthenticated, EsAtencionTaller]

    def get_queryset(self):
        queryset = Vehiculo.objects.select_related('cliente').all().order_by('-activo', 'patente')
        if self.request.query_params.get('solo_activos') == 'true':
            queryset = queryset.filter(activo=True)
        if self.request.query_params.get('cliente_activo') == 'true':
            queryset = queryset.filter(cliente__activo=True)

        activo_param = (self.request.query_params.get('activo') or '').strip().lower()
        if activo_param == 'true':
            queryset = queryset.filter(activo=True)
        elif activo_param == 'false':
            queryset = queryset.filter(activo=False)

        cliente_id = self.request.query_params.get('cliente')
        if cliente_id:
            queryset = queryset.filter(cliente_id=cliente_id)

        patente_exacta = self.request.query_params.get('patente_exacta', '').strip()
        if patente_exacta:
            patente_limpia = ''.join(ch for ch in patente_exacta.upper() if ch.isalnum())
            return queryset.filter(patente__iexact=patente_limpia)

        patente_param = self.request.query_params.get('patente', '').strip()
        marca_param = self.request.query_params.get('marca', '').strip()
        modelo_param = self.request.query_params.get('modelo', '').strip()
        anio_param = self.request.query_params.get('anio', '').strip()
        propietario_param = self.request.query_params.get('propietario', '').strip()
        search = self.request.query_params.get('search', '').strip()

        if propietario_param or search:
            queryset = queryset.annotate(
                marca_modelo_db=Concat('marca', Value(' '), 'modelo'),
                cliente_nombre_completo_db=Concat('cliente__nombre', Value(' '), 'cliente__apellido'),
                cliente_rut_normalizado=Replace(
                    Replace(F('cliente__rut'), Value('.'), Value('')), Value('-'), Value('')
                ),
            )

        if patente_param:
            patente_limpia = ''.join(ch for ch in patente_param.upper() if ch.isalnum())
            filtro_pat = Q(patente__icontains=patente_param)
            if patente_limpia and patente_limpia != patente_param.upper():
                filtro_pat |= Q(patente__icontains=patente_limpia)
            queryset = queryset.filter(filtro_pat)

        if marca_param:
            queryset = queryset.filter(marca__icontains=marca_param)

        if modelo_param:
            queryset = queryset.filter(modelo__icontains=modelo_param)

        if anio_param and anio_param.isdigit():
            queryset = queryset.filter(anio=int(anio_param))

        if propietario_param:
            filtro_prop = (
                Q(cliente__nombre__icontains=propietario_param) |
                Q(cliente__apellido__icontains=propietario_param) |
                Q(cliente_nombre_completo_db__icontains=propietario_param) |
                Q(cliente__rut__icontains=propietario_param)
            )
            if es_busqueda_rut(propietario_param):
                filtro_prop |= Q(cliente_rut_normalizado__icontains=limpiar_rut(propietario_param))
            queryset = queryset.filter(filtro_prop)

        if search:
            patente_search = ''.join(ch for ch in search.upper() if ch.isalnum())
            filtro = (
                Q(patente__icontains=search) |
                Q(marca__icontains=search) |
                Q(modelo__icontains=search) |
                Q(marca_modelo_db__icontains=search) |
                Q(cliente__nombre__icontains=search) |
                Q(cliente__apellido__icontains=search) |
                Q(cliente_nombre_completo_db__icontains=search) |
                Q(cliente__rut__icontains=search)
            )
            if patente_search and patente_search != search.upper():
                filtro |= Q(patente__icontains=patente_search)
            if es_busqueda_rut(search):
                filtro |= Q(cliente_rut_normalizado__icontains=limpiar_rut(search))
            queryset = queryset.filter(filtro)
        return queryset

    def destroy(self, request, *args, **kwargs):
        vehiculo = self.get_object()
        vehiculo.activo = False
        vehiculo.save(update_fields=['activo'])
        serializer = self.get_serializer(vehiculo)
        return Response(serializer.data, status=status.HTTP_200_OK)

class MecanicoViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Endpoint para listar exclusivamente a los mecánicos activos del taller para asignaciones.
    """
    serializer_class = UserSimpleSerializer
    permission_classes = [IsAuthenticated, EsPersonalTaller]

    def get_queryset(self):
        return User.objects.filter(
            is_active=True,
            perfil__rol=PerfilUsuario.Rol.MECANICO
        ).select_related('perfil').order_by('first_name', 'username')


class UsuarioTallerViewSet(viewsets.ModelViewSet):
    """
    Gestión de personal del taller (Jefe de Taller, Recepcionista, Mecánico).
    Implementa baja lógica estricta: nunca borra registros físicos de la BD,
    solo deshabilita la cuenta (is_active = False) para preservar trazabilidad histórica.
    """
    serializer_class = UsuarioTallerSerializer
    permission_classes = [IsAuthenticated, EsGestionTaller]

    def get_queryset(self):
        return User.objects.filter(
            perfil__isnull=False
        ).exclude(is_superuser=True).select_related('perfil').order_by('-is_active', 'first_name', 'username')

    def perform_update(self, serializer):
        usuario = serializer.save()
        if not usuario.is_active:
            Token.objects.filter(user=usuario).delete()

    def destroy(self, request, *args, **kwargs):
        usuario = self.get_object()
        usuario.is_active = False
        usuario.save(update_fields=['is_active'])
        Token.objects.filter(user=usuario).delete()
        serializer = self.get_serializer(usuario)
        return Response(serializer.data, status=status.HTTP_200_OK)


class DetalleRepuestoViewSet(viewsets.ModelViewSet):
    """
    CRUD para repuestos e insumos vinculados a las OTs (HU-10).
    Filtro por orden: ?orden=<id>
    """
    serializer_class = DetalleRepuestoSerializer
    permission_classes = [IsAuthenticated, PermisoRepuestoOT]

    def get_queryset(self):
        queryset = DetalleRepuesto.objects.select_related('orden').filter(
            ciclo=F('orden__ciclo')
        ).order_by('id')
        if self.action == 'list' and obtener_rol_usuario(self.request.user) == PerfilUsuario.Rol.MECANICO:
            queryset = queryset.filter(
                Q(orden__mecanico_asignado=self.request.user) | Q(orden__segundo_mecanico=self.request.user)
            )
        orden_id = self.request.query_params.get('orden')
        if orden_id:
            queryset = queryset.filter(orden_id=orden_id)
        return queryset

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ValidationError as e:
            mensaje = e.messages[0] if hasattr(e, 'messages') else str(e)
            raise DRFValidationError({"error": mensaje})


class RegistroHorasViewSet(viewsets.ModelViewSet):
    """
    CRUD para registro de horas hombre (HU-05).
    Filtros soportados: ?orden=<id> y ?mecanico=<id>
    """
    serializer_class = RegistroHorasSerializer
    permission_classes = [IsAuthenticated, PermisoHorasOT]

    def get_queryset(self):
        queryset = RegistroHoras.objects.select_related(
            'orden', 'mecanico', 'mecanico__perfil'
        ).filter(ciclo=F('orden__ciclo')).order_by('-fecha', '-id')
        if self.action == 'list' and obtener_rol_usuario(self.request.user) == PerfilUsuario.Rol.MECANICO:
            queryset = queryset.filter(
                Q(orden__mecanico_asignado=self.request.user) | Q(orden__segundo_mecanico=self.request.user)
            )
        orden_id = self.request.query_params.get('orden')
        if orden_id:
            queryset = queryset.filter(orden_id=orden_id)
        mecanico_id = self.request.query_params.get('mecanico')
        if mecanico_id:
            queryset = queryset.filter(mecanico_id=mecanico_id)
        return queryset

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ValidationError as e:
            mensaje = e.messages[0] if hasattr(e, 'messages') else str(e)
            raise DRFValidationError({"error": mensaje})


class ControlCalidadViewSet(viewsets.ModelViewSet):
    """
    Inspección y certificación técnica de calidad previa a entrega (HU-07).
    """
    serializer_class = ControlCalidadSerializer
    permission_classes = [IsAuthenticated, EsGestionTaller]

    def get_queryset(self):
        queryset = ControlCalidad.objects.select_related('orden', 'jefe_taller', 'jefe_taller__perfil').all().order_by('-fecha')
        orden_id = self.request.query_params.get('orden')
        if orden_id:
            queryset = queryset.filter(orden_id=orden_id)
        return queryset

    def perform_create(self, serializer):
        jefe = serializer.validated_data.get('jefe_taller') or self.request.user
        serializer.save(jefe_taller=jefe)

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ValidationError as e:
            mensaje = e.messages[0] if hasattr(e, 'messages') else str(e)
            raise DRFValidationError({"error": mensaje})


class OrdenTrabajoViewSet(viewsets.ModelViewSet):
    """
    CRUD principal para Órdenes de Trabajo.
    Filtros soportados vía query params:
      - ?estado=ING / DIA / ESP / REP / CAL / LST / ENT / CAN
      - ?cliente=<id>
      - ?vehiculo=<id>
      - ?mecanico=<id>
      - ?periodo=todas / hoy / semana / semana_anterior / mes / mes_especifico / rango
      - ?mes=YYYY-MM (para mes específico)
      - ?fecha_desde=YYYY-MM-DD y ?fecha_hasta=YYYY-MM-DD (para rango o fecha exacta)
      - ?search=<texto> (busca en número OT, patente, cliente)
    """
    serializer_class = OrdenTrabajoSerializer
    permission_classes = [IsAuthenticated, PermisoOrdenTrabajo]

    def get_queryset(self):
        queryset = OrdenTrabajo.objects.select_related(
            'cliente', 'vehiculo', 'mecanico_asignado', 'creado_por'
        ).prefetch_related(
            'historial_estados', 'repuestos_detalle', 'registro_horas', 'controles_calidad', 'cierres_cobro'
        ).all().order_by('-numero')

        if self.action == 'list' and obtener_rol_usuario(self.request.user) == PerfilUsuario.Rol.MECANICO:
            queryset = queryset.filter(
                Q(mecanico_asignado=self.request.user) | Q(segundo_mecanico=self.request.user)
            )

        estado = self.request.query_params.get('estado')
        if estado:
            queryset = queryset.filter(estado=estado.upper())

        cliente_id = self.request.query_params.get('cliente')
        if cliente_id:
            queryset = queryset.filter(cliente_id=cliente_id)

        vehiculo_id = self.request.query_params.get('vehiculo')
        if vehiculo_id:
            queryset = queryset.filter(vehiculo_id=vehiculo_id)

        mecanico_id = self.request.query_params.get('mecanico')
        if mecanico_id:
            queryset = queryset.filter(Q(mecanico_asignado_id=mecanico_id) | Q(segundo_mecanico_id=mecanico_id))

        periodo = (self.request.query_params.get('periodo') or '').strip().lower()
        mes_param = (self.request.query_params.get('mes') or '').strip()
        fecha_desde_param = (self.request.query_params.get('fecha_desde') or '').strip()
        fecha_hasta_param = (self.request.query_params.get('fecha_hasta') or '').strip()

        if periodo and periodo != 'todas':
            hoy = timezone.localdate()
            if periodo == 'hoy':
                queryset = queryset.filter(fecha_ingreso=hoy)
            elif periodo == 'semana':
                inicio_semana = hoy - timedelta(days=hoy.weekday())
                fin_semana = inicio_semana + timedelta(days=6)
                queryset = queryset.filter(fecha_ingreso__range=(inicio_semana, fin_semana))
            elif periodo == 'semana_anterior':
                inicio_semana = hoy - timedelta(days=hoy.weekday() + 7)
                fin_semana = inicio_semana + timedelta(days=6)
                queryset = queryset.filter(fecha_ingreso__range=(inicio_semana, fin_semana))
            elif periodo == 'mes':
                queryset = queryset.filter(fecha_ingreso__year=hoy.year, fecha_ingreso__month=hoy.month)

        if mes_param and len(mes_param) == 7 and '-' in mes_param:
            anio_str, mes_str = mes_param.split('-', 1)
            if anio_str.isdigit() and mes_str.isdigit():
                anio_val, mes_val = int(anio_str), int(mes_str)
                if 1 <= mes_val <= 12:
                    queryset = queryset.filter(fecha_ingreso__year=anio_val, fecha_ingreso__month=mes_val)

        if fecha_desde_param:
            try:
                queryset = queryset.filter(fecha_ingreso__gte=date.fromisoformat(fecha_desde_param))
            except ValueError:
                pass

        if fecha_hasta_param:
            try:
                queryset = queryset.filter(fecha_ingreso__lte=date.fromisoformat(fecha_hasta_param))
            except ValueError:
                pass

        search = self.request.query_params.get('search', '').strip()
        if search:
            filtro = (
                Q(vehiculo__patente__icontains=search) |
                Q(cliente__nombre__icontains=search) |
                Q(cliente__apellido__icontains=search) |
                Q(cliente__rut__icontains=search)
            )
            if search.isdigit():
                filtro |= Q(numero=int(search))
            queryset = queryset.filter(filtro)

        return queryset

    def perform_create(self, serializer):
        usuario = self.request.user if self.request.user.is_authenticated else None
        serializer.save(creado_por=usuario)

    def update(self, request, *args, **kwargs):
        rol = obtener_rol_usuario(request.user)
        if rol not in ROLES_GESTION:
            partial = kwargs.get('partial', False)
            if not partial:
                raise PermissionDenied(
                    "Solo el Jefe de Taller o Administrador puede reemplazar completamente una orden."
                )
            campos_enviados = set(request.data.keys())
            if rol == PerfilUsuario.Rol.RECEPCIONISTA:
                campos_permitidos = CAMPOS_EDICION_RECEPCIONISTA
                mensaje = "Recepción solo puede registrar la aprobación o rechazo del presupuesto en la orden."
            elif rol == PerfilUsuario.Rol.MECANICO:
                campos_permitidos = CAMPOS_EDICION_MECANICO
                mensaje = "El mecánico solo puede actualizar diagnóstico, observaciones y trabajos técnicos en sus órdenes."
            else:
                raise PermissionDenied("No tienes permiso para modificar esta orden.")

            if campos_enviados - campos_permitidos:
                raise PermissionDenied(mensaje)

        return super().update(request, *args, **kwargs)

    @action(detail=True, methods=['post'], url_path='cambiar-estado')
    def cambiar_estado(self, request, pk=None):
        """
        Acción personalizada para transicionar de estado con trazabilidad automática y
        validación estricta de la máquina de estados finitos y permisos por rol.
        Payload esperado: { "nuevo_estado": "REP", "observacion": "Opcional" }
        """
        orden = self.get_object()
        nuevo_estado = request.data.get('nuevo_estado')
        observacion = request.data.get('observacion', '')

        valid_estados = [choice[0] for choice in OrdenTrabajo.Estado.choices]
        if not nuevo_estado or nuevo_estado not in valid_estados:
            return Response(
                {"error": f"Estado inválido. Opciones válidas: {valid_estados}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        rol = obtener_rol_usuario(request.user)
        reingreso_garantia = bool(request.data.get('reingreso_garantia', False))
        if rol not in ROLES_GESTION:
            if reingreso_garantia:
                raise PermissionDenied("Solo el Jefe de Taller o Administrador puede autorizar un reingreso por garantía.")
            if rol == PerfilUsuario.Rol.RECEPCIONISTA:
                if (orden.estado, nuevo_estado) not in TRANSICIONES_RECEPCIONISTA:
                    raise PermissionDenied(
                        "Recepción solo puede marcar como Entregada una orden que esté Lista para Entregar."
                    )
            elif rol == PerfilUsuario.Rol.MECANICO:
                if (orden.estado, nuevo_estado) not in TRANSICIONES_MECANICO:
                    raise PermissionDenied(
                        "El mecánico solo puede avanzar etapas técnicas permitidas sobre sus órdenes asignadas."
                    )
            else:
                raise PermissionDenied("No tienes permiso para cambiar el estado de la orden.")

        usuario = request.user if request.user.is_authenticated else None
        try:
            orden.registrar_cambio_estado(
                nuevo_estado,
                usuario=usuario,
                observacion=observacion,
                reingreso_garantia=reingreso_garantia,
            )
        except ValidationError as e:
            mensaje = e.messages[0] if hasattr(e, 'messages') else str(e)
            return Response({"error": mensaje}, status=status.HTTP_400_BAD_REQUEST)

        if hasattr(orden, '_prefetched_objects_cache'):
            orden._prefetched_objects_cache = {}
        serializer = self.get_serializer(orden)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='reingreso-garantia')
    def reingreso_garantia(self, request, pk=None):
        """
        Reabre de forma atómica una orden Entregada a 'En Diagnóstico' por garantía
        (diagnóstico $0, mano de obra $0, nuevo ciclo limpio preservando controles previos).
        """
        orden = self.get_object()
        observacion = request.data.get(
            'observacion',
            'Reingreso por garantía autorizado por Jefe de Taller (Diagnóstico $0, MO $0)',
        )
        if not isinstance(observacion, str):
            return Response({"error": "La observación debe ser texto."}, status=status.HTTP_400_BAD_REQUEST)

        usuario = request.user if request.user.is_authenticated else None
        try:
            orden.registrar_cambio_estado(
                OrdenTrabajo.Estado.EN_DIAGNOSTICO,
                usuario=usuario,
                observacion=observacion.strip() or 'Reingreso por garantía autorizado',
                reingreso_garantia=True,
            )
        except ValidationError as e:
            mensaje = e.messages[0] if hasattr(e, 'messages') else str(e)
            return Response({"error": mensaje}, status=status.HTTP_400_BAD_REQUEST)

        if hasattr(orden, '_prefetched_objects_cache'):
            orden._prefetched_objects_cache = {}
        serializer = self.get_serializer(orden)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='notificar-cliente')
    def notificar_cliente(self, request, pk=None):
        """
        Registra en la bitácora de auditoría que Recepción o el Jefe de Taller
        notificó telefónicamente al cliente que su vehículo está listo para retiro (HU-09).
        """
        orden = self.get_object()
        if orden.estado != OrdenTrabajo.Estado.LISTA:
            return Response(
                {"error": "Solo puedes registrar el aviso cuando la orden está lista para entrega."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        observacion_extra = request.data.get('observacion', '')
        if not isinstance(observacion_extra, str):
            return Response({"error": "La observación debe ser texto."}, status=status.HTTP_400_BAD_REQUEST)

        detalle_obs = f"{HistorialEstadoOT.PREFIJO_AVISO_RETIRO}: vehículo listo para retiro."
        if observacion_extra.strip():
            detalle_obs += f" {observacion_extra.strip()}"

        usuario = request.user if request.user.is_authenticated else None
        HistorialEstadoOT.objects.create(
            orden=orden,
            estado_anterior=orden.estado,
            estado_nuevo=orden.estado,
            usuario=usuario,
            observacion=detalle_obs[:255],
        )

        if hasattr(orden, '_prefetched_objects_cache'):
            orden._prefetched_objects_cache = {}
        serializer = self.get_serializer(orden)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='registrar-cobro-parcial')
    def registrar_cobro_parcial(self, request, pk=None):
        """
        Registra el cobro parcial pagado por lo consumido hasta el momento
        para habilitar la cancelación de una orden que ya se encuentra en reparación.
        """
        orden = self.get_object()
        if orden.estado != OrdenTrabajo.Estado.EN_REPARACION:
            return Response(
                {"error": "El cobro parcial por cancelación solo aplica cuando la orden está 'En Reparación'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        observacion_extra = request.data.get('observacion', '')
        if not isinstance(observacion_extra, str):
            return Response({"error": "La observación debe ser texto."}, status=status.HTTP_400_BAD_REQUEST)

        monto = Decimal(f"{orden.total_a_pagar:.2f}")
        orden.cobro_parcial_pagado = True
        orden.monto_cobro_parcial = monto
        orden.save(update_fields=['cobro_parcial_pagado', 'monto_cobro_parcial'])

        detalle_obs = f"Cobro parcial registrado y pagado (${monto:,.0f} CLP)."
        if observacion_extra.strip():
            detalle_obs += f" {observacion_extra.strip()}"

        usuario = request.user if request.user.is_authenticated else None
        HistorialEstadoOT.objects.create(
            orden=orden,
            estado_anterior=orden.estado,
            estado_nuevo=orden.estado,
            usuario=usuario,
            observacion=detalle_obs[:255],
        )

        if hasattr(orden, '_prefetched_objects_cache'):
            orden._prefetched_objects_cache = {}
        serializer = self.get_serializer(orden)
        return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def consulta_publica_cliente(request):
    """
    Endpoint público para consulta de clientes sin fricción ni credenciales (HU-08).
    Query params requeridos: ?rut=15.234.567-8&patente=GHKL-45
    """
    rut = request.query_params.get('rut', '').strip().upper()
    patente = request.query_params.get('patente', '').strip().upper()

    if not rut or not patente:
        return Response(
            {"error": "Debes ingresar tanto el RUT del cliente como la patente del vehículo."},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Normalizar RUT con y sin puntos para que funcione con cualquier formato ingresado
    rut_limpio = rut.replace('.', '')
    rut_con_puntos = rut_limpio
    if '-' in rut_limpio:
        cuerpo, dv = rut_limpio.split('-', 1)
        if cuerpo.isdigit() and len(cuerpo) >= 7:
            rut_con_puntos = f"{int(cuerpo):,}".replace(',', '.') + f"-{dv}"

    patente_limpia = patente.replace('-', '').replace(' ', '')

    # Buscar la OT más reciente que coincida con RUT y Patente
    orden = OrdenTrabajo.objects.select_related(
        'cliente', 'vehiculo', 'mecanico_asignado'
    ).prefetch_related('historial_estados').filter(
        Q(cliente__rut__iexact=rut) | Q(cliente__rut__iexact=rut_limpio) | Q(cliente__rut__iexact=rut_con_puntos),
        Q(vehiculo__patente__iexact=patente) | Q(vehiculo__patente__iexact=patente_limpia)
    ).order_by('-numero').first()

    if not orden:
        return Response(
            {"error": "No encontramos una orden con esos datos. Revisa el RUT y la patente e inténtalo otra vez."},
            status=status.HTTP_404_NOT_FOUND
        )

    serializer = ConsultaPublicaOTSerializer(orden)
    return Response(serializer.data, status=status.HTTP_200_OK)


def _construir_payload_sesion(user, token=None):
    perfil = getattr(user, 'perfil', None)
    rol_bd = obtener_rol_usuario(user)

    if rol_bd in (PerfilUsuario.Rol.ADMINISTRADOR, PerfilUsuario.Rol.JEFE_TALLER):
        rol_ui = 'JEFE_TALLER'
        rol_label = 'Administrador' if rol_bd == PerfilUsuario.Rol.ADMINISTRADOR else 'Jefe de taller'
        vista_inicial = 'dashboard'
    elif rol_bd == PerfilUsuario.Rol.RECEPCIONISTA:
        rol_ui = 'RECEPCIONISTA'
        rol_label = 'Recepción'
        vista_inicial = 'recepcion-inicio'
    else:
        rol_ui = 'MECANICO'
        rol_label = 'Mecánico'
        vista_inicial = 'mecanico-ordenes'

    nombre = f"{user.first_name} {user.last_name}".strip() or user.username
    partes = nombre.split()
    iniciales = (partes[0][0] + (partes[1][0] if len(partes) > 1 else partes[0][1:2])).upper()

    payload = {
        'id': user.id,
        'username': user.username,
        'nombre': nombre,
        'iniciales': iniciales,
        'rol': rol_ui,
        'rol_bd': rol_bd,
        'rolLabel': rol_label,
        'especialidad': perfil.especialidad if perfil else '',
        'tarifa_hora': float(perfil.tarifa_hora) if perfil else 0.0,
        'vistaInicial': vista_inicial,
    }
    if token is not None:
        payload['token'] = token
    return payload


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def login_taller(request):
    """
    Autenticación real contra la tabla auth_user + PerfilUsuario de Django.
    Emite un token de DRF para autenticar las operaciones internas de la API.
    """
    username = (request.data.get('username') or '').strip()
    password = request.data.get('password') or ''

    if not username or not password:
        return Response(
            {"error": "Debes ingresar usuario y contraseña."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = User.objects.select_related('perfil').filter(username__iexact=username).first()
    if not user or not user.check_password(password):
        return Response(
            {"error": "Usuario o contraseña incorrectos."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if not user.is_active:
        return Response(
            {"error": "Esta cuenta se encuentra deshabilitada. Contacta al Jefe de Taller."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if obtener_rol_usuario(user) is None:
        return Response(
            {"error": "Esta cuenta no tiene un rol interno asignado. Contacta al Jefe de Taller."},
            status=status.HTTP_403_FORBIDDEN,
        )

    token, _ = Token.objects.get_or_create(user=user)
    return Response(_construir_payload_sesion(user, token=token.key), status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_taller(request):
    """Revoca el token actual del usuario autenticado para cerrar la sesión de la API."""
    Token.objects.filter(user=request.user).delete()
    return Response({"detail": "Sesión cerrada correctamente."}, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated, EsPersonalTaller])
def sesion_actual(request):
    """Devuelve el perfil del usuario actualmente autenticado por token/sesión."""
    return Response(_construir_payload_sesion(request.user), status=status.HTTP_200_OK)
