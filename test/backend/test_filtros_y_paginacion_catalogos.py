from django.test import TestCase

from taller.models import Cliente, PerfilUsuario, Vehiculo
from taller.validators import calcular_dv_modulo11
from test.backend.helpers import cliente_autenticado, crear_usuario_con_rol


def _rut_valido(cuerpo_num: int) -> str:
    cuerpo = str(cuerpo_num)
    dv = calcular_dv_modulo11(cuerpo)
    return f"{cuerpo_num:,}".replace(',', '.') + f"-{dv}"


class FiltrosYPaginacionCatalogosTests(TestCase):
    """
    Valida filtros detallados y paginación estricta de máximo 10 registros por hoja
    en los módulos de Clientes (/api/clientes/) y Vehículos (/api/vehiculos/).
    """

    def setUp(self):
        crear_usuario_con_rol('jefe.cat', PerfilUsuario.Rol.JEFE_TALLER)
        self.client, _ = cliente_autenticado('jefe.cat')

        self.clientes = []
        self.vehiculos = []
        marcas = ['Toyota', 'Hyundai', 'Suzuki', 'Mazda']
        modelos = ['Hilux', 'Tucson', 'Swift', 'CX-5']

        # Crear 13 clientes (10 activos, 3 deshabilitados) y 13 vehículos (9 activos, 4 deshabilitados)
        for i in range(13):
            activo_cli = i < 10
            cli = Cliente.objects.create(
                rut=_rut_valido(14000100 + i),
                nombre=f"Cliente{i:02d}",
                apellido="Paredes" if i % 2 == 0 else "Rojas",
                telefono=f"5698000{i:04d}",
                email=f"cli{i}@taller.cl",
                activo=activo_cli,
            )
            self.clientes.append(cli)

            veh = Vehiculo.objects.create(
                patente=f"CAT{i:03d}",
                marca=marcas[i % len(marcas)],
                modelo=modelos[i % len(modelos)],
                anio=2019 + (i % 5),
                kilometraje=10000 + i * 2500,
                cliente=cli,
                activo=i < 9,
            )
            self.vehiculos.append(veh)

    def test_paginacion_maximo_10_y_filtros_detallados_clientes(self):
        # 1. Paginación estricta de 10 por hoja (13 clientes -> hoja 1: 10, hoja 2: 3)
        res_p1 = self.client.get('/api/clientes/?page=1&page_size=10')
        self.assertEqual(res_p1.status_code, 200)
        self.assertEqual(res_p1.data['count'], 13)
        self.assertEqual(len(res_p1.data['results']), 10)
        self.assertIsNotNone(res_p1.data['next'])
        self.assertIsNone(res_p1.data['previous'])

        res_p2 = self.client.get('/api/clientes/?page=2&page_size=10')
        self.assertEqual(res_p2.status_code, 200)
        self.assertEqual(len(res_p2.data['results']), 3)
        self.assertIsNone(res_p2.data['next'])
        self.assertIsNotNone(res_p2.data['previous'])
        ids_p1 = {c['id'] for c in res_p1.data['results']}
        ids_p2 = {c['id'] for c in res_p2.data['results']}
        self.assertTrue(ids_p1.isdisjoint(ids_p2))

        # 2. Filtro por estado (activo=true y activo=false)
        res_act = self.client.get('/api/clientes/?activo=true&page=1&page_size=10')
        self.assertEqual(res_act.data['count'], 10)
        self.assertTrue(all(c['activo'] is True for c in res_act.data['results']))

        res_des = self.client.get('/api/clientes/?activo=false&page=1&page_size=10')
        self.assertEqual(res_des.data['count'], 3)
        self.assertTrue(all(c['activo'] is False for c in res_des.data['results']))

        # 3. Filtros detallados: nombre, rut sin puntos, teléfono y patente asociada
        cli_obj = self.clientes[2]
        res_nom = self.client.get('/api/clientes/?nombre=Cliente02%20Paredes&page=1&page_size=10')
        self.assertEqual([c['id'] for c in res_nom.data['results']], [cli_obj.id])

        rut_sin_puntos = cli_obj.rut.replace('.', '')
        res_rut = self.client.get(f'/api/clientes/?rut={rut_sin_puntos}&page=1&page_size=10')
        self.assertEqual([c['id'] for c in res_rut.data['results']], [cli_obj.id])

        res_tel = self.client.get(f'/api/clientes/?telefono={cli_obj.telefono}&page=1&page_size=10')
        self.assertEqual([c['id'] for c in res_tel.data['results']], [cli_obj.id])

        res_pat = self.client.get('/api/clientes/?patente=CAT-002&page=1&page_size=10')
        self.assertEqual([c['id'] for c in res_pat.data['results']], [cli_obj.id])
        self.assertEqual(res_pat.data['results'][0]['cantidad_vehiculos'], 1)

        # 4. Combinación apellido + deshabilitados
        res_comb = self.client.get('/api/clientes/?nombre=Paredes&activo=false&page=1&page_size=10')
        self.assertEqual(res_comb.data['count'], 2)  # Cliente10 y Cliente12

    def test_paginacion_maximo_10_y_filtros_detallados_vehiculos(self):
        # 1. Paginación estricta de 10 por hoja (13 vehículos -> hoja 1: 10, hoja 2: 3)
        res_p1 = self.client.get('/api/vehiculos/?page=1&page_size=10')
        self.assertEqual(res_p1.status_code, 200)
        self.assertEqual(res_p1.data['count'], 13)
        self.assertEqual(len(res_p1.data['results']), 10)
        self.assertIsNotNone(res_p1.data['next'])

        res_p2 = self.client.get('/api/vehiculos/?page=2&page_size=10')
        self.assertEqual(res_p2.status_code, 200)
        self.assertEqual(len(res_p2.data['results']), 3)
        self.assertIsNone(res_p2.data['next'])

        # 2. Filtro por estado (activo=true y activo=false)
        res_act = self.client.get('/api/vehiculos/?activo=true&page=1&page_size=10')
        self.assertEqual(res_act.data['count'], 9)
        self.assertTrue(all(v['activo'] is True for v in res_act.data['results']))

        res_des = self.client.get('/api/vehiculos/?activo=false&page=1&page_size=10')
        self.assertEqual(res_des.data['count'], 4)
        self.assertTrue(all(v['activo'] is False for v in res_des.data['results']))

        # 3. Filtros detallados: patente (con guion), marca, modelo, año y propietario (nombre o RUT sin puntos)
        veh_obj = self.vehiculos[4]  # Toyota Hilux 2023, Cliente04 Paredes, activo=True
        self.assertEqual(
            [v['id'] for v in self.client.get('/api/vehiculos/?patente=cat-004&page=1&page_size=10').data['results']],
            [veh_obj.id],
        )

        res_marca_anio = self.client.get('/api/vehiculos/?marca=Toyota&modelo=Hilux&anio=2023&page=1&page_size=10')
        self.assertEqual([v['id'] for v in res_marca_anio.data['results']], [veh_obj.id])

        res_prop_nom = self.client.get('/api/vehiculos/?propietario=Cliente04%20Paredes&page=1&page_size=10')
        self.assertEqual([v['id'] for v in res_prop_nom.data['results']], [veh_obj.id])

        rut_dueno_sin_puntos = veh_obj.cliente.rut.replace('.', '')
        res_prop_rut = self.client.get(f'/api/vehiculos/?propietario={rut_dueno_sin_puntos}&page=1&page_size=10')
        self.assertEqual([v['id'] for v in res_prop_rut.data['results']], [veh_obj.id])

        # 4. Combinación marca + deshabilitado
        res_toyota_off = self.client.get('/api/vehiculos/?marca=Toyota&activo=false&page=1&page_size=10')
        self.assertEqual([v['patente'] for v in res_toyota_off.data['results']], ['CAT012'])
