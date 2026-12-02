from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import F, Value
from django.db.models.functions import Replace
from django.utils import timezone
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    Cliente,
    Vehiculo,
    OrdenTrabajo,
    HistorialEstadoOT,
    PerfilUsuario,
    DetalleRepuesto,
    RegistroHoras,
    ControlCalidad,
    CierreCobroOT,
)
from .validators import limpiar_rut, normalizar_rut, validar_rut_chileno, validar_telefono_numerico


class PerfilUsuarioSerializer(serializers.ModelSerializer):
    """Serializador para el perfil laboral y rol del personal del taller."""
    rol_display = serializers.CharField(source='get_rol_display', read_only=True)

    class Meta:
        model = PerfilUsuario
        fields = ['id', 'rut', 'rol', 'rol_display', 'especialidad', 'tarifa_hora']


class UserSimpleSerializer(serializers.ModelSerializer):
    """Representación resumida de usuarios para asignaciones, roles y auditoría."""
    nombre_completo = serializers.SerializerMethodField()
    rol = serializers.SerializerMethodField()
    rol_display = serializers.SerializerMethodField()
    especialidad = serializers.SerializerMethodField()
    tarifa_hora = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'first_name', 'last_name',
            'nombre_completo', 'rol', 'rol_display', 'especialidad', 'tarifa_hora'
        ]

    def get_nombre_completo(self, obj):
        full = f"{obj.first_name} {obj.last_name}".strip()
        return full if full else obj.username

    def get_rol(self, obj):
        return obj.perfil.rol if hasattr(obj, 'perfil') else 'MECANICO'

    def get_rol_display(self, obj):
        return obj.perfil.get_rol_display() if hasattr(obj, 'perfil') else 'Mecánico'

    def get_especialidad(self, obj):
        return obj.perfil.especialidad if hasattr(obj, 'perfil') else ''

    def get_tarifa_hora(self, obj):
        return float(obj.perfil.tarifa_hora) if hasattr(obj, 'perfil') else 0.0


