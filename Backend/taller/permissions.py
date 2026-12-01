from rest_framework.permissions import BasePermission

from .models import OrdenTrabajo, PerfilUsuario

ROLES_ADMIN = (PerfilUsuario.Rol.ADMINISTRADOR,)
ROLES_GESTION = (PerfilUsuario.Rol.ADMINISTRADOR, PerfilUsuario.Rol.JEFE_TALLER)
ROLES_ATENCION = (
    PerfilUsuario.Rol.ADMINISTRADOR,
    PerfilUsuario.Rol.JEFE_TALLER,
    PerfilUsuario.Rol.RECEPCIONISTA,
)
ROLES_TECNICOS = (
    PerfilUsuario.Rol.ADMINISTRADOR,
    PerfilUsuario.Rol.JEFE_TALLER,
    PerfilUsuario.Rol.MECANICO,
)
ROLES_TALLER = (
    PerfilUsuario.Rol.ADMINISTRADOR,
    PerfilUsuario.Rol.JEFE_TALLER,
    PerfilUsuario.Rol.RECEPCIONISTA,
    PerfilUsuario.Rol.MECANICO,
)

CAMPOS_EDICION_RECEPCIONISTA = {'presupuesto_aprobado'}
CAMPOS_EDICION_MECANICO = {
    'diagnostico',
    'observaciones',
    'trabajos_realizados',
    'repuestos_requeridos',
}

TRANSICIONES_MECANICO = {
    (OrdenTrabajo.Estado.EN_DIAGNOSTICO, OrdenTrabajo.Estado.ESPERA_REPUESTOS),
    (OrdenTrabajo.Estado.EN_DIAGNOSTICO, OrdenTrabajo.Estado.EN_REPARACION),
    (OrdenTrabajo.Estado.ESPERA_REPUESTOS, OrdenTrabajo.Estado.EN_REPARACION),
    (OrdenTrabajo.Estado.EN_REPARACION, OrdenTrabajo.Estado.CONTROL_CALIDAD),
}
TRANSICIONES_RECEPCIONISTA = {
    (OrdenTrabajo.Estado.LISTA, OrdenTrabajo.Estado.ENTREGADA),
}


def obtener_rol_usuario(user):
    """Retorna el rol efectivo de un usuario autenticado y activo, o None si no tiene rol válido."""
    if not user or not user.is_authenticated or not user.is_active:
        return None
    if user.is_superuser:
        return PerfilUsuario.Rol.ADMINISTRADOR
    perfil = getattr(user, 'perfil', None)
    return perfil.rol if perfil else None


def es_mecanico_de_orden(user, orden):
    """Indica si el usuario es el mecánico principal o de apoyo asignado a la OT."""
    if not user or not user.is_authenticated or not orden:
        return False
    return orden.mecanico_asignado_id == user.id or orden.segundo_mecanico_id == user.id


class EsPersonalTaller(BasePermission):
    """Permite acceso a cualquier integrante activo del taller con un rol válido."""
    message = "Tu cuenta no tiene un rol interno autorizado en el taller."

    def has_permission(self, request, view):
        return obtener_rol_usuario(request.user) in ROLES_TALLER


class EsGestionTaller(BasePermission):
    """Acceso exclusivo para Administrador y Jefe de Taller."""
    message = "Esta operación está restringida al Jefe de Taller o Administrador."

    def has_permission(self, request, view):
        return obtener_rol_usuario(request.user) in ROLES_GESTION


class EsAtencionTaller(BasePermission):
    """Acceso para recepción y jefatura (Clientes, Vehículos, Nueva OT, Notificación de retiro)."""
    message = "Esta operación está permitida solo para Recepción, Jefe de Taller o Administrador."

    def has_permission(self, request, view):
        return obtener_rol_usuario(request.user) in ROLES_ATENCION


class PermisoOrdenTrabajo(BasePermission):
    """
    Matriz de permisos para /api/ordenes/ y sus acciones personalizadas:
    - Administrador: acceso total (incluye eliminación física si se requiere).
    - Jefe de Taller: listado, detalle, creación, edición completa, transiciones,
      cancelación, cobro parcial, notificación y reingreso por garantía.
    - Recepcionista: listado, detalle, creación (Nueva OT), registro de aprobación de
      presupuesto (PATCH presupuesto_aprobado), notificación al cliente y entrega (LST -> ENT).
    - Mecánico: listado/detalle solo de sus OTs asignadas, edición de campos técnicos
      (diagnóstico, observaciones, trabajos realizados, repuestos requeridos) y transiciones
      técnicas (DIA -> ESP, DIA -> REP, ESP -> REP, REP -> CAL) sobre sus OTs.
    """
    message = "No tienes permiso para realizar esta operación sobre la orden de trabajo."

    def has_permission(self, request, view):
        rol = obtener_rol_usuario(request.user)
        if rol not in ROLES_TALLER:
            return False

        action = getattr(view, 'action', None)
        if action == 'create':
            self.message = "Solo Recepción, Jefe de Taller o Administrador pueden crear una nueva OT."
            return rol in ROLES_ATENCION
        if action == 'destroy':
            self.message = "Solo un Administrador puede eliminar físicamente una orden de trabajo."
            return rol in ROLES_ADMIN
        if action in ('reingreso_garantia', 'registrar_cobro_parcial'):
            self.message = "Solo el Jefe de Taller o Administrador puede ejecutar esta operación."
            return rol in ROLES_GESTION
        if action == 'notificar_cliente':
            self.message = "Solo Recepción, Jefe de Taller o Administrador pueden registrar la notificación al cliente."
            return rol in ROLES_ATENCION
        if action in ('list', 'retrieve', 'update', 'partial_update', 'cambiar_estado'):
            return True

        return rol in ROLES_GESTION

    def has_object_permission(self, request, view, obj):
        rol = obtener_rol_usuario(request.user)
        if rol in ROLES_GESTION:
            return True

        action = getattr(view, 'action', None)
        if rol == PerfilUsuario.Rol.RECEPCIONISTA:
            if action in ('retrieve', 'update', 'partial_update', 'cambiar_estado', 'notificar_cliente'):
                return True
            return False

        if rol == PerfilUsuario.Rol.MECANICO:
            if not es_mecanico_de_orden(request.user, obj):
                self.message = "No tienes permiso para acceder a órdenes que no están asignadas a ti."
                return False
            if action in ('retrieve', 'update', 'partial_update', 'cambiar_estado'):
                return True
            return False

        return False


