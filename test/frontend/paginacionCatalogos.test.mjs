import test from 'node:test';
import assert from 'node:assert/strict';

import {
  ITEMS_POR_PAGINA_CATALOGO,
  calcularRangoPagina,
  obtenerPaginasVisibles,
} from '../../Frontend/src/utils/paginacionCatalogos.js';

test('ITEMS_POR_PAGINA_CATALOGO fija un máximo estricto de 10 elementos por hoja', () => {
  assert.equal(ITEMS_POR_PAGINA_CATALOGO, 10);
});

test('calcularRangoPagina calcula correctamente rangos y total de hojas para 10 por página', () => {
  assert.deepEqual(calcularRangoPagina(1, 10, 0, 0), {
    pagina: 1,
    totalPaginas: 1,
    desde: 0,
    hasta: 0,
    total: 0,
  });

  assert.deepEqual(calcularRangoPagina(1, 10, 23, 10), {
    pagina: 1,
    totalPaginas: 3,
    desde: 1,
    hasta: 10,
    total: 23,
  });

  assert.deepEqual(calcularRangoPagina(3, 10, 23, 3), {
    pagina: 3,
    totalPaginas: 3,
    desde: 21,
    hasta: 23,
    total: 23,
  });
});

test('obtenerPaginasVisibles genera una ventana compacta de hojas centrada en la actual', () => {
  assert.deepEqual(obtenerPaginasVisibles(1, 3), [1, 2, 3]);
  assert.deepEqual(obtenerPaginasVisibles(1, 8, 5), [1, 2, 3, 4, 5]);
  assert.deepEqual(obtenerPaginasVisibles(4, 8, 5), [2, 3, 4, 5, 6]);
  assert.deepEqual(obtenerPaginasVisibles(8, 8, 5), [4, 5, 6, 7, 8]);
});
