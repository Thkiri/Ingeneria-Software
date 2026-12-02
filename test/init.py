"""
Ejecutor centralizado de pruebas automatizadas de TecniMotor (Backend + Frontend).

Uso:
    .\.venv\Scripts\python.exe test/init.py
    .\.venv\Scripts\python.exe test/init.py --solo-backend
    .\.venv\Scripts\python.exe test/init.py --solo-frontend
"""
from datetime import datetime
from pathlib import Path
import re
import subprocess
import sys
import time

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / 'Backend'
FRONTEND_TESTS_DIR = ROOT_DIR / 'test' / 'frontend'
PYTHON_EXE = ROOT_DIR / '.venv' / 'Scripts' / 'python.exe'
if not PYTHON_EXE.exists():
    PYTHON_EXE = Path(sys.executable)

SUITES_BACKEND = [
    {
        'clase': 'FlujoOTYCobrosTests',
        'archivo': 'test/backend/test_flujo_ot_y_cobros.py',
        'titulo': 'Flujo completo de OT y cobros',
        'evalua': (
            'Máquina de estados (ING->DIA->ESP->REP->CAL->LST->ENT), cobro de 4 líneas + IVA 19%, '
            'inmutabilidad tras aprobar Calidad, reingreso por garantía ($0 diagnóstico y $0 MO), '
            'cancelaciones con/sin cobro parcial, fechas pasadas y bloqueo de horas antes de REP.'
        ),
    },
    {
        'clase': 'PermisosAPITests',
        'archivo': 'test/backend/test_permisos_api.py',
        'titulo': 'Permisos por rol y autenticación de la API',
        'evalua': (
            'Tres casos por operación interna (sin sesión=401, rol sin permiso=403, rol autorizado=200/201/204) '
            'en usuarios, mecánicos, clientes, vehículos, órdenes, transiciones, repuestos, horas y calidad; '
            'más flujo Nueva OT autenticado y acceso público (login y consulta cliente).'
        ),
    },
    {
        'clase': 'BusquedaNuevaOTTests',
        'archivo': 'test/backend/test_busqueda_nueva_ot.py',
        'titulo': 'Buscador paginado y anti-duplicados en Nueva OT',
        'evalua': (
            'Búsqueda de clientes por RUT (con/sin puntos), nombre completo y homónimos; paginación (?page/&page_size); '
            'búsqueda de vehículos por cliente o primero por patente con carga del cliente; '
            'verificación exacta de duplicados (?rut_exacto/&patente_exacta) y bloqueo de RUT duplicado/repetido.'
        ),
    },
    {
        'clase': 'LongitudesCamposTests',
        'archivo': 'test/backend/test_longitudes_campos.py',
        'titulo': 'Longitudes máximas de campos de formulario',
        'evalua': (
            'Aceptación en el máximo exacto de Django y rechazo HTTP 400 al exceder en +1 carácter '
            'en Cliente, Vehículo, Usuario/Personal, Repuesto y Registro de Horas Hombre.'
        ),
    },
    {
        'clase': 'BajaLogicaClientesVehiculosTests',
        'archivo': 'test/backend/test_baja_logica_clientes_vehiculos.py',
        'titulo': 'Baja lógica y reactivación de clientes y vehículos',
        'evalua': (
            'Deshabilitación y reactivación con historial: desaparecen de ?solo_activos=true, '
            'se mantienen visibles en OTs históricas, la API bloquea nuevas OTs con registros inactivos '
            'y vuelven a operar al reactivarlos.'
        ),
    },
    {
        'clase': 'FiltrosFechaChileTests',
        'archivo': 'test/backend/test_filtros_fecha_chile.py',
        'titulo': 'Filtros de fecha de ingreso en hora de Chile',
        'evalua': (
            'Períodos hoy, semana, semana_anterior, mes, mes específico (?mes=), rango (?fecha_desde/&fecha_hasta) '
            'y todas en zona America/Santiago; cambio de semana nocturno UTC vs CLT, combinación con mecánico/búsqueda '
            'y período vacío.'
        ),
    },
    {
        'clase': 'FiltrosYPaginacionCatalogosTests',
        'archivo': 'test/backend/test_filtros_y_paginacion_catalogos.py',
        'titulo': 'Filtros detallados y paginación (10/hoja) en Clientes y Vehículos',
        'evalua': (
            'Paginación estricta de máximo 10 registros por hoja y filtros combinables por nombre, RUT, '
            'teléfono, patente, marca, modelo, año, propietario y estado (activo/deshabilitado).'
        ),
    },
    {
        'clase': 'UsuariosYLoginTests',
        'archivo': 'test/backend/test_usuarios_y_login.py',
        'titulo': 'Login real, tokens y baja lógica de personal',
        'evalua': (
            'Inicio de sesión contra auth_user + PerfilUsuario, emisión de token DRF, consulta de /api/sesion/, '
            'revocación en /api/logout/ y bloqueo inmediato de acceso al deshabilitar la cuenta.'
        ),
    },
]

