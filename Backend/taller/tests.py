"""
Punto de entrada de pruebas de Django para la app `taller`.
Las pruebas independientes están organizadas por dominio en `<repo>/test/backend/`.
"""
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from test.backend.test_baja_logica_clientes_vehiculos import BajaLogicaClientesVehiculosTests  # noqa: E402, F401
from test.backend.test_busqueda_nueva_ot import BusquedaNuevaOTTests  # noqa: E402, F401
from test.backend.test_filtros_fecha_chile import FiltrosFechaChileTests  # noqa: E402, F401
from test.backend.test_filtros_y_paginacion_catalogos import FiltrosYPaginacionCatalogosTests  # noqa: E402, F401
from test.backend.test_flujo_ot_y_cobros import FlujoOTYCobrosTests  # noqa: E402, F401
from test.backend.test_longitudes_campos import LongitudesCamposTests  # noqa: E402, F401
from test.backend.test_permisos_api import PermisosAPITests  # noqa: E402, F401
from test.backend.test_usuarios_y_login import UsuariosYLoginTests  # noqa: E402, F401
