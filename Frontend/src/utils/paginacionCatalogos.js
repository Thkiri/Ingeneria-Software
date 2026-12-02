export const ITEMS_POR_PAGINA_CATALOGO = 10;

/**
 * Calcula el rango visible (desde, hasta) y total de hojas para una página dada.
 */
export function calcularRangoPagina(pagina, pageSize, totalRegistros, cantidadActual = null) {
  const total = Math.max(0, Number(totalRegistros) || 0);
  const tam = Math.max(1, Number(pageSize) || ITEMS_POR_PAGINA_CATALOGO);
  const totalPaginas = Math.max(1, Math.ceil(total / tam));
  const paginaSegura = Math.min(Math.max(1, Number(pagina) || 1), totalPaginas);

  if (total === 0) {
    return {
      pagina: 1,
      totalPaginas: 1,
      desde: 0,
      hasta: 0,
      total: 0,
    };
  }

  const desde = (paginaSegura - 1) * tam + 1;
  const hasta =
    cantidadActual !== null
      ? Math.min(total, desde + Math.max(0, cantidadActual) - 1)
      : Math.min(total, paginaSegura * tam);

  return {
    pagina: paginaSegura,
    totalPaginas,
    desde,
    hasta,
    total,
  };
}

/**
 * Devuelve una ventana compacta de números de hoja (máximo 5 botones) centrada en la página actual.
 */
export function obtenerPaginasVisibles(paginaActual, totalPaginas, maxBotones = 5) {
  const total = Math.max(1, Number(totalPaginas) || 1);
  const actual = Math.min(Math.max(1, Number(paginaActual) || 1), total);
  const limite = Math.max(1, Number(maxBotones) || 5);

  if (total <= limite) {
    return Array.from({ length: total }, (_, idx) => idx + 1);
  }

  const mitad = Math.floor(limite / 2);
  let inicio = Math.max(1, actual - mitad);
  let fin = inicio + limite - 1;
  if (fin > total) {
    fin = total;
    inicio = Math.max(1, fin - limite + 1);
  }

  return Array.from({ length: fin - inicio + 1 }, (_, idx) => inicio + idx);
}
