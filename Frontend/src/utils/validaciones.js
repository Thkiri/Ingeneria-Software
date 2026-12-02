/**
 * Longitudes máximas exactas definidas en los modelos/serializadores de Django.
 */
export const LIMITES_CAMPOS = {
  cliente: {
    rut: 12, // 8 dígitos + DV (9 útiles) + 2 puntos + 1 guion (ej: 12.345.678-5)
    rutDigitos: 9,
    nombre: 100,
    apellido: 100,
    nombreCompleto: 201, // nombre (100) + espacio + apellido (100)
    telefono: 15,
    email: 100,
  },
  vehiculo: {
    patente: 8,
    marca: 50,
    modelo: 50,
  },
  usuario: {
    username: 150,
    first_name: 150,
    last_name: 150,
    rut: 12,
    especialidad: 100,
    password: 128,
  },
  repuesto: {
    nombre_pieza: 150,
  },
  horas: {
    descripcion: 200,
  },
};

export function formatearRut(valor) {
  const limpio = String(valor || '')
    .replace(/[^0-9kK]/g, '')
    .toUpperCase()
    .slice(0, LIMITES_CAMPOS.cliente.rutDigitos);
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
      mensaje: 'El formato del RUT no es válido (ej: 12.345.678-5 o 12345678-5).',
    };
  }

  const cuerpo = rut.slice(0, -1);
  const dvIngresado = rut.slice(-1);

  if (new Set(cuerpo).size === 1) {
    return {
      valido: false,
      mensaje: 'El cuerpo del RUT ingresado no es válido.',
    };
  }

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
  return String(valor || '').replace(/\D/g, '').slice(0, LIMITES_CAMPOS.cliente.telefono);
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

export function limpiarPatente(valor) {
  return String(valor || '')
    .replace(/[^a-zA-Z0-9]/g, '')
    .toUpperCase()
    .slice(0, LIMITES_CAMPOS.vehiculo.patente);
}

/**
 * Separa un campo único "Nombre completo" en nombre y apellido y valida que ambos
 * respeten el máximo de Django (100 caracteres cada uno).
 */
export function separarYValidarNombreCompleto(valor) {
  const limpio = String(valor || '').trim();
  if (!limpio) {
    return {
      valido: false,
      nombre: '',
      apellido: '',
      mensaje: 'El nombre completo del cliente es obligatorio.',
    };
  }

  const parts = limpio.split(/\s+/);
  const nombre = parts[0] || 'Cliente';
  const apellido = parts.slice(1).join(' ') || 'General';

  if (nombre.length > LIMITES_CAMPOS.cliente.nombre) {
    return {
      valido: false,
      nombre,
      apellido,
      mensaje: `El nombre no puede superar los ${LIMITES_CAMPOS.cliente.nombre} caracteres.`,
    };
  }

  if (apellido.length > LIMITES_CAMPOS.cliente.apellido) {
    return {
      valido: false,
      nombre,
      apellido,
      mensaje: `El apellido no puede superar los ${LIMITES_CAMPOS.cliente.apellido} caracteres.`,
    };
  }

  return { valido: true, nombre, apellido, mensaje: '' };
}
