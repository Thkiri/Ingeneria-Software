from django.test import TestCase
from rest_framework.test import APIClient

from taller.models import (
    Cliente,
    DetalleRepuesto,
    OrdenTrabajo,
    PerfilUsuario,
    RegistroHoras,
    Vehiculo,
)
from test.backend.helpers import cliente_autenticado, crear_usuario_con_rol


def _extraer_lista(data):
    return data['results'] if isinstance(data, dict) and 'results' in data else data


class PermisosAPITests(TestCase):
    """
    Valida la matriz de autenticación y permisos por rol en toda la API:
    - Sin sesión -> 401 Unauthorized en operaciones internas.
    - Con rol sin permiso -> 403 Forbidden.
    - Con rol autorizado -> 200 / 201 / 204.
    - Flujo completo de Nueva OT autenticado y accesos públicos (login y seguimiento cliente).
    """

    def setUp(self):
        self.admin_user = crear_usuario_con_rol(
            'admin.perm', PerfilUsuario.Rol.ADMINISTRADOR, is_superuser=True
        )
        self.jefe_user = crear_usuario_con_rol('jefe.perm', PerfilUsuario.Rol.JEFE_TALLER)
        self.recep_user = crear_usuario_con_rol('recep.perm', PerfilUsuario.Rol.RECEPCIONISTA)
        self.mec1_user = crear_usuario_con_rol('mec1.perm', PerfilUsuario.Rol.MECANICO, tarifa_hora=15000)
        self.mec2_user = crear_usuario_con_rol('mec2.perm', PerfilUsuario.Rol.MECANICO, tarifa_hora=18000)
        self.sin_rol_user = crear_usuario_con_rol('sinrol.perm', None, crear_perfil=False)

        self.anon = APIClient()
        self.admin_client, _ = cliente_autenticado('admin.perm')
        self.jefe_client, _ = cliente_autenticado('jefe.perm')
        self.recep_client, _ = cliente_autenticado('recep.perm')
        self.mec1_client, _ = cliente_autenticado('mec1.perm')
        self.mec2_client, _ = cliente_autenticado('mec2.perm')

        self.sin_rol_client = APIClient()
        self.sin_rol_client.force_authenticate(user=self.sin_rol_user)

        self.cliente = Cliente.objects.create(
            rut='12.345.678-5',
            nombre='Marta',
            apellido='Riquelme',
            telefono='912345678',
            email='marta@correo.cl',
        )
        self.vehiculo1 = Vehiculo.objects.create(
            patente='PERM01',
            marca='Toyota',
            modelo='Corolla',
            anio=2022,
            kilometraje=30000,
            cliente=self.cliente,
        )
        self.vehiculo2 = Vehiculo.objects.create(
            patente='PERM02',
            marca='Nissan',
            modelo='Versa',
            anio=2021,
            kilometraje=45000,
            cliente=self.cliente,
        )
        self.ot_mec1 = OrdenTrabajo.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo1,
            creado_por=self.recep_user,
            mecanico_asignado=self.mec1_user,
            diagnostico='Revisión frenos',
        )
        self.ot_mec2 = OrdenTrabajo.objects.create(
            cliente=self.cliente,
            vehiculo=self.vehiculo2,
            creado_por=self.jefe_user,
            mecanico_asignado=self.mec2_user,
            diagnostico='Revisión motor',
        )

    def test_permisos_usuarios_tres_casos(self):
        """/api/usuarios/: solo Jefe de Taller y Administrador."""
        payload = {
            'username': 'nuevo.operario',
            'first_name': 'Nuevo',
            'last_name': 'Operario',
            'rol': 'MECANICO',
            'tarifa_hora': 15000,
        }
        # Sin sesión -> 401
        self.assertEqual(self.anon.get('/api/usuarios/').status_code, 401)
        self.assertEqual(self.anon.post('/api/usuarios/', payload, format='json').status_code, 401)
        self.assertEqual(self.anon.patch(f'/api/usuarios/{self.mec2_user.id}/', {'tarifa_hora': 19000}, format='json').status_code, 401)
        self.assertEqual(self.anon.delete(f'/api/usuarios/{self.mec2_user.id}/').status_code, 401)

        # Roles sin permiso (Recepcionista y Mecánico) -> 403
        for client_denegado in (self.recep_client, self.mec1_client):
            self.assertEqual(client_denegado.get('/api/usuarios/').status_code, 403)
            self.assertEqual(client_denegado.post('/api/usuarios/', payload, format='json').status_code, 403)
            self.assertEqual(client_denegado.patch(f'/api/usuarios/{self.mec2_user.id}/', {'tarifa_hora': 19000}, format='json').status_code, 403)
            self.assertEqual(client_denegado.delete(f'/api/usuarios/{self.mec2_user.id}/').status_code, 403)

        # Rol autorizado (Jefe de Taller) -> 200 / 201
        self.assertEqual(self.jefe_client.get('/api/usuarios/').status_code, 200)
        res_create = self.jefe_client.post('/api/usuarios/', payload, format='json')
        self.assertEqual(res_create.status_code, 201)
        nuevo_id = res_create.data['id']
        self.assertEqual(self.jefe_client.patch(f'/api/usuarios/{nuevo_id}/', {'tarifa_hora': 16500}, format='json').status_code, 200)
        self.assertEqual(self.jefe_client.delete(f'/api/usuarios/{nuevo_id}/').status_code, 200)

    def test_permisos_mecanicos_tres_casos(self):
        """/api/mecanicos/: cualquier personal interno autenticado con rol válido."""
        self.assertEqual(self.anon.get('/api/mecanicos/').status_code, 401)
        self.assertEqual(self.sin_rol_client.get('/api/mecanicos/').status_code, 403)
        for client_ok in (self.jefe_client, self.recep_client, self.mec1_client):
            self.assertEqual(client_ok.get('/api/mecanicos/').status_code, 200)

    def test_permisos_clientes_y_vehiculos_tres_casos(self):
        """/api/clientes/ y /api/vehiculos/: Recepcionista, Jefe y Admin; bloqueado para Mecánico y anónimo."""
        payload_cli = {
            'rut': '13.444.555-6',
            'nombre': 'Pedro',
            'apellido': 'Salas',
            'telefono': '922334455',
        }
        payload_veh = {
            'patente': 'VEH777',
            'marca': 'Suzuki',
            'modelo': 'Swift',
            'anio': 2023,
            'kilometraje': 5000,
            'cliente': self.cliente.id,
        }

        # Sin sesión -> 401
        self.assertEqual(self.anon.get('/api/clientes/').status_code, 401)
        self.assertEqual(self.anon.post('/api/clientes/', payload_cli, format='json').status_code, 401)
        self.assertEqual(self.anon.patch(f'/api/clientes/{self.cliente.id}/', {'telefono': '911111111'}, format='json').status_code, 401)
        self.assertEqual(self.anon.delete(f'/api/clientes/{self.cliente.id}/').status_code, 401)
        self.assertEqual(self.anon.get('/api/vehiculos/').status_code, 401)
        self.assertEqual(self.anon.post('/api/vehiculos/', payload_veh, format='json').status_code, 401)
        self.assertEqual(self.anon.patch(f'/api/vehiculos/{self.vehiculo1.id}/', {'kilometraje': 31000}, format='json').status_code, 401)
        self.assertEqual(self.anon.delete(f'/api/vehiculos/{self.vehiculo1.id}/').status_code, 401)

        # Rol sin permiso (Mecánico) -> 403
        self.assertEqual(self.mec1_client.get('/api/clientes/').status_code, 403)
        self.assertEqual(self.mec1_client.post('/api/clientes/', payload_cli, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.patch(f'/api/clientes/{self.cliente.id}/', {'telefono': '911111111'}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.delete(f'/api/clientes/{self.cliente.id}/').status_code, 403)
        self.assertEqual(self.mec1_client.get('/api/vehiculos/').status_code, 403)
        self.assertEqual(self.mec1_client.post('/api/vehiculos/', payload_veh, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.patch(f'/api/vehiculos/{self.vehiculo1.id}/', {'kilometraje': 31000}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.delete(f'/api/vehiculos/{self.vehiculo1.id}/').status_code, 403)

        # Roles autorizados (Recepcionista y Jefe) -> 200 / 201
        res_c = self.recep_client.post('/api/clientes/', payload_cli, format='json')
        self.assertEqual(res_c.status_code, 201)
        c_id = res_c.data['id']
        self.assertEqual(self.recep_client.patch(f'/api/clientes/{c_id}/', {'telefono': '933445566'}, format='json').status_code, 200)
        self.assertEqual(self.recep_client.delete(f'/api/clientes/{c_id}/').status_code, 200)
        self.assertEqual(self.jefe_client.patch(f'/api/clientes/{c_id}/', {'activo': True}, format='json').status_code, 200)

        res_v = self.recep_client.post('/api/vehiculos/', payload_veh, format='json')
        self.assertEqual(res_v.status_code, 201)
        v_id = res_v.data['id']
        self.assertEqual(self.recep_client.patch(f'/api/vehiculos/{v_id}/', {'kilometraje': 6500}, format='json').status_code, 200)
        self.assertEqual(self.jefe_client.delete(f'/api/vehiculos/{v_id}/').status_code, 200)

    def test_permisos_ordenes_lectura_creacion_edicion_y_borrado(self):
        """/api/ordenes/: visibilidad acotada para Mecánico, edición por campos según rol y DELETE solo Admin."""
        # 1. Listado y detalle
        self.assertEqual(self.anon.get('/api/ordenes/').status_code, 401)
        self.assertEqual(self.anon.get(f'/api/ordenes/{self.ot_mec1.numero}/').status_code, 401)

        lista_mec1 = _extraer_lista(self.mec1_client.get('/api/ordenes/').data)
        self.assertEqual([o['numero'] for o in lista_mec1], [self.ot_mec1.numero])
        self.assertEqual(self.mec1_client.get(f'/api/ordenes/{self.ot_mec1.numero}/').status_code, 200)
        self.assertEqual(self.mec1_client.get(f'/api/ordenes/{self.ot_mec2.numero}/').status_code, 403)

        self.assertEqual(len(_extraer_lista(self.recep_client.get('/api/ordenes/').data)), 2)
        self.assertEqual(len(_extraer_lista(self.jefe_client.get('/api/ordenes/').data)), 2)

        # 2. Creación de OT
        payload_ot = {
            'cliente': self.cliente.id,
            'vehiculo': self.vehiculo1.id,
            'diagnostico': 'Chequeo preventivo',
        }
        self.assertEqual(self.anon.post('/api/ordenes/', payload_ot, format='json').status_code, 401)
        self.assertEqual(self.mec1_client.post('/api/ordenes/', payload_ot, format='json').status_code, 403)
        res_ot_recep = self.recep_client.post('/api/ordenes/', payload_ot, format='json')
        self.assertEqual(res_ot_recep.status_code, 201)
        self.assertEqual(res_ot_recep.data['creado_por'], self.recep_user.id)

        # 3. Edición parcial (PATCH) con restricciones por campo y propiedad
        self.assertEqual(self.anon.patch(f'/api/ordenes/{self.ot_mec1.numero}/', {'diagnostico': 'x'}, format='json').status_code, 401)

        # Recepcionista: solo presupuesto_aprobado
        self.assertEqual(self.recep_client.patch(f'/api/ordenes/{self.ot_mec1.numero}/', {'diagnostico': 'Editado por recep'}, format='json').status_code, 403)
        self.assertEqual(self.recep_client.patch(f'/api/ordenes/{self.ot_mec1.numero}/', {'mecanico_asignado': self.mec2_user.id}, format='json').status_code, 403)
        self.assertEqual(self.recep_client.patch(f'/api/ordenes/{self.ot_mec1.numero}/', {'presupuesto_aprobado': True}, format='json').status_code, 200)

        # Mecánico: solo campos técnicos y solo en sus propias OTs
        self.assertEqual(self.mec1_client.patch(f'/api/ordenes/{self.ot_mec2.numero}/', {'diagnostico': 'OT ajena'}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.patch(f'/api/ordenes/{self.ot_mec1.numero}/', {'presupuesto_aprobado': False}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.patch(f'/api/ordenes/{self.ot_mec1.numero}/', {'mecanico_asignado': self.mec2_user.id}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.patch(f'/api/ordenes/{self.ot_mec1.numero}/', {'diagnostico': 'Pastillas gastadas', 'observaciones': 'Cambiar discos'}, format='json').status_code, 200)

        # Jefe de Taller: edición completa
        self.assertEqual(
            self.jefe_client.patch(
                f'/api/ordenes/{self.ot_mec1.numero}/',
                {'segundo_mecanico': self.mec2_user.id, 'diagnostico': 'Confirmado por jefe'},
                format='json',
            ).status_code,
            200,
        )

        # 4. Eliminación física de OT: solo Administrador
        ot_borrable = res_ot_recep.data['numero']
        self.assertEqual(self.anon.delete(f'/api/ordenes/{ot_borrable}/').status_code, 401)
        self.assertEqual(self.mec1_client.delete(f'/api/ordenes/{ot_borrable}/').status_code, 403)
        self.assertEqual(self.recep_client.delete(f'/api/ordenes/{ot_borrable}/').status_code, 403)
        self.assertEqual(self.jefe_client.delete(f'/api/ordenes/{ot_borrable}/').status_code, 403)
        self.assertEqual(self.admin_client.delete(f'/api/ordenes/{ot_borrable}/').status_code, 204)

    def test_permisos_transiciones_y_acciones_especiales_ot(self):
        """
        Prueba los tres casos (sin sesión, rol sin permiso, rol autorizado) en:
        - cambiar-estado (ING->DIA, DIA->ESP, ESP->REP, REP->CAL, CAL->LST, LST->ENT, ->CAN)
        - notificar-cliente
        - registrar-cobro-parcial
        - reingreso-garantia
        """
        ot = self.ot_mec1.numero

        # ING -> DIA: solo Jefe/Admin
        self.assertEqual(self.anon.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json').status_code, 401)
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json').status_code, 403)
        self.assertEqual(self.jefe_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json').status_code, 200)

        # Cancelar desde DIA: bloqueado para Recepcionista y Mecánico
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'CAN'}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'CAN'}, format='json').status_code, 403)

        # DIA -> ESP: Mecánico asignado permitido; Recepcionista y otro Mecánico bloqueados
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'ESP'}, format='json').status_code, 403)
        self.assertEqual(self.mec2_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'ESP'}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'ESP'}, format='json').status_code, 200)

        # Recepcionista aprueba presupuesto -> Mecánico asignado pasa ESP -> REP
        self.assertEqual(self.recep_client.patch(f'/api/ordenes/{ot}/', {'presupuesto_aprobado': True}, format='json').status_code, 200)
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json').status_code, 200)

        # registrar-cobro-parcial: sin sesión 401, Recepcionista/Mecánico 403, Jefe 200
        self.assertEqual(self.anon.post(f'/api/ordenes/{ot}/registrar-cobro-parcial/', {}, format='json').status_code, 401)
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/registrar-cobro-parcial/', {}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/registrar-cobro-parcial/', {}, format='json').status_code, 403)
        self.assertEqual(self.jefe_client.post(f'/api/ordenes/{ot}/registrar-cobro-parcial/', {}, format='json').status_code, 200)

        # Registrar hora hombre y avanzar REP -> CAL como Mecánico asignado
        res_h = self.mec1_client.post('/api/horas/', {
            'orden': ot,
            'mecanico': self.mec1_user.id,
            'horas': 1.5,
            'tarifa': 15000,
            'descripcion': 'Ajuste frenos',
        }, format='json')
        self.assertEqual(res_h.status_code, 201)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'CAL'}, format='json').status_code, 200)

        # Control de calidad y paso CAL -> LST: solo Jefe/Admin
        res_cc = self.jefe_client.post('/api/controles-calidad/', {
            'orden': ot,
            'aprobado': True,
            'observaciones': 'Todo OK',
        }, format='json')
        self.assertEqual(res_cc.status_code, 201)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'LST'}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json').status_code, 403)
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'LST'}, format='json').status_code, 403)
        self.assertEqual(self.jefe_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'LST'}, format='json').status_code, 200)

        # notificar-cliente: sin sesión 401, Mecánico 403, Recepcionista 200
        self.assertEqual(self.anon.post(f'/api/ordenes/{ot}/notificar-cliente/', {}, format='json').status_code, 401)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/notificar-cliente/', {}, format='json').status_code, 403)
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/notificar-cliente/', {}, format='json').status_code, 200)

        # LST -> ENT: sin sesión 401, Mecánico 403, Recepcionista 200
        self.assertEqual(self.anon.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'ENT'}, format='json').status_code, 401)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'ENT'}, format='json').status_code, 403)
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/cambiar-estado/', {'nuevo_estado': 'ENT'}, format='json').status_code, 200)

        # reingreso-garantia: sin sesión 401, Recepcionista/Mecánico 403, Jefe 200
        self.assertEqual(self.anon.post(f'/api/ordenes/{ot}/reingreso-garantia/', {}, format='json').status_code, 401)
        self.assertEqual(self.recep_client.post(f'/api/ordenes/{ot}/reingreso-garantia/', {}, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post(f'/api/ordenes/{ot}/reingreso-garantia/', {}, format='json').status_code, 403)
        self.assertEqual(self.jefe_client.post(f'/api/ordenes/{ot}/reingreso-garantia/', {}, format='json').status_code, 200)

        # Cancelación exclusiva del Jefe de Taller
        self.assertEqual(self.jefe_client.post(f'/api/ordenes/{self.ot_mec2.numero}/cambiar-estado/', {'nuevo_estado': 'CAN'}, format='json').status_code, 200)

    def test_permisos_repuestos_horas_y_control_calidad_tres_casos(self):
        """Valida /api/repuestos/, /api/horas/ y /api/controles-calidad/ en los 3 casos."""
        # Preparar ot_mec1 y ot_mec2 en REP
        for ot in (self.ot_mec1, self.ot_mec2):
            self.jefe_client.post(f'/api/ordenes/{ot.numero}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json')
            self.jefe_client.patch(f'/api/ordenes/{ot.numero}/', {'presupuesto_aprobado': True}, format='json')
            self.jefe_client.post(f'/api/ordenes/{ot.numero}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json')
            ot.refresh_from_db()

        # 1. Repuestos
        rep_payload_m1 = {
            'orden': self.ot_mec1.numero,
            'nombre_pieza': 'Filtro aceite',
            'cantidad': 1,
            'precio_unitario': 12000,
        }
        rep_payload_m2 = {
            'orden': self.ot_mec2.numero,
            'nombre_pieza': 'Bujía',
            'cantidad': 4,
            'precio_unitario': 5000,
        }
        self.assertEqual(self.anon.get('/api/repuestos/').status_code, 401)
        self.assertEqual(self.anon.post('/api/repuestos/', rep_payload_m1, format='json').status_code, 401)
        self.assertEqual(self.recep_client.get('/api/repuestos/').status_code, 403)
        self.assertEqual(self.recep_client.post('/api/repuestos/', rep_payload_m1, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post('/api/repuestos/', rep_payload_m2, format='json').status_code, 403)

        res_rep1 = self.mec1_client.post('/api/repuestos/', rep_payload_m1, format='json')
        self.assertEqual(res_rep1.status_code, 201)
        rep2 = DetalleRepuesto.objects.create(
            orden=self.ot_mec2, nombre_pieza='Correa', cantidad=1, precio_unitario=18000
        )
        self.assertEqual(self.mec1_client.delete(f'/api/repuestos/{rep2.id}/').status_code, 403)
        self.assertEqual(self.mec1_client.delete(f'/api/repuestos/{res_rep1.data["id"]}/').status_code, 204)

        # 2. Horas Hombre
        hora_m1 = {
            'orden': self.ot_mec1.numero,
            'mecanico': self.mec1_user.id,
            'horas': 2,
            'tarifa': 15000,
            'descripcion': 'Servicio propio',
        }
        hora_otro_mec = {
            'orden': self.ot_mec1.numero,
            'mecanico': self.mec2_user.id,
            'horas': 2,
            'tarifa': 18000,
            'descripcion': 'Intento suplantación',
        }
        hora_ot_ajena = {
            'orden': self.ot_mec2.numero,
            'mecanico': self.mec1_user.id,
            'horas': 1,
            'tarifa': 15000,
            'descripcion': 'OT ajena',
        }
        self.assertEqual(self.anon.get('/api/horas/').status_code, 401)
        self.assertEqual(self.anon.post('/api/horas/', hora_m1, format='json').status_code, 401)
        self.assertEqual(self.recep_client.get('/api/horas/').status_code, 403)
        self.assertEqual(self.recep_client.post('/api/horas/', hora_m1, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post('/api/horas/', hora_otro_mec, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.post('/api/horas/', hora_ot_ajena, format='json').status_code, 403)

        res_h1 = self.mec1_client.post('/api/horas/', hora_m1, format='json')
        self.assertEqual(res_h1.status_code, 201)
        hora_m2_obj = RegistroHoras.objects.create(
            orden=self.ot_mec2, mecanico=self.mec2_user, horas=1, tarifa=18000, descripcion='Otro mec'
        )
        self.assertEqual(self.mec1_client.delete(f'/api/horas/{hora_m2_obj.id}/').status_code, 403)

        # Jefe puede gestionar horas de cualquier mecánico
        res_h_jefe = self.jefe_client.post('/api/horas/', hora_otro_mec, format='json')
        self.assertEqual(res_h_jefe.status_code, 201)
        # Mecánico 1 no puede borrar las horas que pertenecen a Mecánico 2 aunque estén en su OT
        self.assertEqual(self.mec1_client.delete(f'/api/horas/{res_h_jefe.data["id"]}/').status_code, 403)
        self.assertEqual(self.jefe_client.delete(f'/api/horas/{res_h_jefe.data["id"]}/').status_code, 204)

        # 3. Control de Calidad: solo Jefe y Admin
        self.mec1_client.post(f'/api/ordenes/{self.ot_mec1.numero}/cambiar-estado/', {'nuevo_estado': 'CAL'}, format='json')
        cc_payload = {'orden': self.ot_mec1.numero, 'aprobado': True, 'observaciones': 'Certificado'}

        self.assertEqual(self.anon.get('/api/controles-calidad/').status_code, 401)
        self.assertEqual(self.anon.post('/api/controles-calidad/', cc_payload, format='json').status_code, 401)
        self.assertEqual(self.recep_client.get('/api/controles-calidad/').status_code, 403)
        self.assertEqual(self.recep_client.post('/api/controles-calidad/', cc_payload, format='json').status_code, 403)
        self.assertEqual(self.mec1_client.get('/api/controles-calidad/').status_code, 403)
        self.assertEqual(self.mec1_client.post('/api/controles-calidad/', cc_payload, format='json').status_code, 403)

        res_cc = self.jefe_client.post('/api/controles-calidad/', cc_payload, format='json')
        self.assertEqual(res_cc.status_code, 201)
        self.assertEqual(res_cc.data['jefe_taller'], self.jefe_user.id)
        self.assertEqual(self.jefe_client.get('/api/controles-calidad/').status_code, 200)

    def test_flujo_nueva_ot_y_seguimiento_publico_sin_sesion(self):
        """
        Criterio de cierre:
        - Repetir el flujo completo de Nueva OT autenticado (catálogos -> cliente -> vehículo -> OT).
        - Verificar que el seguimiento público (/api/consulta-publica/) y /api/login/ siguen
          funcionando sin sesión (incluso si se envía un token inválido/vencido).
        """
        # Flujo Nueva OT con Recepcionista autenticado
        self.assertEqual(self.recep_client.get('/api/mecanicos/').status_code, 200)
        self.assertEqual(self.recep_client.get('/api/clientes/?solo_activos=true').status_code, 200)
        self.assertEqual(self.recep_client.get('/api/vehiculos/?solo_activos=true').status_code, 200)

        res_cli = self.recep_client.post('/api/clientes/', {
            'rut': '15.444.555-2',
            'nombre': 'Camila',
            'apellido': 'Navarro',
            'telefono': '966778899',
            'email': 'camila@correo.cl',
        }, format='json')
        self.assertEqual(res_cli.status_code, 201)

        res_veh = self.recep_client.post('/api/vehiculos/', {
            'patente': 'PUB2026',
            'marca': 'Mazda',
            'modelo': 'CX-5',
            'anio': 2024,
            'kilometraje': 12000,
            'cliente': res_cli.data['id'],
        }, format='json')
        self.assertEqual(res_veh.status_code, 201)

        res_ot = self.recep_client.post('/api/ordenes/', {
            'cliente': res_cli.data['id'],
            'vehiculo': res_veh.data['id'],
            'mecanico_asignado': self.mec1_user.id,
            'diagnostico': 'Mantención 10.000 km',
            'estado': 'ING',
        }, format='json')
        self.assertEqual(res_ot.status_code, 201)
        ot_num = res_ot.data['numero']

        # Seguimiento público SIN sesión -> 200
        res_pub = self.anon.get('/api/consulta-publica/?rut=15.444.555-2&patente=PUB2026')
        self.assertEqual(res_pub.status_code, 200)
        self.assertEqual(res_pub.data['numero'], ot_num)
        self.assertEqual(res_pub.data['estado'], 'ING')
        self.assertEqual(res_pub.data['patente'], 'PUB2026')

        # Seguimiento público y login incluso con un header Authorization inválido/expirado -> 200
        client_token_viejo = APIClient()
        client_token_viejo.credentials(HTTP_AUTHORIZATION='Token token_expirado_o_invalido')
        self.assertEqual(
            client_token_viejo.get('/api/consulta-publica/?rut=15444555-2&patente=PUB2026').status_code,
            200,
        )
        res_login_pub = client_token_viejo.post(
            '/api/login/',
            {'username': 'recep.perm', 'password': 'claveTest2026'},
            format='json',
        )
        self.assertEqual(res_login_pub.status_code, 200)
        self.assertTrue(res_login_pub.data.get('token'))