class UsuarioTallerSerializer(serializers.ModelSerializer):
    """
    Serializador integral para crear, editar y habilitar/deshabilitar personal del taller
    (User + PerfilUsuario) con baja lógica (is_active).
    """
    nombre_completo = serializers.SerializerMethodField()
    rut = serializers.CharField(max_length=12, required=False, allow_blank=True, allow_null=True, write_only=True)
    rol = serializers.ChoiceField(choices=PerfilUsuario.Rol.choices, default=PerfilUsuario.Rol.MECANICO, write_only=True)
    especialidad = serializers.CharField(max_length=100, required=False, allow_blank=True, default='', write_only=True)
    tarifa_hora = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0, required=False, default=0.00, write_only=True)
    password = serializers.CharField(max_length=128, write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'first_name', 'last_name', 'email', 'is_active',
            'nombre_completo', 'password', 'rut', 'rol', 'especialidad', 'tarifa_hora'
        ]

    def validate_rut(self, value):
        if value and value.strip():
            try:
                validar_rut_chileno(value.strip())
            except DjangoValidationError as e:
                raise serializers.ValidationError(e.messages[0])
            rut_canonico = normalizar_rut(value)
            rut_limpio = limpiar_rut(rut_canonico)
            qs = PerfilUsuario.objects.exclude(rut__isnull=True).exclude(rut='').annotate(
                rut_normalizado=Replace(Replace(F('rut'), Value('.'), Value('')), Value('-'), Value(''))
            ).filter(rut_normalizado__iexact=rut_limpio)
            if self.instance and hasattr(self.instance, 'perfil'):
                qs = qs.exclude(pk=self.instance.perfil.pk)
            if qs.exists():
                raise serializers.ValidationError("Ya existe un integrante del taller registrado con este RUT.")
            return rut_canonico
        return None

    def get_nombre_completo(self, obj):
        full = f"{obj.first_name} {obj.last_name}".strip()
        return full if full else obj.username

    def to_representation(self, instance):
        data = super().to_representation(instance)
        perfil = getattr(instance, 'perfil', None)
        data['rut'] = perfil.rut if perfil and perfil.rut else ''
        data['rol'] = perfil.rol if perfil else PerfilUsuario.Rol.MECANICO
        data['rol_display'] = perfil.get_rol_display() if perfil else 'Mecánico'
        data['especialidad'] = perfil.especialidad if perfil else ''
        data['tarifa_hora'] = float(perfil.tarifa_hora) if perfil else 0.0
        return data

    def create(self, validated_data):
        rut = validated_data.pop('rut', None) or None
        rol = validated_data.pop('rol', PerfilUsuario.Rol.MECANICO)
        especialidad = validated_data.pop('especialidad', '')
        tarifa_hora = validated_data.pop('tarifa_hora', 0.00)
        password = validated_data.pop('password', None) or 'taller2026'

        user = User(**validated_data)
        user.set_password(password)
        user.save()

        PerfilUsuario.objects.update_or_create(
            usuario=user,
            defaults={
                'rut': rut.upper().strip() if rut else None,
                'rol': rol,
                'especialidad': especialidad.strip(),
                'tarifa_hora': tarifa_hora,
            }
        )
        return user

    def update(self, instance, validated_data):
        rut = validated_data.pop('rut', None)
        rol = validated_data.pop('rol', None)
        especialidad = validated_data.pop('especialidad', None)
        tarifa_hora = validated_data.pop('tarifa_hora', None)
        password = validated_data.pop('password', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password and password.strip():
            instance.set_password(password.strip())
        instance.save()

        perfil, _ = PerfilUsuario.objects.get_or_create(usuario=instance)
        if rut is not None:
            perfil.rut = rut.upper().strip() if rut.strip() else None
        if rol is not None:
            perfil.rol = rol
        if especialidad is not None:
            perfil.especialidad = especialidad.strip()
        if tarifa_hora is not None:
            perfil.tarifa_hora = tarifa_hora
        perfil.save()
        instance.perfil = perfil
        return instance


class ClienteSerializer(serializers.ModelSerializer):
    """Serializador para el modelo Cliente con validación de RUT (Módulo 11), teléfono y baja lógica."""
    nombre_completo = serializers.SerializerMethodField()
    cantidad_vehiculos = serializers.SerializerMethodField()

    class Meta:
        model = Cliente
        fields = [
            'id', 'rut', 'nombre', 'apellido', 'telefono', 'email',
            'activo', 'nombre_completo', 'cantidad_vehiculos',
        ]

    def get_nombre_completo(self, obj):
        return f"{obj.nombre} {obj.apellido}".strip()

    def get_cantidad_vehiculos(self, obj):
        if hasattr(obj, 'vehiculos_count'):
            return obj.vehiculos_count
        return obj.vehiculos.count()

    def validate_rut(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("El RUT del cliente es obligatorio.")
        try:
            validar_rut_chileno(value.strip())
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.messages[0])
        rut_canonico = normalizar_rut(value)
        rut_limpio = limpiar_rut(rut_canonico)
        qs = Cliente.objects.annotate(
            rut_normalizado=Replace(Replace(F('rut'), Value('.'), Value('')), Value('-'), Value(''))
        ).filter(rut_normalizado__iexact=rut_limpio)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Ya existe un cliente registrado con este RUT.")
        return rut_canonico

    def validate_telefono(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("El teléfono de contacto del cliente es obligatorio.")
        try:
            validar_telefono_numerico(value.strip())
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.messages[0])
        return value.strip()


class VehiculoSerializer(serializers.ModelSerializer):
    """Serializador para el modelo Vehiculo con rangos coherentes y baja lógica."""
    cliente_detalle = ClienteSerializer(source='cliente', read_only=True)
    descripcion = serializers.SerializerMethodField()

    class Meta:
        model = Vehiculo
        fields = [
            'id', 'patente', 'marca', 'modelo', 'anio',
            'kilometraje', 'cliente', 'activo', 'cliente_detalle', 'descripcion'
        ]

    def get_descripcion(self, obj):
        return f"{obj.patente} — {obj.marca} {obj.modelo} ({obj.anio})"

    def validate_anio(self, value):
        anio_max = date.today().year + 1
        if value < 1950 or value > anio_max:
            raise serializers.ValidationError(f"El año debe estar entre 1950 y {anio_max}.")
        return value

    def validate_kilometraje(self, value):
        if value < 0 or value > 2000000:
            raise serializers.ValidationError("El kilometraje debe estar entre 0 y 2.000.000 km.")
        return value


class HistorialEstadoOTSerializer(serializers.ModelSerializer):
    """Serializador de auditoría para la línea de tiempo de cambios de estado."""
    estado_anterior_display = serializers.CharField(source='get_estado_anterior_display', read_only=True)
    estado_nuevo_display = serializers.CharField(source='get_estado_nuevo_display', read_only=True)
    usuario_detalle = UserSimpleSerializer(source='usuario', read_only=True)

    class Meta:
        model = HistorialEstadoOT
        fields = [
            'id', 'orden', 'estado_anterior', 'estado_anterior_display',
            'estado_nuevo', 'estado_nuevo_display', 'fecha', 'usuario',
            'usuario_detalle', 'observacion'
        ]
        read_only_fields = ['fecha']


class DetalleRepuestoSerializer(serializers.ModelSerializer):
    cantidad = serializers.IntegerField(min_value=1, max_value=9999, required=False)
    precio_unitario = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = DetalleRepuesto
        fields = ['id', 'orden', 'nombre_pieza', 'cantidad', 'precio_unitario', 'subtotal']

    def validate(self, attrs):
        orden = attrs.get('orden') or (self.instance.orden if self.instance else None)
        if self.instance and self.instance.orden.cobro_bloqueado:
            raise serializers.ValidationError(
                "No se pueden modificar los repuestos de una orden que ya aprobó control de calidad o está cerrada."
            )
        if orden and orden.cobro_bloqueado:
            raise serializers.ValidationError(
                "No se pueden modificar los repuestos de una orden que ya aprobó control de calidad o está cerrada."
            )
        return attrs


class RegistroHorasSerializer(serializers.ModelSerializer):
    horas = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0.01"), max_value=Decimal("24.00"))
    tarifa = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
    costo = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    mecanico_detalle = UserSimpleSerializer(source='mecanico', read_only=True)

    class Meta:
        model = RegistroHoras
        fields = [
            'id', 'orden', 'mecanico', 'mecanico_detalle',
            'horas', 'tarifa', 'fecha', 'descripcion', 'costo'
        ]
        read_only_fields = ['fecha']

    def validate(self, attrs):
        orden = attrs.get('orden') or (self.instance.orden if self.instance else None)
        if self.instance and self.instance.orden.cobro_bloqueado:
            raise serializers.ValidationError(
                "No se pueden modificar las horas hombre de una orden que ya aprobó control de calidad o está cerrada."
            )
        if orden and orden.cobro_bloqueado:
            raise serializers.ValidationError(
                "No se pueden modificar las horas hombre de una orden que ya aprobó control de calidad o está cerrada."
            )
        if orden and orden.estado in [
            OrdenTrabajo.Estado.INGRESADA,
            OrdenTrabajo.Estado.EN_DIAGNOSTICO,
            OrdenTrabajo.Estado.ESPERA_REPUESTOS,
        ]:
            raise serializers.ValidationError(
                "No se pueden registrar horas antes de 'En Reparación' (ni en diagnóstico ni en espera de repuestos)."
            )
        if orden and orden.reingresado_por_garantia:
            attrs['tarifa'] = Decimal("0.00")
        return attrs


class ControlCalidadSerializer(serializers.ModelSerializer):
    """Serializador para la inspección y certificación técnica de calidad (HU-07)."""
    jefe_taller_detalle = UserSimpleSerializer(source='jefe_taller', read_only=True)

    class Meta:
        model = ControlCalidad
        fields = [
            'id', 'orden', 'ciclo', 'jefe_taller', 'jefe_taller_detalle',
            'aprobado', 'observaciones', 'fecha'
        ]
        read_only_fields = ['fecha', 'ciclo']
        extra_kwargs = {
            'jefe_taller': {'required': False},
        }

    def validate(self, attrs):
        orden = attrs.get('orden') or (self.instance.orden if self.instance else None)
        if self.instance and (self.instance.orden.cobro_bloqueado or self.instance.ciclo != self.instance.orden.ciclo):
            raise serializers.ValidationError(
                "No se puede modificar el Control de Calidad de una orden cerrada o de un ciclo histórico."
            )
        if orden and orden.cobro_bloqueado:
            raise serializers.ValidationError(
                "No se puede modificar el Control de Calidad de una orden lista para entrega o cerrada."
            )
        if self.instance is None and orden and orden.controles_calidad.filter(ciclo=orden.ciclo).exists():
            raise serializers.ValidationError(
                "Ya existe un Control de Calidad registrado para el ciclo actual de esta orden."
            )
        aprobado = attrs.get('aprobado')
        if aprobado and orden and not orden.registro_horas.filter(ciclo=orden.ciclo).exists():
            raise serializers.ValidationError(
                "No se puede aprobar el Control de Calidad sin que existan Horas Hombre registradas en la orden."
            )
        return attrs


class CierreCobroOTSerializer(serializers.ModelSerializer):
    """Snapshot inmutable de cobros cerrados por ciclo de atención."""
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)

    class Meta:
        model = CierreCobroOT
        fields = [
            'id', 'orden', 'ciclo', 'tipo', 'tipo_display', 'es_garantia',
            'costo_diagnostico', 'total_repuestos_neto', 'total_mano_obra_neto',
            'subtotal_neto', 'iva_19', 'total_a_pagar',
            'cantidad_repuestos', 'cantidad_horas', 'fecha_cierre',
        ]
        read_only_fields = fields


