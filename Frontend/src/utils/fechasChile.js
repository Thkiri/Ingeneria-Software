export const ZONA_HORARIA_CHILE = 'America/Santiago';

export const OPCIONES_FILTRO_FECHA = [
  { value: 'todas', label: 'Todas las fechas' },
  { value: 'hoy', label: 'Hoy' },
  { value: 'semana', label: 'Esta semana' },
  { value: 'semana_anterior', label: 'Semana anterior' },
  { value: 'mes', label: 'Este mes' },
  { value: 'mes_especifico', label: 'Mes específico' },
  { value: 'rango', label: 'Rango de fechas' },
];

export const FILTRO_FECHA_INICIAL = {
  tipo: 'todas',
  mes: '',
  desde: '',
  hasta: '',
};

const REGEX_FECHA_SOLA = /^(\d{4})-(\d{2})-(\d{2})$/;
const REGEX_MES_ANIO = /^(\d{4})-(\d{2})$/;

const NOMBRES_MESES = [
  'Enero',
  'Febrero',
  'Marzo',
  'Abril',
  'Mayo',
  'Junio',
  'Julio',
  'Agosto',
  'Septiembre',
  'Octubre',
  'Noviembre',
  'Diciembre',
];

/**
 * Extrae { year, month, day } en zona horaria de Chile (America/Santiago).
 */
export function obtenerPartesFechaChile(ahora = new Date()) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: ZONA_HORARIA_CHILE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(ahora);

  const year = Number(parts.find((p) => p.type === 'year')?.value);
  const month = Number(parts.find((p) => p.type === 'month')?.value);
  const day = Number(parts.find((p) => p.type === 'day')?.value);

  return { year, month, day };
}

