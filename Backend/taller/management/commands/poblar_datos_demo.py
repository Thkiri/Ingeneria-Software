from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.authtoken.models import Token

from taller.models import (
    CierreCobroOT,
    Cliente,
    ControlCalidad,
    DetalleRepuesto,
    HistorialEstadoOT,
    OrdenTrabajo,
    PerfilUsuario,
    RegistroHoras,
    Vehiculo,
)


class Command(BaseCommand):
    help = "Limpia la base de datos y carga datos de demostración 100% válidos (RUT Módulo 11, teléfonos, patentes y 12 OTs)."

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Eliminar datos actuales en orden seguro por llaves PROTECT/FK
        CierreCobroOT.objects.all().delete()
        ControlCalidad.objects.all().delete()
        RegistroHoras.objects.all().delete()
        DetalleRepuesto.objects.all().delete()
        HistorialEstadoOT.objects.all().delete()
        OrdenTrabajo.objects.all().delete()
        Vehiculo.objects.all().delete()
        Cliente.objects.all().delete()
        Token.objects.all().delete()
        PerfilUsuario.objects.all().delete()
        User.objects.all().delete()

        # Reiniciar secuencias autoincrementales en SQLite para numeración limpia (OT-0001..OT-0012)
        if connection.vendor == 'sqlite':
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM sqlite_sequence;")

        # 2. Usuarios y Perfiles (mismos nombres, RUTs Módulo 11 válidos)
        admin = User.objects.create_superuser(
            username='admin',
            email='admin@tecnimotor.cl',
            password='admin123',
            first_name='Admin',
            last_name='Sistema',
        )

        claudio = User.objects.create_user(
            username='claudio.munoz',
            email='claudio.munoz@tecnimotor.cl',
            password='jefe123',
            first_name='Claudio',
            last_name='Muñoz',
        )
        PerfilUsuario.objects.create(
            usuario=claudio,
            rut='13.456.789-9',
            rol=PerfilUsuario.Rol.JEFE_TALLER,
            especialidad='Jefatura y Control de Calidad',
            tarifa_hora=Decimal('0.00'),
        )

        carolina = User.objects.create_user(
            username='carolina.perez',
            email='carolina.perez@tecnimotor.cl',
            password='recepcion123',
            first_name='Carolina',
            last_name='Pérez',
        )
        PerfilUsuario.objects.create(
            usuario=carolina,
            rut='16.789.123-3',
            rol=PerfilUsuario.Rol.RECEPCIONISTA,
            especialidad='Atención Clientes y Recepción',
            tarifa_hora=Decimal('0.00'),
        )

        diego = User.objects.create_user(
            username='diego.soto',
            email='diego.soto@tecnimotor.cl',
            password='mecanico123',
            first_name='Diego',
            last_name='Soto',
        )
        PerfilUsuario.objects.create(
            usuario=diego,
            rut='17.654.321-3',
            rol=PerfilUsuario.Rol.MECANICO,
            especialidad='Frenos, Suspensión y Tren Delantero',
            tarifa_hora=Decimal('15000.00'),
        )

        felipe = User.objects.create_user(
            username='felipe.vargas',
            email='felipe.vargas@tecnimotor.cl',
            password='mecanico123',
            first_name='Felipe',
            last_name='Vargas',
        )
        PerfilUsuario.objects.create(
            usuario=felipe,
            rut='15.987.654-3',
            rol=PerfilUsuario.Rol.MECANICO,
            especialidad='Ajuste de Motor y Transmisión',
            tarifa_hora=Decimal('18000.00'),
        )

        for perfil in PerfilUsuario.objects.all():
            perfil.full_clean()

        # 3. Clientes (mismos nombres, RUTs Módulo 11 y teléfonos numéricos 100% válidos)
        clientes_data = [
            ('17.123.456-5', 'Sebastián', 'Alarcón', '56971122334', 'salarcon@osornoauto.cl', True),
            ('12.345.678-5', 'María', 'González', '56982345678', 'maria.gonzalez@gmail.com', True),
            ('14.876.543-K', 'Héctor', 'Monsalve', '56973456789', '', True),
            ('18.432.109-2', 'Camila', 'Oyarzún', '56964567890', 'coyarzun@surlogistica.cl', True),
            ('11.223.344-K', 'Patricio', 'Schilling', '56955678901', 'pschilling@lecheriasur.cl', True),
            ('15.234.567-4', 'Roberto', 'Garrido', '56991234567', 'rgarrido@agricolaosorno.cl', True),
            ('16.543.210-K', 'Valentina', 'Kramm', '56946789012', 'vkramm@surmedica.cl', True),
            ('13.987.654-7', 'Rodrigo', 'Fuentes', '56962233445', 'rfuentes@transportessur.cl', True),
            ('19.345.678-2', 'Juan', 'Morales', '56978745230', '', True),
        ]
        clientes = {}
        for rut, nombre, apellido, telefono, email, activo in clientes_data:
            cli = Cliente(
                rut=rut,
                nombre=nombre,
                apellido=apellido,
                telefono=telefono,
                email=email,
                activo=activo,
            )
            cli.full_clean()
            cli.save()
            clientes[nombre] = cli

        # 4. Vehículos (mismos modelos y patentes válidas)
        vehiculos_data = [
            ('PLKM77', 'Subaru', 'XV 2.0', 2022, 42000, clientes['Sebastián']),
            ('BBCC12', 'Suzuki', 'Swift 1.2', 2021, 58400, clientes['María']),
            ('PPRT88', 'Mitsubishi', 'L200 Katana', 2020, 94500, clientes['Héctor']),
            ('KLMN34', 'Nissan', 'NP300 Navara', 2023, 31200, clientes['Camila']),
            ('XYZW90', 'Ford', 'Ranger XLT', 2019, 118000, clientes['Patricio']),
            ('GHKL45', 'Toyota', 'Hilux 2.8', 2022, 65000, clientes['Roberto']),
            ('RTYU56', 'Chevrolet', 'D-Max 2.5', 2022, 51300, clientes['Valentina']),
            ('JHTR21', 'Kia', 'Frontier 2.5', 2021, 88900, clientes['Rodrigo']),
            ('STUV34', 'Toyota', 'RAV4 2.0', 2024, 28500, clientes['Camila']),
            ('WXYZ45', 'Hyundai', 'Tucson 2.0', 2021, 54200, clientes['Juan']),
        ]
        vehiculos = {}
        for patente, marca, modelo, anio, km, cli in vehiculos_data:
            veh = Vehiculo(
                patente=patente,
                marca=marca,
                modelo=modelo,
                anio=anio,
                kilometraje=km,
                cliente=cli,
                activo=True,
            )
            veh.full_clean()
            veh.save()
            vehiculos[patente] = veh

        # 5. 12 Órdenes de Trabajo con fechas distribuidas (Hoy, Esta semana, Semana anterior, Mes anterior)
        hoy = timezone.localdate()
        lunes_semana = hoy - timedelta(days=hoy.weekday())
        semana_anterior = lunes_semana - timedelta(days=5)
        mes_anterior = hoy - timedelta(days=20)

        def fijar_fecha_ingreso(ot, fecha):
            OrdenTrabajo.objects.filter(pk=ot.pk).update(fecha_ingreso=fecha)
            ot.refresh_from_db()

        def notificar_retiro(ot, usuario):
            HistorialEstadoOT.objects.create(
                orden=ot,
                estado_anterior=OrdenTrabajo.Estado.LISTA,
                estado_nuevo=OrdenTrabajo.Estado.LISTA,
                usuario=usuario,
                observacion=f"{HistorialEstadoOT.PREFIJO_AVISO_RETIRO}: vehículo listo para retiro.",
            )

        # OT-0001: ING (Hoy)
        ot1 = OrdenTrabajo.objects.create(
            cliente=clientes['Sebastián'],
            vehiculo=vehiculos['PLKM77'],
            creado_por=carolina,
            fecha_estimada_entrega=hoy + timedelta(days=3),
            diagnostico='Vibración en volante al frenar en carretera.',
            observaciones='Cliente solicita revisión general de frenos y alineación.',
        )
        fijar_fecha_ingreso(ot1, hoy)

        # OT-0002: DIA (Hoy) — Demo Consulta Pública #4 (María González / BBCC12)
        ot2 = OrdenTrabajo.objects.create(
            cliente=clientes['María'],
            vehiculo=vehiculos['BBCC12'],
            creado_por=carolina,
            mecanico_asignado=diego,
            fecha_estimada_entrega=hoy + timedelta(days=2),
            diagnostico='Desgaste severo en pastillas de freno delanteras y discos rayados.',
            observaciones='Presupuesto enviado, pendiente de confirmación del cliente.',
        )
        ot2.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Diego Soto para diagnóstico')
        DetalleRepuesto.objects.create(orden=ot2, nombre_pieza='Juego de pastillas delanteras', cantidad=1, precio_unitario=Decimal('32000.00'))
        fijar_fecha_ingreso(ot2, hoy)

        # OT-0003: ESP (Hoy)
        ot3 = OrdenTrabajo.objects.create(
            cliente=clientes['Héctor'],
            vehiculo=vehiculos['PPRT88'],
            creado_por=carolina,
            mecanico_asignado=felipe,
            fecha_estimada_entrega=hoy + timedelta(days=4),
            diagnostico='Embrague patina en tercera y cuarta marcha.',
            observaciones='Repuesto solicitado a proveedor regional.',
        )
        ot3.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Felipe Vargas')
        DetalleRepuesto.objects.create(orden=ot3, nombre_pieza='Kit de embrague completo L200', cantidad=1, precio_unitario=Decimal('145000.00'))
        ot3.presupuesto_aprobado = True
        ot3.save(update_fields=['presupuesto_aprobado'])
        ot3.registrar_cambio_estado(OrdenTrabajo.Estado.ESPERA_REPUESTOS, usuario=felipe, observacion='Presupuesto aprobado, esperando kit de embrague')
        fijar_fecha_ingreso(ot3, hoy)

        # OT-0004: REP (Hoy) — Demo Consulta Pública #2 (Camila Oyarzún / KLMN34)
        ot4 = OrdenTrabajo.objects.create(
            cliente=clientes['Camila'],
            vehiculo=vehiculos['KLMN34'],
            creado_por=claudio,
            mecanico_asignado=felipe,
            segundo_mecanico=diego,
            fecha_estimada_entrega=hoy + timedelta(days=1),
            diagnostico='Mantención mayor y cambio preventivo de kit de distribución.',
            observaciones='Vehículo de flota comercial, prioridad media.',
        )
        ot4.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Felipe Vargas con apoyo de Diego Soto')
        DetalleRepuesto.objects.create(orden=ot4, nombre_pieza='Kit de distribución NP300', cantidad=1, precio_unitario=Decimal('85000.00'))
        DetalleRepuesto.objects.create(orden=ot4, nombre_pieza='Aceite sintético 5W-30 (6L)', cantidad=1, precio_unitario=Decimal('36000.00'))
        ot4.presupuesto_aprobado = True
        ot4.save(update_fields=['presupuesto_aprobado'])
        ot4.registrar_cambio_estado(OrdenTrabajo.Estado.EN_REPARACION, usuario=claudio, observacion='Presupuesto aprobado por cliente')
        RegistroHoras.objects.create(
            orden=ot4,
            mecanico=felipe,
            horas=Decimal('2.50'),
            tarifa=Decimal('18000.00'),
            descripcion='Desmontaje y cambio de kit de distribución',
        )
        fijar_fecha_ingreso(ot4, hoy)

        # OT-0005: CAL (Esta semana) — Demo Consulta Pública #3 (Patricio Schilling / XYZW90)
        ot5 = OrdenTrabajo.objects.create(
            cliente=clientes['Patricio'],
            vehiculo=vehiculos['XYZW90'],
            creado_por=carolina,
            mecanico_asignado=diego,
            fecha_estimada_entrega=hoy + timedelta(days=1),
            diagnostico='Amortiguadores traseros vencidos con fuga de aceite.',
            observaciones='Listo para prueba de ruta y validación de calidad.',
        )
        ot5.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Diego Soto')
        DetalleRepuesto.objects.create(orden=ot5, nombre_pieza='Amortiguador trasero reforzado', cantidad=2, precio_unitario=Decimal('48000.00'))
        ot5.presupuesto_aprobado = True
        ot5.save(update_fields=['presupuesto_aprobado'])
        ot5.registrar_cambio_estado(OrdenTrabajo.Estado.EN_REPARACION, usuario=carolina, observacion='Cliente aprobó presupuesto por llamada')
        RegistroHoras.objects.create(
            orden=ot5,
            mecanico=diego,
            horas=Decimal('3.00'),
            tarifa=Decimal('15000.00'),
            descripcion='Reemplazo de amortiguadores traseros y reapriete',
        )
        ot5.registrar_cambio_estado(OrdenTrabajo.Estado.CONTROL_CALIDAD, usuario=diego, observacion='Trabajo terminado, enviado a Control de Calidad')
        fijar_fecha_ingreso(ot5, lunes_semana)

        # OT-0006: LST (Esta semana) — Demo Consulta Pública #1 (Roberto Garrido / GHKL45)
        ot6 = OrdenTrabajo.objects.create(
            cliente=clientes['Roberto'],
            vehiculo=vehiculos['GHKL45'],
            creado_por=carolina,
            mecanico_asignado=felipe,
            fecha_estimada_entrega=hoy,
            diagnostico='Mantención de 60.000 km y cambio de filtros de combustible.',
            observaciones='Calidad aprobada, pendiente llamada telefónica de retiro.',
        )
        ot6.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Felipe Vargas')
        DetalleRepuesto.objects.create(orden=ot6, nombre_pieza='Filtro de combustible diésel original', cantidad=1, precio_unitario=Decimal('24000.00'))
        DetalleRepuesto.objects.create(orden=ot6, nombre_pieza='Aceite 5W-30 sintético + filtro aceite', cantidad=1, precio_unitario=Decimal('42000.00'))
        ot6.presupuesto_aprobado = True
        ot6.save(update_fields=['presupuesto_aprobado'])
        ot6.registrar_cambio_estado(OrdenTrabajo.Estado.EN_REPARACION, usuario=carolina, observacion='Presupuesto aprobado por correo')
        RegistroHoras.objects.create(
            orden=ot6,
            mecanico=felipe,
            horas=Decimal('2.00'),
            tarifa=Decimal('18000.00'),
            descripcion='Mantención preventiva 60.000 km',
        )
        ot6.registrar_cambio_estado(OrdenTrabajo.Estado.CONTROL_CALIDAD, usuario=felipe, observacion='Mantención completada')
        ControlCalidad.objects.create(
            orden=ot6,
            jefe_taller=claudio,
            aprobado=True,
            observaciones='Niveles verificados, escáner sin códigos de falla.',
        )
        ot6.registrar_cambio_estado(OrdenTrabajo.Estado.LISTA, usuario=claudio, observacion='Control de Calidad aprobado')
        fijar_fecha_ingreso(ot6, lunes_semana)

        # OT-0007: ENT (Semana anterior)
        ot7 = OrdenTrabajo.objects.create(
            cliente=clientes['Valentina'],
            vehiculo=vehiculos['RTYU56'],
            creado_por=carolina,
            mecanico_asignado=diego,
            fecha_estimada_entrega=semana_anterior + timedelta(days=2),
            diagnostico='Cambio de discos y pastillas delanteras + purga de líquido.',
            observaciones='Entregada conforme al propietario.',
        )
        ot7.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Diego Soto')
        DetalleRepuesto.objects.create(orden=ot7, nombre_pieza='Discos de freno ventilados', cantidad=2, precio_unitario=Decimal('35000.00'))
        DetalleRepuesto.objects.create(orden=ot7, nombre_pieza='Líquido de frenos DOT 4', cantidad=1, precio_unitario=Decimal('12000.00'))
        ot7.presupuesto_aprobado = True
        ot7.save(update_fields=['presupuesto_aprobado'])
        ot7.registrar_cambio_estado(OrdenTrabajo.Estado.EN_REPARACION, usuario=carolina, observacion='Presupuesto aprobado')
        RegistroHoras.objects.create(
            orden=ot7,
            mecanico=diego,
            horas=Decimal('2.00'),
            tarifa=Decimal('15000.00'),
            descripcion='Instalación de discos y purga de sistema de frenos',
        )
        ot7.registrar_cambio_estado(OrdenTrabajo.Estado.CONTROL_CALIDAD, usuario=diego, observacion='Enviado a inspección final')
        ControlCalidad.objects.create(
            orden=ot7,
            jefe_taller=claudio,
            aprobado=True,
            observaciones='Frenado parejo en prueba de ruta.',
        )
        ot7.registrar_cambio_estado(OrdenTrabajo.Estado.LISTA, usuario=claudio, observacion='Lista para retiro')
        notificar_retiro(ot7, carolina)
        ot7.registrar_cambio_estado(OrdenTrabajo.Estado.ENTREGADA, usuario=carolina, observacion='Vehículo entregado en Recepción')
        fijar_fecha_ingreso(ot7, semana_anterior)

        # OT-0008: CAN (Semana anterior — rechazo de presupuesto, cobro diagnóstico $15.000)
        ot8 = OrdenTrabajo.objects.create(
            cliente=clientes['Rodrigo'],
            vehiculo=vehiculos['JHTR21'],
            creado_por=carolina,
            mecanico_asignado=diego,
            fecha_estimada_entrega=semana_anterior + timedelta(days=3),
            diagnostico='Fuga en bomba inyectora requiere reemplazo completo.',
            observaciones='Cliente rechaza presupuesto y retira vehículo tras diagnóstico.',
        )
        ot8.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Diego Soto')
        ot8.presupuesto_aprobado = False
        ot8.save(update_fields=['presupuesto_aprobado'])
        ot8.registrar_cambio_estado(
            OrdenTrabajo.Estado.CANCELADA,
            usuario=claudio,
            observacion='Presupuesto rechazado por el cliente; se cobra diagnóstico inicial',
        )
        fijar_fecha_ingreso(ot8, semana_anterior)

        # OT-0009: REP (Semana anterior — vehículo WXYZ45 de Juan Morales)
        ot9 = OrdenTrabajo.objects.create(
            cliente=clientes['Juan'],
            vehiculo=vehiculos['WXYZ45'],
            creado_por=carolina,
            mecanico_asignado=diego,
            fecha_estimada_entrega=hoy + timedelta(days=2),
            diagnostico='Mantenimiento preventivo y cambio de correa de accesorios.',
            observaciones='En ejecución de trabajos programados.',
        )
        ot9.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Diego Soto')
        DetalleRepuesto.objects.create(orden=ot9, nombre_pieza='Correa de accesorios multipista', cantidad=1, precio_unitario=Decimal('19500.00'))
        ot9.presupuesto_aprobado = True
        ot9.save(update_fields=['presupuesto_aprobado'])
        ot9.registrar_cambio_estado(OrdenTrabajo.Estado.ESPERA_REPUESTOS, usuario=diego, observacion='Esperando correa de accesorios')
        ot9.registrar_cambio_estado(OrdenTrabajo.Estado.EN_REPARACION, usuario=diego, observacion='Repuesto recibido, iniciando instalación')
        fijar_fecha_ingreso(ot9, semana_anterior + timedelta(days=1))

        # OT-0010: LST (Semana anterior)
        ot10 = OrdenTrabajo.objects.create(
            cliente=clientes['Valentina'],
            vehiculo=vehiculos['RTYU56'],
            creado_por=claudio,
            mecanico_asignado=diego,
            fecha_estimada_entrega=hoy + timedelta(days=2),
            diagnostico='Mantenimiento preventivo de sistema eléctrico y batería.',
            observaciones='Lista para coordinación de retiro con cliente.',
        )
        ot10.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Diego Soto')
        ot10.presupuesto_aprobado = True
        ot10.save(update_fields=['presupuesto_aprobado'])
        ot10.registrar_cambio_estado(OrdenTrabajo.Estado.EN_REPARACION, usuario=claudio, observacion='Presupuesto aprobado')
        RegistroHoras.objects.create(
            orden=ot10,
            mecanico=diego,
            horas=Decimal('1.00'),
            tarifa=Decimal('15000.00'),
            descripcion='Mantenimiento eléctrico y diagnóstico de alternador',
        )
        ot10.registrar_cambio_estado(OrdenTrabajo.Estado.CONTROL_CALIDAD, usuario=diego, observacion='Enviado a control de calidad')
        ControlCalidad.objects.create(
            orden=ot10,
            jefe_taller=claudio,
            aprobado=True,
            observaciones='Control de calidad aprobado satisfactoriamente.',
        )
        ot10.registrar_cambio_estado(OrdenTrabajo.Estado.LISTA, usuario=claudio, observacion='Control de Calidad aprobado')
        fijar_fecha_ingreso(ot10, semana_anterior + timedelta(days=2))

        # OT-0011: ENT (Mes anterior — STUV34 de Camila Oyarzún)
        ot11 = OrdenTrabajo.objects.create(
            cliente=clientes['Camila'],
            vehiculo=vehiculos['STUV34'],
            creado_por=carolina,
            mecanico_asignado=felipe,
            fecha_estimada_entrega=mes_anterior + timedelta(days=2),
            diagnostico='Revisión y cambio de pastillas de freno traseras.',
            observaciones='Atención completada y entregada sin novedades.',
        )
        ot11.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Felipe Vargas')
        DetalleRepuesto.objects.create(orden=ot11, nombre_pieza='Pastillas de freno traseras RAV4', cantidad=1, precio_unitario=Decimal('28000.00'))
        ot11.presupuesto_aprobado = True
        ot11.save(update_fields=['presupuesto_aprobado'])
        ot11.registrar_cambio_estado(OrdenTrabajo.Estado.EN_REPARACION, usuario=carolina, observacion='Presupuesto aprobado por cliente')
        RegistroHoras.objects.create(
            orden=ot11,
            mecanico=felipe,
            horas=Decimal('1.00'),
            tarifa=Decimal('18000.00'),
            descripcion='Reemplazo de pastillas de freno traseras',
        )
        ot11.registrar_cambio_estado(OrdenTrabajo.Estado.CONTROL_CALIDAD, usuario=felipe, observacion='Frenos instalados y probados')
        ControlCalidad.objects.create(
            orden=ot11,
            jefe_taller=claudio,
            aprobado=True,
            observaciones='Prueba de frenado aprobada conforme.',
        )
        ot11.registrar_cambio_estado(OrdenTrabajo.Estado.LISTA, usuario=claudio, observacion='Control de Calidad aprobado')
        notificar_retiro(ot11, carolina)
        ot11.registrar_cambio_estado(OrdenTrabajo.Estado.ENTREGADA, usuario=carolina, observacion='Vehículo entregado al cliente en Recepción')
        fijar_fecha_ingreso(ot11, mes_anterior)

        # OT-0012: CAN (Mes anterior — cancelada en diagnóstico)
        ot12 = OrdenTrabajo.objects.create(
            cliente=clientes['Sebastián'],
            vehiculo=vehiculos['PLKM77'],
            creado_por=carolina,
            mecanico_asignado=felipe,
            fecha_estimada_entrega=mes_anterior + timedelta(days=3),
            diagnostico='Evaluación preventiva de tren delantero y bujes de bandeja.',
            observaciones='Cliente decide posponer la reparación para el próximo mes.',
        )
        ot12.registrar_cambio_estado(OrdenTrabajo.Estado.EN_DIAGNOSTICO, usuario=claudio, observacion='Asignado a Felipe Vargas')
        ot12.presupuesto_aprobado = False
        ot12.save(update_fields=['presupuesto_aprobado'])
        ot12.registrar_cambio_estado(OrdenTrabajo.Estado.CANCELADA, usuario=claudio, observacion='Orden cancelada por el Jefe de Taller')
        fijar_fecha_ingreso(ot12, mes_anterior + timedelta(days=2))

        self.stdout.write(self.style.SUCCESS(
            f"Base regenerada exitosamente: {User.objects.count()} usuarios ({admin.username} + 4 personal), "
            f"{Cliente.objects.count()} clientes, {Vehiculo.objects.count()} vehículos y {OrdenTrabajo.objects.count()} OTs."
        ))
