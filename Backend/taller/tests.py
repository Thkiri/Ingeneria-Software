from datetime import date, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import TestCase
from rest_framework.test import APIClient

from taller.models import ControlCalidad, OrdenTrabajo


class TecniMotorSprint4E2ETests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_flujo_completo_y_cruds_sprint4(self):
        # 1. CRUD Usuarios + Baja Lógica (is_active)
        res_u = self.client.post('/api/usuarios/', {
            'username': 'test.mecanico',
            'first_name': 'Test',
            'last_name': 'Mecanico',
            'rut': '18.111.222-0',
            'rol': 'MECANICO',
            'especialidad': 'Suspension',
            'tarifa_hora': 16000,
        }, format='json')
        self.assertEqual(res_u.status_code, 201)
        u_id = res_u.data['id']

        res_u_off = self.client.patch(f'/api/usuarios/{u_id}/', {'is_active': False}, format='json')
        self.assertEqual(res_u_off.status_code, 200)
        self.assertFalse(res_u_off.data['is_active'])

        res_u_on = self.client.patch(f'/api/usuarios/{u_id}/', {'is_active': True, 'tarifa_hora': 17500}, format='json')
        self.assertEqual(res_u_on.status_code, 200)
        self.assertTrue(res_u_on.data['is_active'])
        self.assertEqual(res_u_on.data['tarifa_hora'], 17500.0)

        # 2. CRUD Clientes + Teléfono Obligatorio / Correo Opcional
        res_c_bad = self.client.post('/api/clientes/', {
            'rut': '19.222.333-4',
            'nombre': 'Ana',
            'apellido': 'Silva',
            'telefono': '',
        }, format='json')
        self.assertEqual(res_c_bad.status_code, 400)

        res_c = self.client.post('/api/clientes/', {
            'rut': '19.222.333-4',
            'nombre': 'Ana',
            'apellido': 'Silva',
            'telefono': '988776655',
            'email': '',
        }, format='json')
        self.assertEqual(res_c.status_code, 201)
        c_id = res_c.data['id']

        res_c_edit = self.client.patch(f'/api/clientes/{c_id}/', {'email': 'ana@correo.cl'}, format='json')
        self.assertEqual(res_c_edit.status_code, 200)
        self.assertEqual(res_c_edit.data['email'], 'ana@correo.cl')

        # 3. CRUD Vehículos + Edición
        res_v = self.client.post('/api/vehiculos/', {
            'patente': 'TEST99',
            'marca': 'Mazda',
            'modelo': '3',
            'anio': 2023,
            'kilometraje': 15000,
            'cliente': c_id,
        }, format='json')
        self.assertEqual(res_v.status_code, 201)
        v_id = res_v.data['id']

        res_v_edit = self.client.patch(f'/api/vehiculos/{v_id}/', {'kilometraje': 18500}, format='json')
        self.assertEqual(res_v_edit.status_code, 200)
        self.assertEqual(res_v_edit.data['kilometraje'], 18500)

        # 4. Flujo Completo OT (HU-01 a HU-11)
        res_ot = self.client.post('/api/ordenes/', {
            'cliente': c_id,
            'vehiculo': v_id,
            'mecanico_asignado': u_id,
            'diagnostico': 'Ruido en tren delantero',
        }, format='json')
        self.assertEqual(res_ot.status_code, 201)
        ot_num = res_ot.data['numero']

        # Pasar a DIA
        res_dia = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json')
        self.assertEqual(res_dia.status_code, 200)
        self.assertEqual(res_dia.data['estado'], 'DIA')

        # Bloqueo de horas en DIA (HU-05)
        res_h_bad = self.client.post('/api/horas/', {
            'orden': ot_num,
            'mecanico': u_id,
            'horas': 2,
            'tarifa': 17500,
            'descripcion': 'Intento en diagnóstico',
        }, format='json')
        self.assertEqual(res_h_bad.status_code, 400)

        # Agregar repuesto (HU-10: $45.000)
        res_rep = self.client.post('/api/repuestos/', {
            'orden': ot_num,
            'nombre_pieza': 'Bandeja suspension',
            'cantidad': 1,
            'precio_unitario': 45000,
        }, format='json')
        self.assertEqual(res_rep.status_code, 201)

        # Bloqueo de paso a REP si presupuesto es rechazado
        self.client.patch(f'/api/ordenes/{ot_num}/', {'presupuesto_aprobado': False}, format='json')
        res_rep_blocked = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json')
        self.assertEqual(res_rep_blocked.status_code, 400)

        # Aprobar presupuesto y avanzar a REP
        self.client.patch(f'/api/ordenes/{ot_num}/', {'presupuesto_aprobado': True}, format='json')
        res_rep_st = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json')
        self.assertEqual(res_rep_st.status_code, 200)
        self.assertEqual(res_rep_st.data['estado'], 'REP')

        # Bloqueo de paso a CAL y de aprobación de Calidad si NO hay Horas Hombre registradas
        res_cal_sin_horas = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAL'}, format='json')
        self.assertEqual(res_cal_sin_horas.status_code, 400)
        res_aprob_sin_horas = self.client.post('/api/controles-calidad/', {
            'orden': ot_num, 'jefe_taller': u_id, 'aprobado': True, 'observaciones': 'Intento sin horas'
        }, format='json')
        self.assertEqual(res_aprob_sin_horas.status_code, 400)

        # Registrar horas en REP (HU-05: 2h * 17500 = $35.000)
        res_h_ok = self.client.post('/api/horas/', {
            'orden': ot_num,
            'mecanico': u_id,
            'horas': 2,
            'tarifa': 17500,
            'descripcion': 'Cambio bandeja',
        }, format='json')
        self.assertEqual(res_h_ok.status_code, 201)

        # Pasar a CAL y verificar que NO deja pasar a LST sin Control de Calidad aprobado
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAL'}, format='json')
        res_lst_sin_cal = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'LST'}, format='json')
        self.assertEqual(res_lst_sin_cal.status_code, 400)

        # Aprobar Control de Calidad (HU-07) -> Avanza a LST
        res_cal = self.client.post('/api/controles-calidad/', {
            'orden': ot_num,
            'jefe_taller': u_id,
            'aprobado': True,
            'observaciones': 'Control aprobado',
        }, format='json')
        self.assertEqual(res_cal.status_code, 201)

        res_lst = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'LST'}, format='json')
        self.assertEqual(res_lst.status_code, 200)
        self.assertEqual(res_lst.data['estado'], 'LST')

        # Verificar liquidación de 4 líneas + IVA 19% ($15.000 + $45.000 + $35.000 = $95.000 neto + $18.050 IVA = $113.050)
        self.assertEqual(float(res_lst.data['subtotal_neto']), 95000.0)
        self.assertEqual(float(res_lst.data['iva_19']), 18050.0)
        self.assertEqual(float(res_lst.data['total_a_pagar']), 113050.0)

        # Notificación telefónica auditada (HU-09)
        res_not = self.client.post(f'/api/ordenes/{ot_num}/notificar-cliente/', {}, format='json')
        self.assertEqual(res_not.status_code, 200)
        self.assertTrue(any('Notificación telefónica' in h['observacion'] for h in res_not.data['historial_estados']))

        # Consulta pública RUT + Patente (HU-08)
        res_pub = self.client.get('/api/consulta-publica/?rut=19222333-4&patente=TEST99')
        self.assertEqual(res_pub.status_code, 200)
        self.assertEqual(res_pub.data['estado'], 'LST')

        # Entrega y Reingreso por Garantía atómico ($0 diagnóstico, $0 MO)
        res_ent = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'ENT'}, format='json')
        self.assertEqual(res_ent.status_code, 200)
        self.assertEqual(res_ent.data['estado'], 'ENT')

        # PATCH directo sobre orden ENT no debe poder rebajar el cobro sin reabrir
        res_patch_ent = self.client.patch(
            f'/api/ordenes/{ot_num}/',
            {'reingresado_por_garantia': True, 'costo_diagnostico': 0},
            format='json',
        )
        self.assertEqual(res_patch_ent.status_code, 400)
        self.assertEqual(float(self.client.get(f'/api/ordenes/{ot_num}/').data['total_a_pagar']), 113050.0)

        res_gar = self.client.post(f'/api/ordenes/{ot_num}/reingreso-garantia/', {'observacion': 'Garantía'}, format='json')
        self.assertEqual(res_gar.status_code, 200)
        self.assertEqual(res_gar.data['estado'], 'DIA')
        self.assertEqual(float(res_gar.data['costo_diagnostico']), 0.0)
        self.assertEqual(float(res_gar.data['total_mano_obra_neto']), 0.0)
        self.assertEqual(float(res_gar.data['total_repuestos_neto']), 0.0)
        self.assertIsNone(res_gar.data['presupuesto_aprobado'])
        self.assertIsNone(res_gar.data['control_calidad'])
        self.assertEqual(len(res_gar.data['registro_horas']), 0)
        self.assertEqual(len(res_gar.data['repuestos_detalle']), 0)
        # El control de calidad del ciclo 1 se preserva en la BD
        self.assertTrue(ControlCalidad.objects.filter(orden_id=ot_num, ciclo=1, aprobado=True).exists())

    def _crear_escenario_base(self):
        res_u = self.client.post('/api/usuarios/', {
            'username': 'mec.qa',
            'first_name': 'Luis',
            'last_name': 'QA',
            'rut': '17.333.444-3',
            'rol': 'MECANICO',
            'tarifa_hora': 17500,
        }, format='json')
        self.assertEqual(res_u.status_code, 201)
        res_c = self.client.post('/api/clientes/', {
            'rut': '16.555.666-6',
            'nombre': 'Carlos',
            'apellido': 'Perez',
            'telefono': '911223344',
        }, format='json')
        self.assertEqual(res_c.status_code, 201)
        res_v = self.client.post('/api/vehiculos/', {
            'patente': 'QA2026',
            'marca': 'Toyota',
            'modelo': 'Yaris',
            'anio': 2022,
            'cliente': res_c.data['id'],
        }, format='json')
        self.assertEqual(res_v.status_code, 201)
        res_ot = self.client.post('/api/ordenes/', {
            'cliente': res_c.data['id'],
            'vehiculo': res_v.data['id'],
            'mecanico_asignado': res_u.data['id'],
            'diagnostico': 'Falla en frenos',
        }, format='json')
        self.assertEqual(res_ot.status_code, 201)
        return res_u.data['id'], res_ot.data['numero']

    def test_inmutabilidad_cobro_y_horas_tras_aprobar_calidad(self):
        """Fallo 1: No se pueden eliminar ni alterar horas/repuestos/calidad una vez aprobada calidad (LST/ENT)."""
        u_id, ot_num = self._crear_escenario_base()
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json')
        self.client.patch(f'/api/ordenes/{ot_num}/', {'presupuesto_aprobado': True}, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json')

        # 2h * $17.500 = $35.000 + $15.000 diag = $50.000 neto -> $59.500 con IVA
        res_h = self.client.post('/api/horas/', {
            'orden': ot_num,
            'mecanico': u_id,
            'horas': 2,
            'tarifa': 17500,
            'descripcion': 'Ajuste de frenos',
        }, format='json')
        self.assertEqual(res_h.status_code, 201)
        hora_id = res_h.data['id']

        res_rep = self.client.post('/api/repuestos/', {
            'orden': ot_num,
            'nombre_pieza': 'Liquido de frenos',
            'cantidad': 1,
            'precio_unitario': 10000,
        }, format='json')
        self.assertEqual(res_rep.status_code, 201)
        rep_id = res_rep.data['id']

        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAL'}, format='json')
        res_cc = self.client.post('/api/controles-calidad/', {
            'orden': ot_num,
            'jefe_taller': u_id,
            'aprobado': True,
            'observaciones': 'OK',
        }, format='json')
        self.assertEqual(res_cc.status_code, 201)
        cc_id = res_cc.data['id']

        res_lst = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'LST'}, format='json')
        self.assertEqual(res_lst.status_code, 200)
        total_esperado = float(res_lst.data['total_a_pagar'])

        # Intentar eliminar o agregar horas/repuestos o alterar calidad en LST debe fallar con 400
        self.assertEqual(self.client.delete(f'/api/horas/{hora_id}/').status_code, 400)
        self.assertEqual(self.client.patch(f'/api/horas/{hora_id}/', {'horas': 1}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/horas/', {
            'orden': ot_num, 'mecanico': u_id, 'horas': 1, 'tarifa': 17500,
        }, format='json').status_code, 400)
        self.assertEqual(self.client.delete(f'/api/repuestos/{rep_id}/').status_code, 400)
        self.assertEqual(self.client.post('/api/repuestos/', {
            'orden': ot_num, 'nombre_pieza': 'Extra', 'cantidad': 1, 'precio_unitario': 5000,
        }, format='json').status_code, 400)
        self.assertEqual(self.client.patch(f'/api/controles-calidad/{cc_id}/', {'aprobado': False}, format='json').status_code, 400)
        self.assertEqual(self.client.delete(f'/api/controles-calidad/{cc_id}/').status_code, 400)

        # El total a pagar permanece intacto
        res_check = self.client.get(f'/api/ordenes/{ot_num}/')
        self.assertEqual(float(res_check.data['total_a_pagar']), total_esperado)
        self.assertEqual(len(res_check.data['registro_horas']), 1)

    def test_reingreso_garantia_reinicia_ciclo_y_mano_obra_cero(self):
        """Fallo 2: Reingreso por garantía limpia presupuesto, calidad, cobro previo y fija MO en $0."""
        u_id, ot_num = self._crear_escenario_base()
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json')
        self.client.patch(f'/api/ordenes/{ot_num}/', {'presupuesto_aprobado': True}, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json')
        self.client.post('/api/horas/', {
            'orden': ot_num, 'mecanico': u_id, 'horas': 2, 'tarifa': 17500, 'descripcion': 'Trabajo inicial',
        }, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAL'}, format='json')
        self.client.post('/api/controles-calidad/', {
            'orden': ot_num, 'jefe_taller': u_id, 'aprobado': True, 'observaciones': 'OK inicial',
        }, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'LST'}, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/notificar-cliente/', {}, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'ENT'}, format='json')

        # Reingreso por garantía atómico: PATCH directo en ENT está bloqueado y no altera el cobro
        res_ent_before = self.client.get(f'/api/ordenes/{ot_num}/')
        total_entregada = float(res_ent_before.data['total_a_pagar'])
        self.assertEqual(total_entregada, 59500.0)
        self.assertEqual(
            self.client.patch(
                f'/api/ordenes/{ot_num}/',
                {'reingresado_por_garantia': True, 'costo_diagnostico': 0},
                format='json',
            ).status_code,
            400,
        )
        self.assertEqual(float(self.client.get(f'/api/ordenes/{ot_num}/').data['total_a_pagar']), 59500.0)

        res_gar = self.client.post(f'/api/ordenes/{ot_num}/reingreso-garantia/', {}, format='json')
        self.assertEqual(res_gar.status_code, 200)
        self.assertEqual(float(res_gar.data['costo_diagnostico']), 0.0)
        self.assertEqual(float(res_gar.data['total_mano_obra_neto']), 0.0)
        self.assertEqual(float(res_gar.data['total_a_pagar']), 0.0)
        self.assertIsNone(res_gar.data['presupuesto_aprobado'])
        self.assertIsNone(res_gar.data['control_calidad'])
        # El cierre de cobro del ciclo 1 queda persistido y consultable para VistaCobros
        self.assertEqual(len(res_gar.data['cierres_cobro']), 1)
        cierre_1 = res_gar.data['cierres_cobro'][0]
        self.assertEqual(cierre_1['ciclo'], 1)
        self.assertEqual(cierre_1['tipo'], 'ENT')
        self.assertEqual(float(cierre_1['costo_diagnostico']), 15000.0)
        self.assertEqual(float(cierre_1['total_mano_obra_neto']), 35000.0)
        self.assertEqual(float(cierre_1['subtotal_neto']), 50000.0)
        self.assertEqual(float(cierre_1['iva_19']), 9500.0)
        self.assertEqual(float(cierre_1['total_a_pagar']), 59500.0)
        # El control de calidad del ciclo 1 permanece intacto como respaldo de la entrega original
        cc_ciclo_1 = ControlCalidad.objects.get(orden_id=ot_num, ciclo=1)
        self.assertTrue(cc_ciclo_1.aprobado)
        self.assertEqual(self.client.patch(f'/api/controles-calidad/{cc_ciclo_1.id}/', {'aprobado': False}, format='json').status_code, 400)
        self.assertEqual(self.client.delete(f'/api/controles-calidad/{cc_ciclo_1.id}/').status_code, 400)

        # No puede saltar a REP sin nueva aprobación del cliente
        self.assertEqual(
            self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json').status_code,
            400
        )
        self.client.patch(f'/api/ordenes/{ot_num}/', {'presupuesto_aprobado': True}, format='json')
        self.assertEqual(
            self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json').status_code,
            200
        )

        # No puede pasar a CAL sin nuevas horas en el ciclo de garantía
        self.assertEqual(
            self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAL'}, format='json').status_code,
            400
        )

        # Registrar horas en garantía: aunque se envíe tarifa 17500, queda en $0
        res_h_gar = self.client.post('/api/horas/', {
            'orden': ot_num, 'mecanico': u_id, 'horas': 1.5, 'tarifa': 17500, 'descripcion': 'Corrección garantía',
        }, format='json')
        self.assertEqual(res_h_gar.status_code, 201)
        self.assertEqual(float(res_h_gar.data['tarifa']), 0.0)
        self.assertEqual(float(res_h_gar.data['costo']), 0.0)

        # Repuesto adicional en garantía sí se cobra normalmente ($20.000 neto -> $23.800 con IVA)
        res_rep_gar = self.client.post('/api/repuestos/', {
            'orden': ot_num, 'nombre_pieza': 'Sello adicional', 'cantidad': 1, 'precio_unitario': 20000,
        }, format='json')
        self.assertEqual(res_rep_gar.status_code, 201)

        res_ot_gar = self.client.get(f'/api/ordenes/{ot_num}/')
        self.assertEqual(float(res_ot_gar.data['costo_diagnostico']), 0.0)
        self.assertEqual(float(res_ot_gar.data['total_mano_obra_neto']), 0.0)
        self.assertEqual(float(res_ot_gar.data['total_repuestos_neto']), 20000.0)
        self.assertEqual(float(res_ot_gar.data['total_a_pagar']), 23800.0)

    def test_cancelacion_en_reparacion_requiere_cobro_parcial(self):
        """Fallo 3: Cancelar desde EN_REPARACION exige registrar cobro parcial previo por lo consumido."""
        u_id, ot_num = self._crear_escenario_base()
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json')
        self.client.patch(f'/api/ordenes/{ot_num}/', {'presupuesto_aprobado': True}, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'REP'}, format='json')
        self.client.post('/api/horas/', {
            'orden': ot_num, 'mecanico': u_id, 'horas': 1, 'tarifa': 17500, 'descripcion': 'Avance parcial',
        }, format='json')

        # Intentar cancelar sin cobro parcial -> 400
        res_can_bad = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAN'}, format='json')
        self.assertEqual(res_can_bad.status_code, 400)

        # Intentar forzar cobro_parcial_pagado vía PATCH no surte efecto (read-only)
        self.client.patch(f'/api/ordenes/{ot_num}/', {'cobro_parcial_pagado': True}, format='json')
        self.assertEqual(
            self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAN'}, format='json').status_code,
            400
        )

        # Registrar cobro parcial por endpoint dedicado -> 200
        res_pago = self.client.post(f'/api/ordenes/{ot_num}/registrar-cobro-parcial/', {
            'observacion': 'Pagado en caja con transferencia',
        }, format='json')
        self.assertEqual(res_pago.status_code, 200)
        self.assertTrue(res_pago.data['cobro_parcial_pagado'])
        self.assertTrue(res_pago.data['cobro_parcial_vigente'])
        self.assertEqual(float(res_pago.data['monto_cobro_parcial']), float(res_pago.data['total_a_pagar']))

        # Si se agrega un repuesto adicional después del pago, el cobro parcial deja de cubrir el total
        self.client.post('/api/repuestos/', {
            'orden': ot_num, 'nombre_pieza': 'Empaquetadura', 'cantidad': 1, 'precio_unitario': 10000,
        }, format='json')
        self.assertEqual(
            self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAN'}, format='json').status_code,
            400
        )

        # Actualizar cobro parcial con el nuevo total y ahora sí cancelar -> 200
        self.assertEqual(
            self.client.post(f'/api/ordenes/{ot_num}/registrar-cobro-parcial/', {}, format='json').status_code,
            200
        )
        res_can_ok = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAN'}, format='json')
        self.assertEqual(res_can_ok.status_code, 200)
        self.assertEqual(res_can_ok.data['estado'], 'CAN')

    def test_cancelacion_al_ingreso_cobra_cero(self):
        """Cancelar una OT en INGRESADA (incluso con repuesto cargado) deja el cobro total en $0."""
        _, ot_num = self._crear_escenario_base()
        res_rep = self.client.post('/api/repuestos/', {
            'orden': ot_num,
            'nombre_pieza': 'Filtro previo',
            'cantidad': 1,
            'precio_unitario': 10000,
        }, format='json')
        self.assertEqual(res_rep.status_code, 201)

        res_can = self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'CAN'}, format='json')
        self.assertEqual(res_can.status_code, 200)
        self.assertEqual(res_can.data['estado'], 'CAN')
        self.assertEqual(float(res_can.data['costo_diagnostico']), 0.0)
        self.assertEqual(float(res_can.data['total_repuestos_neto']), 0.0)
        self.assertEqual(float(res_can.data['subtotal_neto']), 0.0)
        self.assertEqual(float(res_can.data['iva_19']), 0.0)
        self.assertEqual(float(res_can.data['total_a_pagar']), 0.0)
        self.assertEqual(len(res_can.data['cierres_cobro']), 1)
        self.assertEqual(float(res_can.data['cierres_cobro'][0]['total_a_pagar']), 0.0)

    def test_fecha_estimada_entrega_no_permite_fechas_pasadas(self):
        """No se permite fijar una fecha estimada de entrega anterior a hoy."""
        _, ot_num = self._crear_escenario_base()
        ayer = (date.today() - timedelta(days=1)).isoformat()
        manana = (date.today() + timedelta(days=1)).isoformat()

        res_bad = self.client.patch(
            f'/api/ordenes/{ot_num}/',
            {'fecha_estimada_entrega': ayer},
            format='json',
        )
        self.assertEqual(res_bad.status_code, 400)
        self.assertIn('fecha_estimada_entrega', res_bad.data)

        res_ok = self.client.patch(
            f'/api/ordenes/{ot_num}/',
            {'fecha_estimada_entrega': manana},
            format='json',
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.data['fecha_estimada_entrega'], manana)

    def test_bloqueo_horas_en_espera_repuestos(self):
        """No se pueden imputar horas hombre mientras la OT está en Espera de Repuestos (ESP)."""
        u_id, ot_num = self._crear_escenario_base()
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'DIA'}, format='json')
        self.client.post(f'/api/ordenes/{ot_num}/cambiar-estado/', {'nuevo_estado': 'ESP'}, format='json')

        res_h_esp = self.client.post('/api/horas/', {
            'orden': ot_num,
            'mecanico': u_id,
            'horas': 1,
            'tarifa': 17500,
            'descripcion': 'Intento en espera de repuestos',
        }, format='json')
        self.assertEqual(res_h_esp.status_code, 400)

    def test_login_real_usuarios_creados_y_deshabilitados(self):
        """Permite iniciar sesión a usuarios creados en /api/usuarios/ y bloquea cuentas deshabilitadas."""
        res_u = self.client.post('/api/usuarios/', {
            'username': 'nuevo.mec',
            'first_name': 'Matias',
            'last_name': 'Rojas',
            'rol': 'MECANICO',
            'password': 'claveSegura2026',
            'tarifa_hora': 16000,
        }, format='json')
        self.assertEqual(res_u.status_code, 201)
        u_id = res_u.data['id']

        # Login exitoso con contraseña real
        res_ok = self.client.post('/api/login/', {'username': 'nuevo.mec', 'password': 'claveSegura2026'}, format='json')
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.data['username'], 'nuevo.mec')
        self.assertEqual(res_ok.data['rol'], 'MECANICO')
        self.assertEqual(res_ok.data['vistaInicial'], 'mecanico-ordenes')

        # Contraseña incorrecta -> 401
        res_bad = self.client.post('/api/login/', {'username': 'nuevo.mec', 'password': 'otra'}, format='json')
        self.assertEqual(res_bad.status_code, 401)

        # Cuenta deshabilitada (baja lógica) -> 403
        self.client.delete(f'/api/usuarios/{u_id}/')
        res_off = self.client.post('/api/login/', {'username': 'nuevo.mec', 'password': 'claveSegura2026'}, format='json')
        self.assertEqual(res_off.status_code, 403)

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

        # Crear OT histórica
        res_ot = self.client.post('/api/ordenes/', {
            'cliente': c_id,
            'vehiculo': v_id,
            'diagnostico': 'Mantención 40.000 km',
        }, format='json')
        self.assertEqual(res_ot.status_code, 201)
        ot_num = res_ot.data['numero']

        # 1. Deshabilitar cliente (baja lógica mediante DELETE)
        res_c_off = self.client.delete(f'/api/clientes/{c_id}/')
        self.assertEqual(res_c_off.status_code, 200)
        self.assertFalse(res_c_off.data['activo'])

        def extraer_lista(data):
            return data['results'] if isinstance(data, dict) and 'results' in data else data

        # Desaparece de ?solo_activos=true, pero sigue en el listado completo y en la OT histórica
        activos_c = extraer_lista(self.client.get('/api/clientes/?solo_activos=true').data)
        self.assertFalse(any(c['id'] == c_id for c in activos_c))
        todos_c = extraer_lista(self.client.get('/api/clientes/').data)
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

        # 2. Deshabilitar vehículo (baja lógica mediante DELETE)
        res_v_off = self.client.delete(f'/api/vehiculos/{v_id}/')
        self.assertEqual(res_v_off.status_code, 200)
        self.assertFalse(res_v_off.data['activo'])

        # Desaparece de ?solo_activos=true, pero sigue en listado completo y órdenes históricas
        activos_v = extraer_lista(self.client.get('/api/vehiculos/?solo_activos=true').data)
        self.assertFalse(any(v['id'] == v_id for v in activos_v))
        todos_v = extraer_lista(self.client.get('/api/vehiculos/').data)
        self.assertTrue(any(v['id'] == v_id and v['activo'] is False for v in todos_v))

        res_ordenes = self.client.get('/api/ordenes/')
        self.assertEqual(res_ordenes.status_code, 200)
        self.assertTrue(any(
            o['numero'] == ot_num
            and o['cliente_detalle']['id'] == c_id
            and o['vehiculo_detalle']['id'] == v_id
            for o in extraer_lista(res_ordenes.data)
        ))

        res_pub = self.client.get('/api/consulta-publica/?rut=15.444.555-2&patente=HIST26')
        self.assertEqual(res_pub.status_code, 200)
        self.assertEqual(res_pub.data['numero'], ot_num)

        # 3. Reactivar solo el cliente: la API aún debe rechazar nueva OT por vehículo inactivo
        res_c_on = self.client.patch(f'/api/clientes/{c_id}/', {'activo': True}, format='json')
        self.assertEqual(res_c_on.status_code, 200)
        self.assertTrue(res_c_on.data['activo'])

        activos_c_despues = extraer_lista(self.client.get('/api/clientes/?solo_activos=true').data)
        self.assertTrue(any(c['id'] == c_id for c in activos_c_despues))

        res_ot_veh_inactivo = self.client.post('/api/ordenes/', {
            'cliente': c_id,
            'vehiculo': v_id,
            'diagnostico': 'Intento con vehículo inactivo',
        }, format='json')
        self.assertEqual(res_ot_veh_inactivo.status_code, 400)
        self.assertIn('vehiculo', res_ot_veh_inactivo.data)

        # 4. Reactivar el vehículo: vuelve a aparecer en ?solo_activos=true y permite crear nueva OT
        res_v_on = self.client.patch(f'/api/vehiculos/{v_id}/', {'activo': True}, format='json')
        self.assertEqual(res_v_on.status_code, 200)
        self.assertTrue(res_v_on.data['activo'])

        activos_v_despues = extraer_lista(self.client.get('/api/vehiculos/?solo_activos=true').data)
        self.assertTrue(any(v['id'] == v_id for v in activos_v_despues))

        res_ot_nueva = self.client.post('/api/ordenes/', {
            'cliente': c_id,
            'vehiculo': v_id,
            'diagnostico': 'Reingreso tras reactivación',
        }, format='json')
        self.assertEqual(res_ot_nueva.status_code, 201)

    def test_filtros_periodo_fecha_ingreso_hora_chile_y_combinados(self):
        """
        Verifica los filtros de fecha de ingreso (hoy, semana, mes, todas) en hora de Chile:
        - OT de hoy, OT de esta semana (otro día), OT de la semana anterior y OT de mes anterior.
        - Cambio de semana exacto (domingo noche CLT vs lunes madrugada CLT).
        - Combinación con búsqueda y mecánico, más período vacío.
        """
        def extraer_lista(data):
            return data['results'] if isinstance(data, dict) and 'results' in data else data

        res_u1 = self.client.post('/api/usuarios/', {
            'username': 'mec.fecha1',
            'first_name': 'Pedro',
            'last_name': 'Frenos',
            'rol': 'MECANICO',
            'tarifa_hora': 15000,
        }, format='json')
        res_u2 = self.client.post('/api/usuarios/', {
            'username': 'mec.fecha2',
            'first_name': 'Tomas',
            'last_name': 'Motor',
            'rol': 'MECANICO',
            'tarifa_hora': 18000,
        }, format='json')
        res_c = self.client.post('/api/clientes/', {
            'rut': '14.333.222-5',
            'nombre': 'Laura',
            'apellido': 'Campos',
            'telefono': '955667788',
        }, format='json')
        self.assertEqual(res_c.status_code, 201)

        c_id = res_c.data['id']
        u1_id = res_u1.data['id']
        u2_id = res_u2.data['id']

        patentes = ['HOY001', 'SEM002', 'ANT003', 'MES004']
        ot_nums = {}
        for idx, pat in enumerate(patentes):
            res_v = self.client.post('/api/vehiculos/', {
                'patente': pat,
                'marca': 'Hyundai',
                'modelo': 'Accent',
                'anio': 2021,
                'cliente': c_id,
            }, format='json')
            self.assertEqual(res_v.status_code, 201)
            res_ot = self.client.post('/api/ordenes/', {
                'cliente': c_id,
                'vehiculo': res_v.data['id'],
                'mecanico_asignado': u1_id if idx < 2 else u2_id,
                'diagnostico': f'Revision {pat}',
            }, format='json')
            self.assertEqual(res_ot.status_code, 201)
            ot_nums[pat] = res_ot.data['numero']

        # Fijar fechas controladas respecto a miércoles 15 de julio de 2026 (hora de Chile)
        OrdenTrabajo.objects.filter(numero=ot_nums['HOY001']).update(fecha_ingreso=date(2026, 7, 15))
        OrdenTrabajo.objects.filter(numero=ot_nums['SEM002']).update(fecha_ingreso=date(2026, 7, 13))
        OrdenTrabajo.objects.filter(numero=ot_nums['ANT003']).update(fecha_ingreso=date(2026, 7, 12))
        OrdenTrabajo.objects.filter(numero=ot_nums['MES004']).update(fecha_ingreso=date(2026, 6, 20))

        with patch('taller.views.timezone.localdate', return_value=date(2026, 7, 15)):
            hoy_ids = [o['numero'] for o in extraer_lista(self.client.get('/api/ordenes/?periodo=hoy').data)]
            self.assertEqual(hoy_ids, [ot_nums['HOY001']])

            sem_ids = sorted(o['numero'] for o in extraer_lista(self.client.get('/api/ordenes/?periodo=semana').data))
            self.assertEqual(sem_ids, sorted([ot_nums['HOY001'], ot_nums['SEM002']]))

            sem_ant_ids = [o['numero'] for o in extraer_lista(self.client.get('/api/ordenes/?periodo=semana_anterior').data)]
            self.assertEqual(sem_ant_ids, [ot_nums['ANT003']])

            mes_ids = sorted(o['numero'] for o in extraer_lista(self.client.get('/api/ordenes/?periodo=mes').data))
            self.assertEqual(mes_ids, sorted([ot_nums['HOY001'], ot_nums['SEM002'], ot_nums['ANT003']]))

            # Mes específico: junio 2026
            junio_ids = [o['numero'] for o in extraer_lista(self.client.get('/api/ordenes/?mes=2026-06').data)]
            self.assertEqual(junio_ids, [ot_nums['MES004']])

            # Rango específico (fecha_desde / fecha_hasta)
            rango_ids = sorted(
                o['numero']
                for o in extraer_lista(self.client.get('/api/ordenes/?fecha_desde=2026-07-12&fecha_hasta=2026-07-13').data)
            )
            self.assertEqual(rango_ids, sorted([ot_nums['SEM002'], ot_nums['ANT003']]))

            todas_ids = sorted(o['numero'] for o in extraer_lista(self.client.get('/api/ordenes/?periodo=todas').data))
            self.assertEqual(todas_ids, sorted(ot_nums.values()))

            # Combinación con búsqueda y mecánico
            comb = extraer_lista(self.client.get(f'/api/ordenes/?periodo=semana&mecanico={u1_id}&search=SEM002').data)
            self.assertEqual([o['numero'] for o in comb], [ot_nums['SEM002']])

            # Combinación con período donde ese mecánico no tiene OTs (vacío)
            vacio_mec = extraer_lista(self.client.get(f'/api/ordenes/?periodo=semana&mecanico={u2_id}').data)
            self.assertEqual(vacio_mec, [])

        # Cambio de semana: lunes siguiente (2026-07-20) -> semana y hoy quedan vacíos
        with patch('taller.views.timezone.localdate', return_value=date(2026, 7, 20)):
            self.assertEqual(extraer_lista(self.client.get('/api/ordenes/?periodo=hoy').data), [])
            self.assertEqual(extraer_lista(self.client.get('/api/ordenes/?periodo=semana').data), [])
            # Pero "mes" (julio 2026) sigue mostrando las 3 de julio
            mes_jul = sorted(o['numero'] for o in extraer_lista(self.client.get('/api/ordenes/?periodo=mes').data))
            self.assertEqual(mes_jul, sorted([ot_nums['HOY001'], ot_nums['SEM002'], ot_nums['ANT003']]))

        # Período completamente vacío (agosto 2026)
        with patch('taller.views.timezone.localdate', return_value=date(2026, 8, 5)):
            self.assertEqual(extraer_lista(self.client.get('/api/ordenes/?periodo=hoy').data), [])
            self.assertEqual(extraer_lista(self.client.get('/api/ordenes/?periodo=semana').data), [])
            self.assertEqual(extraer_lista(self.client.get('/api/ordenes/?periodo=mes').data), [])

        # Verificar que localdate() respeta la hora de Chile cuando UTC ya cambió de día (domingo 23:30 CLT)
        domingo_noche_utc = datetime(2026, 7, 13, 3, 30, tzinfo=ZoneInfo('UTC'))  # 2026-07-12 23:30 CLT
        with patch('django.utils.timezone.now', return_value=domingo_noche_utc):
            # En hora de Chile sigue siendo domingo 12 de julio -> ANT003 es "hoy"
            hoy_cl = [o['numero'] for o in extraer_lista(self.client.get('/api/ordenes/?periodo=hoy').data)]
            self.assertEqual(hoy_cl, [ot_nums['ANT003']])