class PermisoRepuestoOT(BasePermission):
    """
    Permisos para /api/repuestos/:
    - Administrador y Jefe de Taller: acceso completo.
    - Mecánico: acceso solo sobre repuestos pertenecientes a sus OTs asignadas.
    - Recepcionista: sin acceso (no gestiona repuestos ni costos).
    """
    message = "No tienes permiso para gestionar repuestos en esta orden."

    def has_permission(self, request, view):
        rol = obtener_rol_usuario(request.user)
        if rol not in ROLES_TECNICOS:
            self.message = "Solo el personal técnico o Jefe de Taller puede gestionar repuestos."
            return False

        if rol == PerfilUsuario.Rol.MECANICO and getattr(view, 'action', None) == 'create':
            orden_id = request.data.get('orden')
            if orden_id is not None and str(orden_id).isdigit():
                orden = OrdenTrabajo.objects.filter(pk=int(orden_id)).first()
                if orden and not es_mecanico_de_orden(request.user, orden):
                    self.message = "Solo puedes registrar repuestos en órdenes asignadas a ti."
                    return False
        return True

    def has_object_permission(self, request, view, obj):
        rol = obtener_rol_usuario(request.user)
        if rol in ROLES_GESTION:
            return True

        if rol == PerfilUsuario.Rol.MECANICO:
            if not es_mecanico_de_orden(request.user, obj.orden):
                self.message = "Solo puedes gestionar repuestos de órdenes asignadas a ti."
                return False
            if request.method in ('PUT', 'PATCH') and 'orden' in request.data:
                orden_id = request.data.get('orden')
                if orden_id is not None and str(orden_id).isdigit():
                    orden = OrdenTrabajo.objects.filter(pk=int(orden_id)).first()
                    if orden and not es_mecanico_de_orden(request.user, orden):
                        self.message = "No puedes mover un repuesto a una orden que no tienes asignada."
                        return False
            return True

        return False


class PermisoHorasOT(BasePermission):
    """
    Permisos para /api/horas/:
    - Administrador y Jefe de Taller: acceso completo.
    - Mecánico: solo sobre sus OTs asignadas y únicamente registrando/editando sus propias horas.
    - Recepcionista: sin acceso.
    """
    message = "No tienes permiso para gestionar horas hombre en esta orden."

    def has_permission(self, request, view):
        rol = obtener_rol_usuario(request.user)
        if rol not in ROLES_TECNICOS:
            self.message = "Solo el personal técnico o Jefe de Taller puede gestionar horas hombre."
            return False

        if rol == PerfilUsuario.Rol.MECANICO and getattr(view, 'action', None) == 'create':
            orden_id = request.data.get('orden')
            if orden_id is not None and str(orden_id).isdigit():
                orden = OrdenTrabajo.objects.filter(pk=int(orden_id)).first()
                if orden and not es_mecanico_de_orden(request.user, orden):
                    self.message = "Solo puedes registrar horas hombre en órdenes asignadas a ti."
                    return False

            mecanico_id = request.data.get('mecanico')
            if mecanico_id is not None and str(mecanico_id) != str(request.user.id):
                self.message = "Un mecánico solo puede registrar horas hombre a su propio nombre."
                return False
        return True

    def has_object_permission(self, request, view, obj):
        rol = obtener_rol_usuario(request.user)
        if rol in ROLES_GESTION:
            return True

        if rol == PerfilUsuario.Rol.MECANICO:
            if not es_mecanico_de_orden(request.user, obj.orden):
                self.message = "Solo puedes gestionar horas hombre de órdenes asignadas a ti."
                return False
            if request.method in ('PUT', 'PATCH', 'DELETE') and obj.mecanico_id != request.user.id:
                self.message = "Solo puedes modificar o eliminar tus propios registros de horas hombre."
                return False
            if request.method in ('PUT', 'PATCH'):
                if 'mecanico' in request.data and str(request.data.get('mecanico')) != str(request.user.id):
                    self.message = "Un mecánico solo puede registrar horas hombre a su propio nombre."
                    return False
                if 'orden' in request.data:
                    orden_id = request.data.get('orden')
                    if orden_id is not None and str(orden_id).isdigit():
                        orden = OrdenTrabajo.objects.filter(pk=int(orden_id)).first()
                        if orden and not es_mecanico_de_orden(request.user, orden):
                            self.message = "No puedes mover horas hombre a una orden que no tienes asignada."
                            return False
            return True

        return False
