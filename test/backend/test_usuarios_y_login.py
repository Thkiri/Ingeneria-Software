from django.test import TestCase
from rest_framework.test import APIClient

from taller.models import PerfilUsuario
from test.backend.helpers import cliente_autenticado, crear_usuario_con_rol


class UsuariosYLoginTests(TestCase):
    """Pruebas de autenticación real contra Django, emisión/revocación de token y baja lógica de personal."""

    def setUp(self):
        crear_usuario_con_rol('jefe.login', PerfilUsuario.Rol.JEFE_TALLER)
        self.client, _ = cliente_autenticado('jefe.login')
        self.anon_client = APIClient()

    def test_login_real_usuarios_creados_y_deshabilitados(self):
        """Permite iniciar sesión a usuarios creados en /api/usuarios/, emite token válido y bloquea cuentas deshabilitadas."""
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

        res_ok = self.anon_client.post('/api/login/', {'username': 'nuevo.mec', 'password': 'claveSegura2026'}, format='json')
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.data['username'], 'nuevo.mec')
        self.assertEqual(res_ok.data['rol'], 'MECANICO')
        self.assertEqual(res_ok.data['vistaInicial'], 'mecanico-ordenes')
        self.assertTrue(res_ok.data.get('token'))

        # Verificar que el token autentica /api/sesion/ y que logout lo revoca
        mec_client = APIClient()
        mec_client.credentials(HTTP_AUTHORIZATION=f"Token {res_ok.data['token']}")
        res_ses = mec_client.get('/api/sesion/')
        self.assertEqual(res_ses.status_code, 200)
        self.assertEqual(res_ses.data['username'], 'nuevo.mec')

        res_logout = mec_client.post('/api/logout/')
        self.assertEqual(res_logout.status_code, 200)
        self.assertEqual(mec_client.get('/api/sesion/').status_code, 401)

        res_bad = self.anon_client.post('/api/login/', {'username': 'nuevo.mec', 'password': 'otra'}, format='json')
        self.assertEqual(res_bad.status_code, 401)

        # Re-login y deshabilitación -> revoca el token activo y bloquea nuevo login
        res_relogin = self.anon_client.post('/api/login/', {'username': 'nuevo.mec', 'password': 'claveSegura2026'}, format='json')
        self.assertEqual(res_relogin.status_code, 200)
        mec_client.credentials(HTTP_AUTHORIZATION=f"Token {res_relogin.data['token']}")

        self.client.delete(f'/api/usuarios/{u_id}/')
        self.assertEqual(mec_client.get('/api/sesion/').status_code, 401)
        res_off = self.anon_client.post('/api/login/', {'username': 'nuevo.mec', 'password': 'claveSegura2026'}, format='json')
        self.assertEqual(res_off.status_code, 403)
