from django.test import TestCase

from taller.models import Cliente, PerfilUsuario, Vehiculo
from test.backend.helpers import cliente_autenticado, crear_usuario_con_rol


class BusquedaNuevaOTTests(TestCase):
    """
    Pruebas de búsqueda paginada de clientes y vehículos para Nueva OT:
    - Búsqueda por RUT (con/sin puntos), nombre, apellido y nombre completo.
    - Distinción de homónimos y exclusión de inactivos.
    - Búsqueda de vehículos por cliente o primero por patente (con carga de cliente).
    - Paginación con ?page= y ?page_size=.
    - Verificación exacta de duplicados (?rut_exacto= y ?patente_exacta=).
    """

    def setUp(self):
        crear_usuario_con_rol('recep.busq', PerfilUsuario.Rol.RECEPCIONISTA)
        self.client, _ = cliente_autenticado('recep.busq')

        # Dos clientes homónimos activos para validar distinción por RUT
        self.homonimo1 = Cliente.objects.create(
            rut='12.345.678-5', nombre='Juan', apellido='Pérez', telefono='56911111111', activo=True
        )
        self.homonimo2 = Cliente.objects.create(
            rut='13.444.555-6', nombre='Juan', apellido='Pérez', telefono='56922222222', activo=True
        )
        self.cli_k = Cliente.objects.create(
            rut='14.876.543-K', nombre='Héctor', apellido='Monsalve', telefono='56933333333', activo=True
        )
        self.cli_kramm = Cliente.objects.create(
            rut='15.234.567-4', nombre='Valentina', apellido='Kramm', telefono='56944444444', activo=True
        )
        self.cli_inactivo = Cliente.objects.create(
            rut='18.432.109-2', nombre='Juan', apellido='Pérez', telefono='56955555555', activo=False
        )

        self.veh1 = Vehiculo.objects.create(
            patente='GHKL45', marca='Toyota', modelo='Hilux', anio=2022, kilometraje=50000,
            cliente=self.homonimo1, activo=True,
        )
        self.veh2 = Vehiculo.objects.create(
            patente='BBCC12', marca='Suzuki', modelo='Swift', anio=2021, kilometraje=40000,
            cliente=self.homonimo1, activo=True,
        )
        self.veh3 = Vehiculo.objects.create(
            patente='DDFF34', marca='Toyota', modelo='Yaris', anio=2023, kilometraje=10000,
            cliente=self.homonimo1, activo=True,
        )
        self.veh_inactivo = Vehiculo.objects.create(
            patente='OFF999', marca='Toyota', modelo='Corolla', anio=2020, kilometraje=80000,
            cliente=self.homonimo1, activo=False,
        )
        self.veh_dueno_inactivo = Vehiculo.objects.create(
            patente='INA123', marca='Nissan', modelo='Versa', anio=2021, kilometraje=60000,
            cliente=self.cli_inactivo, activo=True,
        )

    def test_busqueda_clientes_hominimos_rut_sin_puntos_y_paginacion(self):
        # Búsqueda por nombre completo devuelve ambos homónimos activos y excluye al inactivo
        res_hom = self.client.get('/api/clientes/?solo_activos=true&search=Juan%20P%C3%A9rez&page=1&page_size=10')
        self.assertEqual(res_hom.status_code, 200)
        self.assertEqual(res_hom.data['count'], 2)
        ruts = {c['rut'] for c in res_hom.data['results']}
        self.assertEqual(ruts, {'12.345.678-5', '13.444.555-6'})
        self.assertTrue(all(c['nombre_completo'] == 'Juan Pérez' for c in res_hom.data['results']))

        # Búsqueda por RUT sin puntos encuentra al cliente exacto
        res_rut = self.client.get('/api/clientes/?solo_activos=true&search=15234567&page=1&page_size=5')
        self.assertEqual(res_rut.status_code, 200)
        self.assertEqual(res_rut.data['count'], 1)
        self.assertEqual(res_rut.data['results'][0]['id'], self.cli_kramm.id)

        # Buscar un apellido con 'K' no debe traer falsos positivos de RUTs terminados en -K
        res_k = self.client.get('/api/clientes/?solo_activos=true&search=Kramm&page=1&page_size=5')
        self.assertEqual(res_k.status_code, 200)
        self.assertEqual([c['id'] for c in res_k.data['results']], [self.cli_kramm.id])

        # Paginación estricta (?page_size=2)
        res_p1 = self.client.get('/api/clientes/?solo_activos=true&page=1&page_size=2')
        self.assertEqual(res_p1.status_code, 200)
        self.assertEqual(res_p1.data['count'], 4)
        self.assertEqual(len(res_p1.data['results']), 2)
        self.assertIsNotNone(res_p1.data['next'])
        self.assertIsNone(res_p1.data['previous'])

        res_p2 = self.client.get('/api/clientes/?solo_activos=true&page=2&page_size=2')
        self.assertEqual(res_p2.status_code, 200)
        self.assertEqual(len(res_p2.data['results']), 2)
        self.assertIsNotNone(res_p2.data['previous'])

    def test_busqueda_vehiculos_por_cliente_y_primero_por_patente(self):
        # 1. Vehículos activos del cliente filtrados por marca/modelo con paginación
        res_cli_p1 = self.client.get(
            f'/api/vehiculos/?cliente={self.homonimo1.id}&solo_activos=true&page=1&page_size=2'
        )
        self.assertEqual(res_cli_p1.status_code, 200)
        self.assertEqual(res_cli_p1.data['count'], 3)  # excluye veh_inactivo
        self.assertEqual(len(res_cli_p1.data['results']), 2)
        self.assertIsNotNone(res_cli_p1.data['next'])

        res_marca_modelo = self.client.get(
            f'/api/vehiculos/?cliente={self.homonimo1.id}&solo_activos=true&search=Toyota%20Hilux&page=1&page_size=6'
        )
        self.assertEqual(res_marca_modelo.status_code, 200)
        self.assertEqual([v['patente'] for v in res_marca_modelo.data['results']], ['GHKL45'])

        # 2. Buscar primero por patente (con guion) sin cliente -> devuelve vehículo + cliente_detalle
        res_pat = self.client.get('/api/vehiculos/?solo_activos=true&cliente_activo=true&search=GHKL-45&page=1&page_size=6')
        self.assertEqual(res_pat.status_code, 200)
        self.assertEqual(res_pat.data['count'], 1)
        veh_data = res_pat.data['results'][0]
        self.assertEqual(veh_data['patente'], 'GHKL45')
        self.assertEqual(veh_data['cliente_detalle']['id'], self.homonimo1.id)
        self.assertEqual(veh_data['cliente_detalle']['rut'], '12.345.678-5')

        # 3. Vehículo activo de cliente deshabilitado NO aparece con cliente_activo=true
        res_dueno_off = self.client.get('/api/vehiculos/?solo_activos=true&cliente_activo=true&search=INA123')
        self.assertEqual(res_dueno_off.status_code, 200)
        self.assertEqual(res_dueno_off.data['count'], 0)

    def test_verificacion_exacta_duplicados_rut_y_patente(self):
        # RUT exacto encuentra incluso registros deshabilitados y tolera formato sin puntos
        res_rut_act = self.client.get('/api/clientes/?rut_exacto=12345678-5')
        self.assertEqual(res_rut_act.status_code, 200)
        self.assertEqual(res_rut_act.data['count'], 1)
        self.assertEqual(res_rut_act.data['results'][0]['id'], self.homonimo1.id)

        res_rut_off = self.client.get('/api/clientes/?rut_exacto=18.432.109-2')
        self.assertEqual(res_rut_off.status_code, 200)
        self.assertEqual(res_rut_off.data['count'], 1)
        self.assertFalse(res_rut_off.data['results'][0]['activo'])

        # Patente exacta encuentra activos e inactivos tolerando guiones/minúsculas
        res_pat_act = self.client.get('/api/vehiculos/?patente_exacta=ghkl-45')
        self.assertEqual(res_pat_act.status_code, 200)
        self.assertEqual(res_pat_act.data['count'], 1)
        self.assertEqual(res_pat_act.data['results'][0]['id'], self.veh1.id)

        res_pat_off = self.client.get('/api/vehiculos/?patente_exacta=off999')
        self.assertEqual(res_pat_off.status_code, 200)
        self.assertEqual(res_pat_off.data['count'], 1)
        self.assertFalse(res_pat_off.data['results'][0]['activo'])

    def test_backend_rechaza_rut_duplicado_con_o_sin_puntos_y_cuerpo_repetido(self):
        # Ya existe 12.345.678-5 -> intentar crear 12345678-5 debe rechazarse con 400
        res_dup_sin_puntos = self.client.post('/api/clientes/', {
            'rut': '12345678-5',
            'nombre': 'Duplicado',
            'apellido': 'SinPuntos',
            'telefono': '56999998888',
        }, format='json')
        self.assertEqual(res_dup_sin_puntos.status_code, 400)
        self.assertIn('rut', res_dup_sin_puntos.data)

        # Crear uno nuevo sin puntos debe normalizarse con puntos al guardarse y bloquear luego la versión con puntos
        res_nuevo = self.client.post('/api/clientes/', {
            'rut': '17123456-5',
            'nombre': 'Nuevo',
            'apellido': 'Normalizado',
            'telefono': '56988887777',
        }, format='json')
        self.assertEqual(res_nuevo.status_code, 201)
        self.assertEqual(res_nuevo.data['rut'], '17.123.456-5')

        res_dup_con_puntos = self.client.post('/api/clientes/', {
            'rut': '17.123.456-5',
            'nombre': 'Otro',
            'apellido': 'Duplicado',
            'telefono': '56977776666',
        }, format='json')
        self.assertEqual(res_dup_con_puntos.status_code, 400)
        self.assertIn('rut', res_dup_con_puntos.data)

        # RUT con dígitos repetidos (00.000.000-0, 11.111.111-1) -> 400
        for rut_invalido in ('00.000.000-0', '11.111.111-1'):
            res_rep = self.client.post('/api/clientes/', {
                'rut': rut_invalido,
                'nombre': 'Invalido',
                'apellido': 'Test',
                'telefono': '56966665555',
            }, format='json')
            self.assertEqual(res_rep.status_code, 400)
            self.assertIn('rut', res_rep.data)

        # También rechaza duplicado con/sin puntos en /api/usuarios/
        jefe_user = crear_usuario_con_rol('jefe.dup', PerfilUsuario.Rol.JEFE_TALLER)
        jefe_client, _ = cliente_autenticado(jefe_user.username)
        res_u1 = jefe_client.post('/api/usuarios/', {
            'username': 'usr.rut1',
            'first_name': 'Uno',
            'last_name': 'Test',
            'rut': '19.345.678-2',
            'rol': 'MECANICO',
            'tarifa_hora': 15000,
        }, format='json')
        self.assertEqual(res_u1.status_code, 201)
        res_u2 = jefe_client.post('/api/usuarios/', {
            'username': 'usr.rut2',
            'first_name': 'Dos',
            'last_name': 'Test',
            'rut': '19345678-2',
            'rol': 'MECANICO',
            'tarifa_hora': 15000,
        }, format='json')
        self.assertEqual(res_u2.status_code, 400)
        self.assertIn('rut', res_u2.data)
