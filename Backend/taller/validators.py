import re
from django.core.exceptions import ValidationError


def limpiar_rut(rut_str: str) -> str:
    if not rut_str:
        return ""
    return re.sub(r'[^0-9kK]', '', str(rut_str)).upper()


def es_busqueda_rut(texto: str) -> bool:
    """Retorna True solo si el texto parece un RUT (o fragmento numérico de RUT), no una patente o nombre."""
    valor = str(texto or '').strip()
    if not valor:
        return False
    return bool(re.fullmatch(r'[0-9.\-kK\s]+', valor) and any(ch.isdigit() for ch in valor))


def normalizar_rut(rut_str: str) -> str:
    """Devuelve el RUT en formato canónico con puntos y guion (ej: 12.345.678-5)."""
    limpio = limpiar_rut(rut_str)
    if len(limpio) < 2:
        return str(rut_str or '').strip().upper()
    cuerpo, dv = limpio[:-1], limpio[-1]
    if not cuerpo.isdigit():
        return str(rut_str or '').strip().upper()
    return f"{int(cuerpo):,}".replace(',', '.') + f"-{dv}"


def calcular_dv_modulo11(cuerpo: str) -> str:
    suma = 0
    multiplo = 2
    for digito in reversed(cuerpo):
        suma += int(digito) * multiplo
        multiplo = 2 if multiplo == 7 else multiplo + 1
    resto = 11 - (suma % 11)
    if resto == 11:
        return '0'
    if resto == 10:
        return 'K'
    return str(resto)


def validar_rut_chileno(value: str):
    """
    Valida formato y dígito verificador (algoritmo Módulo 11) de un RUT chileno.
    """
    if not value:
        return

    rut_raw = str(value).strip().upper()
    if not re.match(r'^\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]$', rut_raw):
        raise ValidationError(
            'Formato de RUT chileno inválido (ej: 12.345.678-5 o 12345678-5).'
        )

    limpio = limpiar_rut(rut_raw)
    if len(limpio) < 8 or len(limpio) > 9:
        raise ValidationError('El RUT debe tener entre 7 y 8 dígitos más dígito verificador.')

    cuerpo, dv_ingresado = limpio[:-1], limpio[-1]
    if not cuerpo.isdigit() or len(set(cuerpo)) == 1:
        raise ValidationError('El cuerpo del RUT ingresado no es válido.')

    dv_esperado = calcular_dv_modulo11(cuerpo)
    if dv_ingresado != dv_esperado:
        raise ValidationError(
            f'RUT inválido: el dígito verificador no corresponde (debería terminar en -{dv_esperado}).'
        )


def validar_telefono_numerico(value: str):
    """
    Impide letras o símbolos inválidos en el teléfono. Solo permite '+' opcional al inicio y 8 a 15 dígitos.
    """
    if not value or not str(value).strip():
        raise ValidationError('El teléfono de contacto del cliente es obligatorio.')
    tel = str(value).strip()
    if not re.match(r'^\+?\d{8,15}$', tel):
        raise ValidationError(
            'El teléfono solo puede contener números y un "+" opcional al inicio (8 a 15 dígitos, sin letras).'
        )