import { formatearRut, limpiarPatente } from './validaciones.js';

/**
 * Determina si un texto de búsqueda corresponde probablemente a un RUT chileno
 * (contiene dígitos y solo caracteres propios de un RUT: dígitos, puntos, guion y K).
 */
export function pareceRut(texto) {
  const valor = String(texto || '').trim();
  if (!valor) return false;
  return /\d/.test(valor) && /^[0-9.\-kK\s]+$/.test(valor);
}

/**
 * Determina si un texto de búsqueda corresponde probablemente a una patente chilena
 * (sin espacios internos salvo guiones, entre 4 y 8 alfanuméricos y contiene al menos un dígito).
 */
export function parecePatente(texto) {
  const valor = String(texto || '').trim();
  if (!valor || /\s/.test(valor)) return false;
  const limpia = limpiarPatente(valor);
  return limpia.length >= 4 && limpia.length <= 8 && /\d/.test(limpia) && /^[A-Z0-9-]+$/.test(valor.toUpperCase());
}

/**
 * Prepara los campos del cliente al pasar a "Crear cliente" conservando todo lo ya escrito en la OT.
 */
export function construirPrefillCliente(terminoBusqueda, formActual) {
  const termino = String(terminoBusqueda || '').trim();
  if (!termino) return { ...formActual };

  if (pareceRut(termino)) {
    return {
      ...formActual,
      rut: formActual.rut ? formActual.rut : formatearRut(termino),
    };
  }
  return {
    ...formActual,
    nombreCompleto: formActual.nombreCompleto ? formActual.nombreCompleto : termino,
  };
}

/**
 * Prepara los campos del vehículo al pasar a "Registrar vehículo" conservando todo lo ya escrito en la OT.
 */
export function construirPrefillVehiculo(terminoBusqueda, formActual) {
  const termino = String(terminoBusqueda || '').trim();
  if (!termino) return { ...formActual };

  if (parecePatente(termino)) {
    return {
      ...formActual,
      patente: formActual.patente ? formActual.patente : limpiarPatente(termino),
    };
  }
  return {
    ...formActual,
    marca: formActual.marca ? formActual.marca : termino,
  };
}

export function calcularTotalPaginas(count, pageSize) {
  const total = Number(count) || 0;
  const tam = Math.max(1, Number(pageSize) || 1);
  return Math.max(1, Math.ceil(total / tam));
}