SUITES_FRONTEND = [
    {
        'archivo': 'fechasChile.test.mjs',
        'ruta': 'test/frontend/fechasChile.test.mjs',
        'titulo': 'Filtros de fecha en hora de Chile (Frontend)',
        'evalua': (
            'Evaluación de Hoy, Esta semana, Semana anterior, Este mes, Mes específico y Rango de fechas '
            'en America/Santiago, cambio de semana domingo 23:30 vs lunes 00:30 CLT, cruce de mes y período vacío.'
        ),
    },
    {
        'archivo': 'validaciones.test.mjs',
        'ruta': 'test/frontend/validaciones.test.mjs',
        'titulo': 'Validaciones y límites de entrada (Frontend)',
        'evalua': (
            'Recorte y validación al escribir y pegar (+1 carácter) en RUT (12), teléfono (15), patente (8), '
            'nombre completo (100+100) y rechazo de RUTs con dígitos repetidos (00.000.000-0, 11.111.111-1).'
        ),
    },
    {
        'archivo': 'busquedaNuevaOT.test.mjs',
        'ruta': 'test/frontend/busquedaNuevaOT.test.mjs',
        'titulo': 'Helpers de búsqueda y precarga en Nueva OT (Frontend)',
        'evalua': (
            'Distinción entre RUT/nombre y patente/marca, precarga al pulsar Crear cliente o Registrar vehículo '
            'conservando los demás campos de la OT, y cálculo de páginas.'
        ),
    },
    {
        'archivo': 'paginacionCatalogos.test.mjs',
        'ruta': 'test/frontend/paginacionCatalogos.test.mjs',
        'titulo': 'Paginación de catálogos Clientes y Vehículos (Frontend)',
        'evalua': (
            'Límite máximo de 10 registros por hoja, cálculo de rangos visibles (desde–hasta) y '
            'ventana compacta de navegación entre hojas.'
        ),
    },
]


def _separador(char='=', ancho=78):
    print(char * ancho)


def ejecutar_backend():
    _separador('=')
    print("  1. PRUEBAS DE BACKEND (Django + DRF en base SQLite temporal en memoria)")
    _separador('=')

    inicio = time.perf_counter()
    proc = subprocess.run(
        [str(PYTHON_EXE), 'manage.py', 'test', 'taller', '-v', '2'],
        cwd=str(BACKEND_DIR),
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
    )
    duracion = time.perf_counter() - inicio
    salida = f"{proc.stdout}\n{proc.stderr}"

    # Parsear líneas de resultado de Django test runner (-v 2)
    patron_test = re.compile(
        r'^(test_[a-zA-Z0-9_]+)\s+\([^)]*\.([A-Za-z0-9_]+)\.test_[a-zA-Z0-9_]+\)'
    )
    patron_estado = re.compile(r'\.\.\.\s+(ok|FAIL|ERROR|skipped.*)$')

    resultados_por_clase = {s['clase']: [] for s in SUITES_BACKEND}
    clase_actual = None
    nombre_actual = None

    for linea in salida.splitlines():
        m_test = patron_test.search(linea)
        if m_test:
            nombre_actual = m_test.group(1)
            clase_actual = m_test.group(2)
            m_est = patron_estado.search(linea)
            if m_est:
                resultados_por_clase.setdefault(clase_actual, []).append((nombre_actual, m_est.group(1)))
                clase_actual = None
                nombre_actual = None
            continue

        if nombre_actual and clase_actual:
            m_est = patron_estado.search(linea)
            if m_est:
                resultados_por_clase.setdefault(clase_actual, []).append((nombre_actual, m_est.group(1)))
                clase_actual = None
                nombre_actual = None

    total = 0
    ok_total = 0
    fallos_total = 0

    for idx, suite in enumerate(SUITES_BACKEND, start=1):
        items = resultados_por_clase.get(suite['clase'], [])
        ok_suite = sum(1 for _, est in items if est == 'ok')
        fail_suite = len(items) - ok_suite
        total += len(items)
        ok_total += ok_suite
        fallos_total += fail_suite
        estado_txt = 'OK' if (len(items) > 0 and fail_suite == 0) else 'FALLO'

        print(f"\n[BACKEND {idx}/{len(SUITES_BACKEND)}] {suite['titulo']} ({suite['clase']}) -> [{estado_txt}]")
        print(f"  Archivo   : {suite['archivo']}")
        print(f"  Qué evalúa: {suite['evalua']}")
        print(f"  Resultado : {ok_suite}/{len(items)} pruebas OK")
        for test_name, est in items:
            etiqueta = 'OK' if est == 'ok' else est.upper()
            print(f"    [{etiqueta}] {test_name}")

    print(f"\nTiempo total backend: {duracion:.2f}s (código salida: {proc.returncode})")
    if proc.returncode != 0:
        print("\n--- Salida de error del backend ---")
        print(salida[-2500:])

    return {
        'ok': proc.returncode == 0 and fallos_total == 0 and total > 0,
        'total': total,
        'passed': ok_total,
        'failed': fallos_total,
        'modulos': len(SUITES_BACKEND),
        'duracion': duracion,
    }


