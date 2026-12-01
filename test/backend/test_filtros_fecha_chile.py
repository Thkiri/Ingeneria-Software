from datetime import date, datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import TestCase

from taller.models import OrdenTrabajo, PerfilUsuario
from test.backend.helpers import cliente_autenticado, crear_usuario_con_rol


def _extraer_lista(data):
    return data['results'] if isinstance(data, dict) and 'results' in data else data


class FiltrosFechaChileTests(TestCase):
    """Pruebas de filtros de período, semana anterior, mes específico y rango en hora de Chile."""

    def setUp(self):
        crear_usuario_con_rol('jefe.fechas', PerfilUsuario.Rol.JEFE_TALLER)
        self.client, _ = cliente_autenticado('jefe.fechas')

    def test_filtros_periodo_fecha_ingreso_hora_chile_y_combinados(self):
        """
        Verifica los filtros de fecha de ingreso en hora de Chile:
        - hoy, semana, semana_anterior, mes, mes específico, rango y todas.
        - Cambio de semana exacto (domingo noche CLT vs lunes madrugada CLT).
        - Combinación con búsqueda y mecánico, más período vacío.
        """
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

        # Fechas controladas respecto a miércoles 15 de julio de 2026 (hora de Chile)
        OrdenTrabajo.objects.filter(numero=ot_nums['HOY001']).update(fecha_ingreso=date(2026, 7, 15))
        OrdenTrabajo.objects.filter(numero=ot_nums['SEM002']).update(fecha_ingreso=date(2026, 7, 13))
        OrdenTrabajo.objects.filter(numero=ot_nums['ANT003']).update(fecha_ingreso=date(2026, 7, 12))
        OrdenTrabajo.objects.filter(numero=ot_nums['MES004']).update(fecha_ingreso=date(2026, 6, 20))

        with patch('taller.views.timezone.localdate', return_value=date(2026, 7, 15)):
            hoy_ids = [o['numero'] for o in _extraer_lista(self.client.get('/api/ordenes/?periodo=hoy').data)]
            self.assertEqual(hoy_ids, [ot_nums['HOY001']])

            sem_ids = sorted(o['numero'] for o in _extraer_lista(self.client.get('/api/ordenes/?periodo=semana').data))
            self.assertEqual(sem_ids, sorted([ot_nums['HOY001'], ot_nums['SEM002']]))

            sem_ant_ids = [o['numero'] for o in _extraer_lista(self.client.get('/api/ordenes/?periodo=semana_anterior').data)]
            self.assertEqual(sem_ant_ids, [ot_nums['ANT003']])

            mes_ids = sorted(o['numero'] for o in _extraer_lista(self.client.get('/api/ordenes/?periodo=mes').data))
            self.assertEqual(mes_ids, sorted([ot_nums['HOY001'], ot_nums['SEM002'], ot_nums['ANT003']]))

            junio_ids = [o['numero'] for o in _extraer_lista(self.client.get('/api/ordenes/?mes=2026-06').data)]
            self.assertEqual(junio_ids, [ot_nums['MES004']])

            rango_ids = sorted(
                o['numero']
                for o in _extraer_lista(self.client.get('/api/ordenes/?fecha_desde=2026-07-12&fecha_hasta=2026-07-13').data)
            )
            self.assertEqual(rango_ids, sorted([ot_nums['SEM002'], ot_nums['ANT003']]))

            todas_ids = sorted(o['numero'] for o in _extraer_lista(self.client.get('/api/ordenes/?periodo=todas').data))
            self.assertEqual(todas_ids, sorted(ot_nums.values()))

            comb = _extraer_lista(self.client.get(f'/api/ordenes/?periodo=semana&mecanico={u1_id}&search=SEM002').data)
            self.assertEqual([o['numero'] for o in comb], [ot_nums['SEM002']])

            vacio_mec = _extraer_lista(self.client.get(f'/api/ordenes/?periodo=semana&mecanico={u2_id}').data)
            self.assertEqual(vacio_mec, [])

        # Cambio de semana: lunes siguiente (2026-07-20) -> semana y hoy quedan vacíos
        with patch('taller.views.timezone.localdate', return_value=date(2026, 7, 20)):
            self.assertEqual(_extraer_lista(self.client.get('/api/ordenes/?periodo=hoy').data), [])
            self.assertEqual(_extraer_lista(self.client.get('/api/ordenes/?periodo=semana').data), [])
            mes_jul = sorted(o['numero'] for o in _extraer_lista(self.client.get('/api/ordenes/?periodo=mes').data))
            self.assertEqual(mes_jul, sorted([ot_nums['HOY001'], ot_nums['SEM002'], ot_nums['ANT003']]))

        # Período completamente vacío (agosto 2026)
        with patch('taller.views.timezone.localdate', return_value=date(2026, 8, 5)):
            self.assertEqual(_extraer_lista(self.client.get('/api/ordenes/?periodo=hoy').data), [])
            self.assertEqual(_extraer_lista(self.client.get('/api/ordenes/?periodo=semana').data), [])
            self.assertEqual(_extraer_lista(self.client.get('/api/ordenes/?periodo=mes').data), [])

        # Transición nocturna UTC vs CLT (2026-07-12 23:30 CLT = 2026-07-13 03:30 UTC)
        domingo_noche_utc = datetime(2026, 7, 13, 3, 30, tzinfo=ZoneInfo('UTC'))
        with patch('django.utils.timezone.now', return_value=domingo_noche_utc):
            hoy_cl = [o['numero'] for o in _extraer_lista(self.client.get('/api/ordenes/?periodo=hoy').data)]
            self.assertEqual(hoy_cl, [ot_nums['ANT003']])