class OrdenTrabajoSerializer(serializers.ModelSerializer):
    codigo_ot = serializers.SerializerMethodField()
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    cliente_detalle = ClienteSerializer(source='cliente', read_only=True)
    vehiculo_detalle = VehiculoSerializer(source='vehiculo', read_only=True)
    mecanico_detalle = UserSimpleSerializer(source='mecanico_asignado', read_only=True)
    segundo_mecanico_detalle = UserSimpleSerializer(source='segundo_mecanico', read_only=True)
    creado_por_detalle = UserSimpleSerializer(source='creado_por', read_only=True)
    historial_estados = HistorialEstadoOTSerializer(many=True, read_only=True)
    repuestos_detalle = DetalleRepuestoSerializer(source='repuestos_actuales', many=True, read_only=True)
    registro_horas = RegistroHorasSerializer(source='horas_actuales', many=True, read_only=True)
    control_calidad = ControlCalidadSerializer(read_only=True)
    cierres_cobro = CierreCobroOTSerializer(many=True, read_only=True)
    total_repuestos_neto = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total_mano_obra_neto = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    cliente_notificado_para_entrega = serializers.BooleanField(read_only=True)
    cobro_bloqueado = serializers.BooleanField(read_only=True)
    cobro_parcial_vigente = serializers.BooleanField(read_only=True)
    subtotal_neto = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    iva_19 = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total_a_pagar = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrdenTrabajo
        fields = [
            'numero',
            'codigo_ot',
            'fecha_ingreso',
            'fecha_estimada_entrega',
            'estado',
            'estado_display',
            'ciclo',
            'cliente',
            'cliente_detalle',
            'vehiculo',
            'vehiculo_detalle',
            'creado_por',
            'creado_por_detalle',
            'mecanico_asignado',
            'mecanico_detalle',
            'segundo_mecanico',
            'segundo_mecanico_detalle',
            'costo_diagnostico',
            'reingresado_por_garantia',
            'presupuesto_aprobado',
            'cobro_parcial_pagado',
            'monto_cobro_parcial',
            'cobro_parcial_vigente',
            'cobro_bloqueado',
            'diagnostico',
            'trabajos_realizados',
            'repuestos_requeridos',
            'observaciones',
            'historial_estados',
            'cliente_notificado_para_entrega',
            'repuestos_detalle',
            'registro_horas',
            'control_calidad',
            'cierres_cobro',
            'total_repuestos_neto',
            'total_mano_obra_neto',
            'subtotal_neto',
            'iva_19',
            'total_a_pagar',
        ]
        read_only_fields = [
            'numero', 'fecha_ingreso', 'creado_por', 'ciclo',
            'cobro_parcial_pagado', 'monto_cobro_parcial',
        ]

    def get_codigo_ot(self, obj):
        return f"OT-{obj.numero:04d}"

    def validate_fecha_estimada_entrega(self, value):
        if value is not None:
            fecha_previa = self.instance.fecha_estimada_entrega if self.instance else None
            if value != fecha_previa and value < timezone.localdate():
                raise serializers.ValidationError(
                    "La fecha estimada de entrega no puede ser anterior a la fecha de hoy."
                )
        return value

    def validate(self, attrs):
        estado = attrs.get('estado')
        estado_actual = self.instance.estado if self.instance else OrdenTrabajo.Estado.INGRESADA
        if estado is not None and estado != estado_actual:
            raise serializers.ValidationError({'estado': 'Usa la acción de cambio de estado de la orden.'})

        if self.instance and self.instance.cobro_bloqueado:
            if 'costo_diagnostico' in attrs and attrs['costo_diagnostico'] != self.instance.costo_diagnostico:
                raise serializers.ValidationError({
                    'costo_diagnostico': 'No se puede modificar el costo de diagnóstico en una orden aprobada o cerrada.'
                })
            if 'reingresado_por_garantia' in attrs and attrs['reingresado_por_garantia'] != self.instance.reingresado_por_garantia:
                raise serializers.ValidationError({
                    'reingresado_por_garantia': 'Usa la acción de reingreso por garantía para reabrir una orden entregada.'
                })

        cliente = attrs.get('cliente') or (self.instance.cliente if self.instance else None)
        vehiculo = attrs.get('vehiculo') or (self.instance.vehiculo if self.instance else None)

        if self.instance is None and cliente and not cliente.activo:
            raise serializers.ValidationError({
                'cliente': f"El cliente {cliente} se encuentra deshabilitado. Habilítalo antes de crear una OT."
            })

        if self.instance is None and vehiculo and not vehiculo.activo:
            raise serializers.ValidationError({
                'vehiculo': f"El vehículo patente {vehiculo.patente} se encuentra deshabilitado. Habilítalo antes de crear una OT."
            })

        if cliente and vehiculo:
            if vehiculo.cliente_id != cliente.id:
                raise serializers.ValidationError({
                    'vehiculo': f"El vehículo patente {vehiculo.patente} pertenece a {vehiculo.cliente}, no al cliente seleccionado ({cliente})."
                })
        return attrs


