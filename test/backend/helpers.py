from django.contrib.auth.models import User
from rest_framework.test import APIClient

from taller.models import PerfilUsuario


def crear_usuario_con_rol(
    username,
    rol,
    password='claveTest2026',
    first_name='',
    last_name='',
    tarifa_hora=0,
    is_superuser=False,
    crear_perfil=True,
):
    """Crea un usuario de prueba con su PerfilUsuario asociado."""
    user = User.objects.create_user(
        username=username,
        password=password,
        first_name=first_name or username,
        last_name=last_name or 'Test',
        is_superuser=is_superuser,
        is_staff=is_superuser,
    )
    if crear_perfil and rol is not None:
        PerfilUsuario.objects.create(
            usuario=user,
            rol=rol,
            tarifa_hora=tarifa_hora,
        )
    return user


def cliente_autenticado(username, password='claveTest2026'):
    """Inicia sesión real vía POST /api/login/ y devuelve un APIClient con Authorization: Token."""
    client = APIClient()
    res = client.post('/api/login/', {'username': username, 'password': password}, format='json')
    assert res.status_code == 200, f"Falló login de prueba para {username}: {res.status_code} {res.data}"
    token = res.data['token']
    client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
    return client, token