export function obtenerFechaHoyChileISO(ahora = new Date()) {
  const { year, month, day } = obtenerPartesFechaChile(ahora);
  return `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

export function obtenerMesActualChile(ahora = new Date()) {
  const { year, month } = obtenerPartesFechaChile(ahora);
  return `${year}-${String(month).padStart(2, '0')}`;
}

/**
 * Normaliza un valor de filtro de fecha (string simple o estado estructurado).
 */
export function normalizarFiltroFecha(filtroFecha) {
  if (!filtroFecha) return { ...FILTRO_FECHA_INICIAL };
  if (typeof filtroFecha === 'string') {
    return { ...FILTRO_FECHA_INICIAL, tipo: filtroFecha };
  }
  return {
    tipo: filtroFecha.tipo || 'todas',
    mes: filtroFecha.mes || '',
    desde: filtroFecha.desde || '',
    hasta: filtroFecha.hasta || '',
  };
}

/**
 * Parsea la fecha de ingreso de una OT ("YYYY-MM-DD" o timestamp ISO) a partes calendario
 * en hora de Chile sin verse afectada por la zona horaria local del navegador.
 */
export function parsearFechaIngresoChile(fechaStr) {
  if (!fechaStr) return null;

  if (fechaStr instanceof Date) {
    if (Number.isNaN(fechaStr.getTime())) return null;
    return obtenerPartesFechaChile(fechaStr);
  }

  const texto = String(fechaStr).trim();
  const match = REGEX_FECHA_SOLA.exec(texto);
  if (match) {
    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const check = new Date(Date.UTC(year, month - 1, day));
    if (
      check.getUTCFullYear() !== year ||
      check.getUTCMonth() !== month - 1 ||
      check.getUTCDate() !== day
    ) {
      return null;
    }
    return { year, month, day };
  }

  const parsed = new Date(texto);
  if (Number.isNaN(parsed.getTime())) return null;
  return obtenerPartesFechaChile(parsed);
}

function aTimestampCalendarioUTC({ year, month, day }) {
  return Date.UTC(year, month - 1, day);
}

/**
 * Calcula el rango calendario [inicioUTC, finUTC] (inclusivo) en hora de Chile.
 * Un límite en null significa sin cota por ese extremo.
 * Si el rango es inválido (ej. desde > hasta), retorna { inicio: 1, fin: 0 } (vacío).
 */
export function obtenerRangoPeriodoChile(filtroFecha, ahora = new Date()) {
  const { tipo, mes, desde, hasta } = normalizarFiltroFecha(filtroFecha);

  if (!tipo || tipo === 'todas') {
    return { inicio: null, fin: null };
  }

  const hoy = obtenerPartesFechaChile(ahora);
  const hoyUTC = aTimestampCalendarioUTC(hoy);

  if (tipo === 'hoy') {
    return { inicio: hoyUTC, fin: hoyUTC };
  }

  if (tipo === 'semana' || tipo === 'semana_anterior') {
    const diaSemanaUTC = new Date(hoyUTC).getUTCDay(); // 0=Dom, 1=Lun, ..., 6=Sab
    const diasDesdeLunes = (diaSemanaUTC + 6) % 7;
    const desplazamiento = tipo === 'semana_anterior' ? -7 : 0;
    const inicio = Date.UTC(hoy.year, hoy.month - 1, hoy.day - diasDesdeLunes + desplazamiento);
    const fin = Date.UTC(hoy.year, hoy.month - 1, hoy.day - diasDesdeLunes + desplazamiento + 6);
    return { inicio, fin };
  }

  if (tipo === 'mes') {
    const inicio = Date.UTC(hoy.year, hoy.month - 1, 1);
    const fin = Date.UTC(hoy.year, hoy.month, 0);
    return { inicio, fin };
  }

  if (tipo === 'mes_especifico') {
    const match = REGEX_MES_ANIO.exec(String(mes).trim());
    if (!match) {
      return { inicio: null, fin: null };
    }
    const year = Number(match[1]);
    const month = Number(match[2]);
    if (month < 1 || month > 12) {
      return { inicio: 1, fin: 0 };
    }
    const inicio = Date.UTC(year, month - 1, 1);
    const fin = Date.UTC(year, month, 0);
    return { inicio, fin };
  }

  if (tipo === 'rango') {
    const partesDesde = desde ? parsearFechaIngresoChile(desde) : null;
    const partesHasta = hasta ? parsearFechaIngresoChile(hasta) : null;
    const inicio = partesDesde ? aTimestampCalendarioUTC(partesDesde) : null;
    const fin = partesHasta ? aTimestampCalendarioUTC(partesHasta) : null;
    if (inicio !== null && fin !== null && inicio > fin) {
      return { inicio: 1, fin: 0 };
    }
    return { inicio, fin };
  }

  return { inicio: null, fin: null };
}

/**
 * Indica si un filtro de rango tiene fechas invertidas (desde > hasta).
 */
export function esRangoFechasInvertido(filtroFecha) {
  const { tipo, desde, hasta } = normalizarFiltroFecha(filtroFecha);
  if (tipo !== 'rango' || !desde || !hasta) return false;
  const pDesde = parsearFechaIngresoChile(desde);
  const pHasta = parsearFechaIngresoChile(hasta);
  if (!pDesde || !pHasta) return false;
  return aTimestampCalendarioUTC(pDesde) > aTimestampCalendarioUTC(pHasta);
}

/**
 * Indica si el filtro de fecha tiene una restricción activa (para badges/etiquetas).
 */
export function tieneFiltroFechaActivo(filtroFecha) {
  const { tipo, mes, desde, hasta } = normalizarFiltroFecha(filtroFecha);
  if (tipo === 'todas') return false;
  if (tipo === 'mes_especifico') return Boolean(mes);
  if (tipo === 'rango') return Boolean(desde || hasta);
  return true;
}

/**
 * Indica si la fecha de ingreso de una OT pertenece al período seleccionado en hora de Chile.
 */
export function cumpleFiltroFechaChile(fechaIngreso, filtroFecha, ahora = new Date()) {
  const norm = normalizarFiltroFecha(filtroFecha);
  if (!norm.tipo || norm.tipo === 'todas') return true;

  const { inicio, fin } = obtenerRangoPeriodoChile(norm, ahora);
  if (inicio === null && fin === null) return true;

  const partesOrden = parsearFechaIngresoChile(fechaIngreso);
  if (!partesOrden) return false;

  const tsOrden = aTimestampCalendarioUTC(partesOrden);
  if (inicio !== null && tsOrden < inicio) return false;
  if (fin !== null && tsOrden > fin) return false;
  return true;
}

export function obtenerEtiquetaPeriodo(filtroFecha) {
  const { tipo, mes, desde, hasta } = normalizarFiltroFecha(filtroFecha);

  if (tipo === 'mes_especifico' && mes) {
    const match = REGEX_MES_ANIO.exec(mes.trim());
    if (match) {
      const anio = Number(match[1]);
      const mesIdx = Number(match[2]) - 1;
      const nombreMes = NOMBRES_MESES[mesIdx] || match[2];
      return `${nombreMes} ${anio}`;
    }
  }

  if (tipo === 'rango') {
    if (desde && hasta) return desde === hasta ? `Día ${desde}` : `${desde} al ${hasta}`;
    if (desde) return `Desde ${desde}`;
    if (hasta) return `Hasta ${hasta}`;
    return 'Rango de fechas';
  }

  return OPCIONES_FILTRO_FECHA.find((op) => op.value === tipo)?.label || 'Todas las fechas';
}

export function obtenerHoraActualChile(ahora = new Date()) {
  return ahora.toLocaleTimeString('es-CL', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: ZONA_HORARIA_CHILE,
  });
}
