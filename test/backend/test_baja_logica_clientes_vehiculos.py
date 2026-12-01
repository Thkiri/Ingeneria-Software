from django.test import TestCase

from taller.models import PerfilUsuario
from test.backend.helpers import cliente_autenticado, crear_usuario_con_rol


def _extraer_lista(data):
    return data['results'] if isinstance(data, dict) and 'results' in data else data


class BajaLogicaClientesVehiculosTests(TestCase):
    """Pruebas de deshabilitación y reactivación de clientes y vehículos con historial."""

    def setUp(self):
        crear_usuario_con_rol('jefe.baja', PerfilUsuario.Rol.JEFE_TALLER)
        self.client, _ = cliente_autenticado('jefe.baja')

    def test_deshabilitar_y_reactivar_cliente_y_vehiculo_con_historial(self):
        """
        Deshabilitar un cliente y un vehículo con historial:
        - Desaparecen de los endpoints con ?solo_activos=true (selectores Nueva OT).
        - Siguen visibles en sus fichas (/api/clientes/, /api/vehiculos/) y órdenes históricas.
        - La API rechaza crear una OT nueva si el cliente o el vehículo está inactivo.
        - Al reactivarlos, vuelven a aparecer en ?solo_activos=true y permiten crear nuevas OTs.
        """
        res_c = self.client.post('/api/clientes/', {
            'rut': '15.444.555-2',
            'nombre': 'Elena',
            'apellido': 'Vidal',
            'telefono': '944556677',
            'email': 'elena@correo.cl',
        }, format='json')
        self.assertEqual(res_c.status_code, 201)
        c_id = res_c.data['id']

        res_v = self.client.post('/api/vehiculos/', {
            'patente': 'HIST26',
            'marca': 'Subaru',
            'modelo': 'XV',
            'anio': 2021,
            'kilometraje': 42000,
            'cliente': c_id,
        }, format='json')
        self.assertEqual(res_v.status_code, 201)
        v_id = res_v.data['id']

        res_ot = self.client.post('/api/ordenes/', {
            'cliente': c_id,
            'vehiculo': v_id,
            'diagnostico': 'Mantención 40.000 km',
        }, format='json')
        self.assertEqual(res_ot.status_code, 201)
        ot_num = res_ot.data['numero']

        # 1. Deshabilitar cliente
        res_c_off = self.client.delete(f'/api/clientes/{c_id}/')
        self.assertEqual(res_c_off.status_code, 200)
        self.assertFalse(res_c_off.data['activo'])

        activos_c = _extraer_lista(self.client.get('/api/clientes/?solo_activos=true').data)
        self.assertFalse(any(c['id'] == c_id for c in activos_c))
        todos_c = _extraer_lista(self.client.get('/api/clientes/').data)
        self.assertTrue(any(c['id'] == c_id and c['activo'] is False for c in todos_c))

        res_ot_hist = self.client.get(f'/api/ordenes/{ot_num}/')
        self.assertEqual(res_ot_hist.status_code, 200)
        self.assertEqual(res_ot_hist.data['cliente_detalle']['id'], c_id)
        self.assertEqual(res_ot_hist.data['vehiculo_detalle']['id'], v_id)

        # La API rechaza nueva OT con cliente inactivo
        res_ot_cli_inactivo = self.client.post('/api/ordenes/', {
            'cliente': c_id,
            'vehiculo': v_id,
            'diagnostico': 'Intento con cliente inactivo',
        }, format='json')
        self.assertEqual(res_ot_cli_inactivo.status_code, 400)
        self.assertIn('cliente', res_ot_cli_inactivo.data)

        # 2. Deshabilitar vehículo
        res_v_off = self.client.delete(f'/api/vehiculos/{v_id}/')
        self.assertEqual(res_v_off.status_code, 200)
        self.assertFalse(res_v_off.data['activo'])

        activos_v = _extraer_lista(self.client.get('/api/vehiculos/?solo_activos=true').data)
        self.assertFalse(any(v['id'] == v_id for v in activos_v))
        todos_v = _extraer_lista(self.client.get('/api/vehiculos/').data)
        self.assertTrue(any(v['id'] == v_id and v['activo'] is False for v in todos_v))

        res_ordenes = self.client.get('/api/ordenes/')
        self.assertEqual(res_ordenes.status_code, 200)
        self.assertTrue(any(
            o['numero'] == ot_num
            and o['cliente_detalle']['id'] == c_id
            and o['vehiculo_detalle']['id'] == v_id
            for o in _extraer_lista(res_ordenes.data)
        ))

        res_pub = self.client.get('/api/consulta-publica/?rut=15.444.555-2&patente=HIST26')
        self.assertEqual(res_pub.status_code, 200)
        self.assertEqual(res_pub.data['numero'], ot_num)

        # 3. Reactivar solo el cliente: aún rechaza nueva OT por vehículo inactivo
        res_c_on = self.client.patch(f'/api/clientes/{c_id}/', {'activo': True}, format='json')
        self.assertEqual(res_c_on.status_code, 200)
        self.assertTrue(res_c_on.data['activo'])

        activos_c_despues = _extraer_lista(self.client.get('/api/clientes/?solo_activos=true').data)
        self.assertTrue(any(c['id'] == c_id for c in activos_c_despues))

        res_ot_veh_inactivo = self.client.post('/api/ordenes/', {
            'cliente': c_id,
            'vehiculo': v_id,
            'diagnostico': 'Intento con vehículo inactivo',
        }, format='json')
        self.assertEqual(res_ot_veh_inactivo.status_code, 400)
        self.assertIn('vehiculo', res_ot_veh_inactivo.data)

        # 4. Reactivar el vehículo: vuelve a aparecer y permite nueva OT
        res_v_on = self.client.patch(f'/api/vehiculos/{v_id}/', {'activo': True}, format='json')
        self.assertEqual(res_v_on.status_code, 200)
        self.assertTrue(res_v_on.data['activo'])

        activos_v_despues = _extraer_lista(self.client.get('/api/vehiculos/?solo_activos=true').data)
        self.assertTrue(any(v['id'] == v_id for v in activos_v_despues))

        res_ot_nueva = self.client.post('/api/ordenes/', {
            'cliente': c_id,
            'vehiculo': v_id,
            'diagnostico': 'Reingreso tras reactivación',
        }, format='json')
        self.assertEqual(res_ot_nueva.status_code, 201)
