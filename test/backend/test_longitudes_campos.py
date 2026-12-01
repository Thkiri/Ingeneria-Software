from django.test import TestCase

from taller.models import PerfilUsuario
from test.backend.helpers import cliente_autenticado, crear_usuario_con_rol


class LongitudesCamposTests(TestCase):
    """
    Valida que la API acepte valores en el máximo definido en Django
    y rechace (HTTP 400) cualquier campo con un carácter adicional (max + 1).
    """

    def setUp(self):
        crear_usuario_con_rol('jefe.longitudes', PerfilUsuario.Rol.JEFE_TALLER)
        self.client, _ = cliente_autenticado('jefe.longitudes')

    def test_longitudes_cliente_maximo_y_exceso(self):
        email_100 = f"{'a' * 60}@{'b' * 36}.cl"
        self.assertEqual(len(email_100), 100)

        # 1. Exactamente en el máximo permitido -> 201
        res_ok = self.client.post('/api/clientes/', {
            'rut': '12.345.678-5',       # 12 chars con puntos y guion
            'nombre': 'N' * 100,         # 100 chars
            'apellido': 'A' * 100,       # 100 chars
            'telefono': '9' * 15,        # 15 chars
            'email': email_100,          # 100 chars
        }, format='json')
        self.assertEqual(res_ok.status_code, 201)

        # 2. Exceso (+1 carácter) en cada campo -> 400
        base = {
            'rut': '13.444.555-6',
            'nombre': 'Juan',
            'apellido': 'Perez',
            'telefono': '912345678',
            'email': 'juan@correo.cl',
        }
        excesos = [
            ('rut', '13.444.555-60'),                     # 13 chars (>12)
            ('nombre', 'N' * 101),                        # 101 chars (>100)
            ('apellido', 'A' * 101),                      # 101 chars (>100)
            ('telefono', '9' * 16),                       # 16 dígitos (>15)
            ('telefono', '+' + '9' * 15),                 # 16 chars con '+' (>15)
            ('email', f"{'a' * 60}@{'b' * 37}.cl"),       # 101 chars (>100)
        ]
        for campo, valor_largo in excesos:
            payload = {**base, campo: valor_largo}
            res_bad = self.client.post('/api/clientes/', payload, format='json')
            self.assertEqual(res_bad.status_code, 400, f"Falló rechazo para cliente.{campo}")
            self.assertIn(campo, res_bad.data)

    def test_longitudes_vehiculo_maximo_y_exceso(self):
        res_c = self.client.post('/api/clientes/', {
            'rut': '12.345.678-5',
            'nombre': 'Mario',
            'apellido': 'Lopez',
            'telefono': '912345678',
        }, format='json')
        self.assertEqual(res_c.status_code, 201)
        c_id = res_c.data['id']

        # 1. Exactamente en el máximo permitido -> 201
        res_ok = self.client.post('/api/vehiculos/', {
            'patente': 'ABCD1234',       # 8 chars
            'marca': 'M' * 50,           # 50 chars
            'modelo': 'X' * 50,          # 50 chars
            'anio': 2023,
            'kilometraje': 12000,
            'cliente': c_id,
        }, format='json')
        self.assertEqual(res_ok.status_code, 201)

        # 2. Exceso (+1 carácter) en cada campo -> 400
        base = {
            'patente': 'WXYZ1234',
            'marca': 'Toyota',
            'modelo': 'Hilux',
            'anio': 2023,
            'kilometraje': 1000,
            'cliente': c_id,
        }
        for campo, valor_largo in [
            ('patente', 'ABCD12345'),   # 9 chars (>8)
            ('marca', 'M' * 51),        # 51 chars (>50)
            ('modelo', 'X' * 51),       # 51 chars (>50)
        ]:
            res_bad = self.client.post('/api/vehiculos/', {**base, campo: valor_largo}, format='json')
            self.assertEqual(res_bad.status_code, 400, f"Falló rechazo para vehiculo.{campo}")
            self.assertIn(campo, res_bad.data)

    def test_longitudes_usuario_repuesto_y_horas_maximo_y_exceso(self):
        # 1. Usuario en límite exacto -> 201
        res_u_ok = self.client.post('/api/usuarios/', {
            'username': 'u' * 150,
            'first_name': 'F' * 150,
            'last_name': 'L' * 150,
            'rut': '11.222.333-9',       # 12 chars
            'rol': 'MECANICO',
            'especialidad': 'E' * 100,
            'tarifa_hora': 16000,
            'password': 'p' * 128,
        }, format='json')
        self.assertEqual(res_u_ok.status_code, 201)
        u_id = res_u_ok.data['id']

        base_u = {
            'username': 'usr.valido',
            'first_name': 'Ana',
            'last_name': 'Diaz',
            'rut': '12.345.678-5',
            'rol': 'MECANICO',
            'especialidad': 'Motor',
            'tarifa_hora': 16000,
            'password': 'claveValida123',
        }
        for campo, valor_largo in [
            ('username', 'u' * 151),
            ('first_name', 'F' * 151),
            ('last_name', 'L' * 151),
            ('rut', '12.345.678-50'),
            ('especialidad', 'E' * 101),
            ('password', 'p' * 129),
        ]:
            res_bad = self.client.post('/api/usuarios/', {**base_u, campo: valor_largo}, format='json')
            self.assertEqual(res_bad.status_code, 400, f"Falló rechazo para usuario.{campo}")
            self.assertIn(campo, res_bad.data)

        # 2. Repuesto y Horas Hombre en OT en reparación
        res_c = self.client.post('/api/clientes/', {
            'rut': '12.345.678-5',
            'nombre': 'Cliente',
            'apellido': 'Prueba',
            'telefono': '987654321',
        }, format='json')
        res_v = self.client.post('/api/vehiculos/', {
            'patente': 'LIM2026',
            'marca': 'Kia',
            'modelo': 'Rio',
            'anio': 2022,
            'cliente': res_c.data['id'],
        }, format='json')
        res_ot = self.client.post('/api/ordenes/', {
            'cliente': res_c.data['id'],
            'vehiculo': res_v.data['id'],
            'mecanico_asignado': u_id,
            'diagnostico': 'Revisión general',
        }, format='json')
        ot_num = res_ot.data['numero']
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json')
        self.client.patch(f'/api/ordenes/{ot_num}/', {'presupuesto_aprobado': True}, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json')

        # Repuesto: 150 chars OK, 151 chars -> 400
        res_rep_ok = self.client.post('/api/repuestos/', {
            'orden': ot_num,
            'nombre_pieza': 'R' * 150,
            'cantidad': 1,
            'precio_unitario': 10000,
        }, format='json')
        self.assertEqual(res_rep_ok.status_code, 201)

        res_rep_bad = self.client.post('/api/repuestos/', {
            'orden': ot_num,
            'nombre_pieza': 'R' * 151,
            'cantidad': 1,
            'precio_unitario': 10000,
        }, format='json')
        self.assertEqual(res_rep_bad.status_code, 400)
        self.assertIn('nombre_pieza', res_rep_bad.data)

        # Horas Hombre: 200 chars OK, 201 chars -> 400
        res_h_ok = self.client.post('/api/horas/', {
            'orden': ot_num,
            'mecanico': u_id,
            'horas': 1,
            'tarifa': 16000,
            'descripcion': 'D' * 200,
        }, format='json')
        self.assertEqual(res_h_ok.status_code, 201)

        res_h_bad = self.client.post('/api/horas/', {
            'orden': ot_num,
            'mecanico': u_id,
            'horas': 1,
            'tarifa': 16000,
            'descripcion': 'D' * 201,
        }, format='json')
        self.assertEqual(res_h_bad.status_code, 400)
        self.assertIn('descripcion', res_h_bad.data)
