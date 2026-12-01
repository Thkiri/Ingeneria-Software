export function formatearRut(valor) {
  const limpio = String(valor || '').replace(/[^0-9kK]/g, '').toUpperCase();
  if (limpio.length <= 1) return limpio;

  const cuerpo = limpio.slice(0, -1);
  const dv = limpio.slice(-1);
  const cuerpoFormateado = cuerpo.replace(/\B(?=(\d{3})+(?!\d))/g, '.');

  return `${cuerpoFormateado}-${dv}`;
}

export function validarRutChileno(valor) {
  const rut = String(valor || '').replace(/\./g, '').replace(/-/g, '').trim().toUpperCase();

  if (!/^\d{7,8}[0-9K]$/.test(rut)) {
    return {
      valido: false,
      mensaje: 'El formato del RUT no es válido (ej: 12.345.678-9 o 12345678-9).',
    };
  }

  const cuerpo = rut.slice(0, -1);
  const dvIngresado = rut.slice(-1);

  let suma = 0;
  let multiplicador = 2;
  for (let i = cuerpo.length - 1; i >= 0; i--) {
    suma += parseInt(cuerpo[i], 10) * multiplicador;
    multiplicador = multiplicador === 7 ? 2 : multiplicador + 1;
  }

  const resto = 11 - (suma % 11);
  let dvEsperado;
  if (resto === 11) dvEsperado = '0';
  else if (resto === 10) dvEsperado = 'K';
  else dvEsperado = String(resto);

  if (dvIngresado !== dvEsperado) {
    return {
      valido: false,
      mensaje: 'El dígito verificador del RUT no es válido.',
    };
  }

  return { valido: true, mensaje: '' };
}

export function limpiarTelefono(valor) {
  return String(valor || '').replace(/\D/g, '').slice(0, 15);
}

export function validarTelefonoNumerico(valor) {
  const telefono = String(valor || '').trim();

  if (!/^\d{8,15}$/.test(telefono)) {
    return {
      valido: false,
      mensaje: 'El teléfono debe contener solo números (entre 8 y 15 dígitos).',
    };
  }

  return { valido: true, mensaje: '' };
}
