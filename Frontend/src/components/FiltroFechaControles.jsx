import React from 'react';
import {
  OPCIONES_FILTRO_FECHA,
  normalizarFiltroFecha,
  obtenerMesActualChile,
  esRangoFechasInvertido,
} from '../utils/fechasChile';

/**
 * Selector principal de período de fecha de ingreso (para colocar dentro de .filter-bar).
 */
export function SelectFechaIngreso({ filtroFecha, onChange }) {
  const norm = normalizarFiltroFecha(filtroFecha);

  const handleTipoChange = (nuevoTipo) => {
    if (nuevoTipo === 'mes_especifico') {
      onChange({
        ...norm,
        tipo: nuevoTipo,
        mes: norm.mes || obtenerMesActualChile(),
      });
      return;
    }
    onChange({
      ...norm,
      tipo: nuevoTipo,
    });
  };

  return (
    <div className="filter-group">
      <label>Fecha de ingreso</label>
      <select
        className="input-control"
        value={norm.tipo}
        onChange={(e) => handleTipoChange(e.target.value)}
      >
        {OPCIONES_FILTRO_FECHA.map((op) => (
          <option key={op.value} value={op.value}>{op.label}</option>
        ))}
      </select>
    </div>
  );
}

/**
 * Fila secundaria condicional dentro de .filter-bar para Mes específico o Rango Desde/Hasta.
 */
export function PanelFechaDetalle({ filtroFecha, onChange }) {
  const norm = normalizarFiltroFecha(filtroFecha);

  if (norm.tipo !== 'mes_especifico' && norm.tipo !== 'rango') {
    return null;
  }

  const rangoInvertido = esRangoFechasInvertido(norm);

  return (
    <div
      style={{
        gridColumn: '1 / -1',
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'end',
        gap: '14px',
        paddingTop: '12px',
        borderTop: '1px solid #F1F5F9',
      }}
    >
      {norm.tipo === 'mes_especifico' && (
        <div className="filter-group" style={{ minWidth: '220px' }}>
          <label>Mes y año (Hora de Chile)</label>
          <input
            type="month"
            className="input-control"
            value={norm.mes}
            onChange={(e) => onChange({ ...norm, mes: e.target.value })}
          />
        </div>
      )}

      {norm.tipo === 'rango' && (
        <>
          <div className="filter-group" style={{ minWidth: '185px' }}>
            <label>Desde</label>
            <input
              type="date"
              className="input-control"
              value={norm.desde}
              onChange={(e) => onChange({ ...norm, desde: e.target.value })}
            />
          </div>

          <div className="filter-group" style={{ minWidth: '185px' }}>
            <label>Hasta</label>
            <input
              type="date"
              className="input-control"
              value={norm.hasta}
              onChange={(e) => onChange({ ...norm, hasta: e.target.value })}
            />
          </div>

          <div style={{ fontSize: '12px', color: rangoInvertido ? '#991B1B' : '#64748B', fontWeight: rangoInvertido ? 600 : 400, paddingBottom: '12px' }}>
            {rangoInvertido
              ? 'La fecha "Desde" no puede ser posterior a "Hasta".'
              : 'Usa la misma fecha en ambos campos para buscar un día específico.'}
          </div>
        </>
      )}
    </div>
  );
}