class ConsultaPublicaOTSerializer(serializers.ModelSerializer):
    codigo_ot = serializers.SerializerMethodField()
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    patente = serializers.CharField(source='vehiculo.patente', read_only=True)
    marca = serializers.CharField(source='vehiculo.marca', read_only=True)
    modelo = serializers.CharField(source='vehiculo.modelo', read_only=True)
    anio = serializers.IntegerField(source='vehiculo.anio', read_only=True)
    cliente_nombre = serializers.CharField(source='cliente.nombre', read_only=True)
    mecanico_nombre = serializers.SerializerMethodField()
    historial_estados = HistorialEstadoOTSerializer(many=True, read_only=True)

    class Meta:
        model = OrdenTrabajo
        fields = [
            'numero',
            'codigo_ot',
            'estado',
            'estado_display',
            'patente',
            'marca',
            'modelo',
            'anio',
            'cliente_nombre',
            'mecanico_nombre',
            'fecha_ingreso',
            'fecha_estimada_entrega',
            'diagnostico',
            'historial_estados',
        ]

    def get_codigo_ot(self, obj):
        return f"OT-{obj.numero:04d}"

    def get_mecanico_nombre(self, obj):
        if obj.mecanico_asignado:
            return f"{obj.mecanico_asignado.first_name} {obj.mecanico_asignado.last_name}".strip() or obj.mecanico_asignado.username
        return "Por asignar"