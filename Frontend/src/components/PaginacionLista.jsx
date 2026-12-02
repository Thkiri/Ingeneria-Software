import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import {
  ITEMS_POR_PAGINA_CATALOGO,
  calcularRangoPagina,
  obtenerPaginasVisibles,
} from '../utils/paginacionCatalogos';

export default function PaginacionLista({
  pagina,
  totalRegistros,
  cantidadActual,
  pageSize = ITEMS_POR_PAGINA_CATALOGO,
  etiqueta = 'registros',
  cargando = false,
  onCambiarPagina,
}) {
  const {
    pagina: paginaSegura,
    totalPaginas,
    desde,
    hasta,
    total,
  } = calcularRangoPagina(pagina, pageSize, totalRegistros, cantidadActual);

  const paginasVisibles = obtenerPaginasVisibles(paginaSegura, totalPaginas, 5);

  return (
    <div style={{
      marginTop: '16px',
      paddingTop: '14px',
      borderTop: '1px solid #E2E8F0',
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'center',
      gap: '10px',
      flexWrap: 'wrap',
    }}>
      <span style={{ fontSize: '12px', color: '#475569', fontWeight: 500 }}>
        {total === 0
          ? `0 ${etiqueta}`
          : `Mostrando ${desde}–${hasta} de ${total} ${etiqueta} (máx. ${pageSize} por hoja)`}
      </span>

      {totalPaginas > 1 && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn-secondary"
            disabled={cargando || paginaSegura <= 1}
            onClick={() => onCambiarPagina(paginaSegura - 1)}
            style={{
              height: '32px',
              padding: '0 10px',
              fontSize: '12px',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              opacity: cargando || paginaSegura <= 1 ? 0.5 : 1,
              cursor: cargando || paginaSegura <= 1 ? 'not-allowed' : 'pointer',
            }}
          >
            <ChevronLeft size={14} />
            <span>Anterior</span>
          </button>

          {paginasVisibles.map((num) => {
            const activa = num === paginaSegura;
            return (
              <button
                key={num}
                type="button"
                disabled={cargando}
                onClick={() => onCambiarPagina(num)}
                style={{
                  minWidth: '32px',
                  height: '32px',
                  padding: '0 8px',
                  borderRadius: '6px',
                  border: activa ? '1px solid var(--primary)' : '1px solid #CBD5E1',
                  background: activa ? 'var(--primary)' : '#FFFFFF',
                  color: activa ? '#FFFFFF' : '#0F172A',
                  fontSize: '12px',
                  fontWeight: 700,
                  cursor: cargando ? 'not-allowed' : 'pointer',
                }}
              >
                {num}
              </button>
            );
          })}

          <button
            type="button"
            className="btn-secondary"
            disabled={cargando || paginaSegura >= totalPaginas}
            onClick={() => onCambiarPagina(paginaSegura + 1)}
            style={{
              height: '32px',
              padding: '0 10px',
              fontSize: '12px',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              opacity: cargando || paginaSegura >= totalPaginas ? 0.5 : 1,
              cursor: cargando || paginaSegura >= totalPaginas ? 'not-allowed' : 'pointer',
            }}
          >
            <span>Siguiente</span>
            <ChevronRight size={14} />
          </button>
        </div>
      )}
    </div>
  );
}