def ejecutar_frontend():
    _separador('=')
    print("  2. PRUEBAS DE FRONTEND (Node.js test runner sobre utilidades React)")
    _separador('=')

    total = 0
    ok_total = 0
    fallos_total = 0
    todo_ok = True
    inicio_global = time.perf_counter()

    patron_item = re.compile(r'^\s*(✔|✖|ok\s+\d+|not ok\s+\d+)\s+(.+?)(?:\s+\([\d.]+ms\))?$')

    for idx, suite in enumerate(SUITES_FRONTEND, start=1):
        ruta_abs = FRONTEND_TESTS_DIR / suite['archivo']
        inicio = time.perf_counter()
        proc = subprocess.run(
            ['node', '--test', str(ruta_abs)],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
        )
        dur = time.perf_counter() - inicio
        salida = f"{proc.stdout}\n{proc.stderr}"

        items = []
        for linea in salida.splitlines():
            m = patron_item.match(linea)
            if m:
                simbolo = m.group(1)
                nombre = m.group(2).strip()
                es_ok = simbolo.startswith('✔') or simbolo.startswith('ok')
                items.append((nombre, 'OK' if es_ok else 'FAIL'))

        ok_suite = sum(1 for _, est in items if est == 'OK')
        fail_suite = len(items) - ok_suite
        total += len(items)
        ok_total += ok_suite
        fallos_total += fail_suite
        suite_ok = proc.returncode == 0 and fail_suite == 0 and len(items) > 0
        if not suite_ok:
            todo_ok = False

        print(f"\n[FRONTEND {idx}/{len(SUITES_FRONTEND)}] {suite['titulo']} -> [{'OK' if suite_ok else 'FALLO'}]")
        print(f"  Archivo   : {suite['ruta']}")
        print(f"  Qué evalúa: {suite['evalua']}")
        print(f"  Resultado : {ok_suite}/{len(items)} pruebas OK ({dur:.2f}s)")
        for nombre, est in items:
            print(f"    [{est}] {nombre}")

        if not suite_ok:
            print("  --- Salida de error ---")
            print(salida[-1500:])

    duracion = time.perf_counter() - inicio_global
    print(f"\nTiempo total frontend: {duracion:.2f}s")

    return {
        'ok': todo_ok,
        'total': total,
        'passed': ok_total,
        'failed': fallos_total,
        'modulos': len(SUITES_FRONTEND),
        'duracion': duracion,
    }


def main(argv=None):
    args = set(argv if argv is not None else sys.argv[1:])
    solo_backend = '--solo-backend' in args
    solo_frontend = '--solo-frontend' in args

    _separador('=')
    print("  TECNIMOTOR — SUITE DE PRUEBAS AUTOMATIZADAS (BACKEND Y FRONTEND)")
    print(f"  Fecha ejecución: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    _separador('=')
    print()

    res_back = None
    res_front = None

    if not solo_frontend:
        res_back = ejecutar_backend()
        print()

    if not solo_backend:
        res_front = ejecutar_frontend()
        print()

    _separador('=')
    print("  RESUMEN FINAL DE PRUEBAS — TECNIMOTOR")
    _separador('=')
    total_general = 0
    ok_general = 0
    exito_global = True

    if res_back is not None:
        total_general += res_back['total']
        ok_general += res_back['passed']
        exito_global = exito_global and res_back['ok']
        etiqueta = 'APROBADO' if res_back['ok'] else 'CON FALLOS'
        print(
            f"  Backend  : {res_back['passed']}/{res_back['total']} OK "
            f"({res_back['modulos']} módulos, {res_back['duracion']:.2f}s) -> [{etiqueta}]"
        )

    if res_front is not None:
        total_general += res_front['total']
        ok_general += res_front['passed']
        exito_global = exito_global and res_front['ok']
        etiqueta = 'APROBADO' if res_front['ok'] else 'CON FALLOS'
        print(
            f"  Frontend : {res_front['passed']}/{res_front['total']} OK "
            f"({res_front['modulos']} módulos, {res_front['duracion']:.2f}s) -> [{etiqueta}]"
        )

    _separador('-')
    estado_final = 'TODAS LAS PRUEBAS PASARON' if exito_global else 'EXISTEN PRUEBAS FALLIDAS'
    print(f"  TOTAL    : {ok_general}/{total_general} OK -> [{estado_final}]")
    _separador('=')

    return 0 if exito_global else 1


if __name__ == '__main__':
    raise SystemExit(main())
