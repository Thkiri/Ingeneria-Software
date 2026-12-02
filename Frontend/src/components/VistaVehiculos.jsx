import React, { useState, useEffect, useCallback } from 'react';
import { Search, Car, Edit3, Power } from 'lucide-react';
import { LIMITES_CAMPOS, limpiarPatente } from '../utils/validaciones';
import { ITEMS_POR_PAGINA_CATALOGO } from '../utils/paginacionCatalogos';
import {
  getClientes,
  buscarVehiculosPaginado,
  createVehiculo,
  updateVehiculo,
  deleteVehiculo,
} from '../services/api';
import PaginacionLista from './PaginacionLista';

const BADGE_MAP = {
  ING: { label: 'Ingresada' },
  DIA: { label: 'En Diagnóstico' },
  ESP: { label: 'Espera de Repuestos' },
  REP: { label: 'En Reparación' },
  CAL: { label: 'Control de Calidad' },
  LST: { label: 'Lista para Entrega' },
  ENT: { label: 'Entregada' },
  CAN: { label: 'Cancelada' },
};

const ANIO_ACTUAL = new Date().getFullYear();

const FILTROS_INICIALES = {
  patente: '',
  marca: '',
  modelo: '',
  anio: '',
  propietario: '',
  estado: 'todos',
};

const PAGINA_VACIA = {
  results: [],
  count: 0,
  next: null,
  previous: null,
  page: 1,
  pageSize: ITEMS_POR_PAGINA_CATALOGO,
};

export default function VistaVehiculos({ ordenes = [], usuarioActual, onNuevaOT, onDataChanged }) {
  const [filtros, setFiltros] = useState(FILTROS_INICIALES);
  const [pagina, setPagina] = useState(1);
  const [refreshTick, setRefreshTick] = useState(0);
  const [vehiculosPage, setVehiculosPage] = useState(PAGINA_VACIA);
  const [cargandoLista, setCargandoLista] = useState(false);

  const [clientesActivos, setClientesActivos] = useState([]);
  const [vehiculoActivoId, setVehiculoActivoId] = useState(null);
  const [crudMsg, setCrudMsg] = useState(null);
  const [togglingActivo, setTogglingActivo] = useState(false);

  const [showNuevoVehiculo, setShowNuevoVehiculo] = useState(false);
  const [editandoVehiculo, setEditandoVehiculo] = useState(false);

  const puedeGestionarEstado =
    !usuarioActual || ['JEFE_TALLER', 'RECEPCIONISTA'].includes(usuarioActual.rol);

  const [formVehiculo, setFormVehiculo] = useState({
    patente: '',
    marca: '',
    modelo: '',
    anio: ANIO_ACTUAL,
    kilometraje: 0,
    cliente: '',
  });

  const cargarClientesActivos = useCallback(async () => {
    try {
      const data = await getClientes('', { soloActivos: true });
      setClientesActivos(data);
      return data;
    } catch (err) {
      console.error('Error cargando clientes activos:', err);
      return [];
    }
  }, []);

  // Consulta paginada (máximo 10 vehículos por hoja) con filtros detallados
  useEffect(() => {
    const controller = new AbortController();
    const tieneTexto = Boolean(
      filtros.patente.trim() ||
      filtros.marca.trim() ||
      filtros.modelo.trim() ||
      filtros.anio.trim() ||
      filtros.propietario.trim()
    );
    const espera = tieneTexto ? 250 : 0;

    setCargandoLista(true);
    const timer = setTimeout(async () => {
      try {
        const res = await buscarVehiculosPaginado({
          patente: filtros.patente,
          marca: filtros.marca,
          modelo: filtros.modelo,
          anio: filtros.anio,
          propietario: filtros.propietario,
          estado: filtros.estado,
          soloActivos: false,
          clienteActivo: false,
          page: pagina,
          pageSize: ITEMS_POR_PAGINA_CATALOGO,
          signal: controller.signal,
        });
        setVehiculosPage(res);
        if (res.results.length > 0) {
          setVehiculoActivoId((prev) =>
            res.results.some((v) => v.id === prev) ? prev : res.results[0].id
          );
        } else if (pagina > 1 && res.count > 0) {
          setPagina(1);
        }
      } catch (err) {
        if (err?.name !== 'AbortError') {
          if (err?.status === 404 && pagina > 1) {
            setPagina(1);
          } else {
            console.error('Error cargando vehículos:', err);
          }
        }
      } finally {
        if (!controller.signal.aborted) {
          setCargandoLista(false);
        }
      }
    }, espera);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [filtros, pagina, refreshTick]);

  const vehiculosEnHoja = vehiculosPage.results;
  const vehiculoSeleccionado =
    vehiculosEnHoja.find((v) => v.id === vehiculoActivoId) || vehiculosEnHoja[0] || null;

  // Para editar, incluye al dueño actual incluso si está deshabilitado
  const clientesParaEdicion = (() => {
    if (!vehiculoSeleccionado?.cliente_detalle) return clientesActivos;
    const dueno = vehiculoSeleccionado.cliente_detalle;
    if (clientesActivos.some((c) => c.id === dueno.id)) return clientesActivos;
    return [dueno, ...clientesActivos];
  })();

  const ordenesDelVehiculo = vehiculoSeleccionado
    ? ordenes.filter((o) => o.vehiculo === vehiculoSeleccionado.id)
    : [];

  const actualizarFiltro = (campo, valor) => {
    setFiltros((prev) => ({ ...prev, [campo]: valor }));
    setPagina(1);
  };

  const limpiarFiltros = () => {
    setFiltros(FILTROS_INICIALES);
    setPagina(1);
  };

  const recargarLista = () => setRefreshTick((n) => n + 1);

  const handleAbrirNuevoVehiculo = async () => {
    if (showNuevoVehiculo) {
      setShowNuevoVehiculo(false);
      return;
    }
    const listaActivos = clientesActivos.length > 0 ? clientesActivos : await cargarClientesActivos();
    setEditandoVehiculo(false);
    setFormVehiculo({
      patente: '',
      marca: '',
      modelo: '',
      anio: ANIO_ACTUAL,
      kilometraje: 0,
      cliente: listaActivos[0]?.id ?? '',
    });
    setShowNuevoVehiculo(true);
  };

  const handleCrearVehiculo = async (e) => {
    e.preventDefault();
    setCrudMsg(null);
    if (!formVehiculo.cliente) {
      setCrudMsg({ type: 'error', text: 'Selecciona el cliente propietario del vehículo.' });
      return;
    }
    try {
      const creado = await createVehiculo({
        patente: formVehiculo.patente.trim().toUpperCase(),
        marca: formVehiculo.marca.trim(),
        modelo: formVehiculo.modelo.trim(),
        anio: Number(formVehiculo.anio) || ANIO_ACTUAL,
        kilometraje: Number(formVehiculo.kilometraje) || 0,
        cliente: Number(formVehiculo.cliente),
      });
      setVehiculoActivoId(creado.id);
      setShowNuevoVehiculo(false);
      setFormVehiculo({
        patente: '',
        marca: '',
        modelo: '',
        anio: ANIO_ACTUAL,
        kilometraje: 0,
        cliente: '',
      });
      setPagina(1);
      recargarLista();
      if (onDataChanged) onDataChanged();
      setCrudMsg({ type: 'ok', text: `Vehículo ${creado.patente} registrado exitosamente.` });
    } catch (err) {
      setCrudMsg({ type: 'error', text: err.message || 'Error al registrar el vehículo.' });
    }
  };

  const handleIniciarEdicionVehiculo = async () => {
    if (!vehiculoSeleccionado) return;
    if (clientesActivos.length === 0) {
      await cargarClientesActivos();
    }
    setFormVehiculo({
      patente: vehiculoSeleccionado.patente || '',
      marca: vehiculoSeleccionado.marca || '',
      modelo: vehiculoSeleccionado.modelo || '',
      anio: vehiculoSeleccionado.anio || ANIO_ACTUAL,
      kilometraje: vehiculoSeleccionado.kilometraje || 0,
      cliente: vehiculoSeleccionado.cliente || '',
    });
    setEditandoVehiculo(true);
    setShowNuevoVehiculo(false);
    setCrudMsg(null);
  };

  const handleGuardarEdicionVehiculo = async (e) => {
    e.preventDefault();
    if (!vehiculoSeleccionado) return;
    setCrudMsg(null);
    try {
      await updateVehiculo(vehiculoSeleccionado.id, {
        patente: formVehiculo.patente.trim().toUpperCase(),
        marca: formVehiculo.marca.trim(),
        modelo: formVehiculo.modelo.trim(),
        anio: Number(formVehiculo.anio) || ANIO_ACTUAL,
        kilometraje: Number(formVehiculo.kilometraje) || 0,
        cliente: Number(formVehiculo.cliente),
      });
      recargarLista();
      if (onDataChanged) onDataChanged();
      setEditandoVehiculo(false);
      setCrudMsg({ type: 'ok', text: 'Ficha del vehículo actualizada correctamente.' });
    } catch (err) {
      setCrudMsg({ type: 'error', text: err.message || 'Error al actualizar el vehículo.' });
    }
  };

  const handleToggleActivoVehiculo = async () => {
    if (!vehiculoSeleccionado || !puedeGestionarEstado) return;
    setCrudMsg(null);
    setTogglingActivo(true);
    try {
      const estaActivo = vehiculoSeleccionado.activo !== false;
      if (estaActivo) {
        await deleteVehiculo(vehiculoSeleccionado.id);
      } else {
        await updateVehiculo(vehiculoSeleccionado.id, { activo: true });
      }
      setVehiculoActivoId(vehiculoSeleccionado.id);
      recargarLista();
      if (onDataChanged) onDataChanged();
      setCrudMsg({
        type: 'ok',
        text: estaActivo
          ? `Vehículo ${vehiculoSeleccionado.patente} deshabilitado. No aparecerá en Nueva OT, pero su ficha e historial permanecen visibles.`
          : `Vehículo ${vehiculoSeleccionado.patente} reactivado correctamente.`,
      });
    } catch (err) {
      setCrudMsg({ type: 'error', text: err.message || 'No se pudo actualizar el estado del vehículo.' });
    } finally {
      setTogglingActivo(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '22px' }}>
      {/* Encabezado + Acciones */}
      <div className="dashboard-header" style={{ flexWrap: 'wrap', gap: '12px', alignItems: 'center' }}>
        <div className="header-title">
          <h2>Vehículos</h2>
          <p>
            Catálogo de vehículos registrados en el taller, kilometraje y cliente propietario.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn-secondary"
            onClick={handleAbrirNuevoVehiculo}
            style={{ height: '48px', padding: '0 16px', fontWeight: 600, display: 'inline-flex', alignItems: 'center', gap: '8px' }}
          >
            <Car size={16} />
            <span>{showNuevoVehiculo ? 'Cancelar' : 'Crear Vehículo'}</span>
          </button>

          <button
            className="btn-primary"
            onClick={onNuevaOT}
            style={{ minWidth: '140px', justifyContent: 'center' }}
          >
            <span>Nueva OT</span>
          </button>
        </div>
      </div>

      {crudMsg && (
        <div style={{
          padding: '12px 16px',
          borderRadius: '8px',
          fontSize: '13px',
          fontWeight: 600,
          background: crudMsg.type === 'error' ? '#FEF2F2' : '#ECFDF5',
          border: crudMsg.type === 'error' ? '1px solid #FECACA' : '1px solid #A7F3D0',
          color: crudMsg.type === 'error' ? '#991B1B' : '#065F46',
        }}>
          {crudMsg.text}
        </div>
      )}

      {/* Barra de Filtros Detallados */}
      <div
        className="filter-bar"
        style={{ gridTemplateColumns: '0.9fr 0.9fr 0.9fr 0.65fr 1.25fr 0.95fr auto' }}
      >
        <div className="filter-group">
          <label>Patente</label>
          <div className="search-input-wrapper">
            <Search size={16} />
            <input
              type="text"
              className="input-control"
              maxLength={LIMITES_CAMPOS.vehiculo.patente}
              placeholder="Ej. GHKL45"
              value={filtros.patente}
              onChange={(e) => actualizarFiltro('patente', limpiarPatente(e.target.value))}
            />
          </div>
        </div>

        <div className="filter-group">
          <label>Marca</label>
          <input
            type="text"
            className="input-control"
            placeholder="Ej. Toyota"
            value={filtros.marca}
            onChange={(e) => actualizarFiltro('marca', e.target.value)}
          />
        </div>

        <div className="filter-group">
          <label>Modelo</label>
          <input
            type="text"
            className="input-control"
            placeholder="Ej. Hilux"
            value={filtros.modelo}
            onChange={(e) => actualizarFiltro('modelo', e.target.value)}
          />
        </div>

        <div className="filter-group">
          <label>Año</label>
          <input
            type="number"
            min="1950"
            max="2030"
            className="input-control"
            placeholder="2022"
            value={filtros.anio}
            onChange={(e) => actualizarFiltro('anio', e.target.value)}
          />
        </div>

        <div className="filter-group">
          <label>Propietario o RUT</label>
          <input
            type="text"
            className="input-control"
            placeholder="Nombre o RUT del cliente"
            value={filtros.propietario}
            onChange={(e) => actualizarFiltro('propietario', e.target.value)}
          />
        </div>

        <div className="filter-group">
          <label>Estado</label>
          <select
            className="input-control"
            value={filtros.estado}
            onChange={(e) => actualizarFiltro('estado', e.target.value)}
          >
            <option value="todos">Todos</option>
            <option value="activos">Solo activos</option>
            <option value="deshabilitados">Solo deshabilitados</option>
          </select>
        </div>

        <div>
          <button type="button" className="btn-clear-filters" onClick={limpiarFiltros}>
            Limpiar filtros
          </button>
        </div>
      </div>

      {/* Formulario Superior: Crear Vehículo */}
      {showNuevoVehiculo && (
        <form
          onSubmit={handleCrearVehiculo}
          style={{
            background: '#FFFFFF',
            borderRadius: '12px',
            border: '1px solid #BFDBFE',
            padding: '20px 24px',
            display: 'grid',
            gridTemplateColumns: '1.4fr repeat(4, 1fr) auto',
            gap: '12px',
            alignItems: 'end',
          }}
        >
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Cliente Propietario *</label>
            <select
              className="input-control"
              required
              value={formVehiculo.cliente}
              onChange={(e) => setFormVehiculo({ ...formVehiculo, cliente: e.target.value })}
            >
              <option value="">Seleccionar cliente...</option>
              {clientesActivos.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre_completo} ({c.rut})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Patente *</label>
            <input className="input-control" maxLength={LIMITES_CAMPOS.vehiculo.patente} placeholder="BBCC12" required value={formVehiculo.patente} onChange={(e) => setFormVehiculo({ ...formVehiculo, patente: limpiarPatente(e.target.value) })} />
          </div>
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Marca *</label>
            <input className="input-control" maxLength={LIMITES_CAMPOS.vehiculo.marca} placeholder="Toyota" required value={formVehiculo.marca} onChange={(e) => setFormVehiculo({ ...formVehiculo, marca: e.target.value })} />
          </div>
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Modelo *</label>
            <input className="input-control" maxLength={LIMITES_CAMPOS.vehiculo.modelo} placeholder="Hilux" required value={formVehiculo.modelo} onChange={(e) => setFormVehiculo({ ...formVehiculo, modelo: e.target.value })} />
          </div>
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Año / Km *</label>
            <div style={{ display: 'flex', gap: '6px' }}>
              <input type="number" className="input-control" placeholder="2022" required value={formVehiculo.anio} onChange={(e) => setFormVehiculo({ ...formVehiculo, anio: e.target.value })} />
              <input type="number" className="input-control" placeholder="Km" value={formVehiculo.kilometraje} onChange={(e) => setFormVehiculo({ ...formVehiculo, kilometraje: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn-primary" style={{ height: '48px', padding: '0 18px' }}>
            Guardar Vehículo
          </button>
        </form>
      )}

      {/* Layout Maestro-Detalle */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: '1fr 1.4fr',
        gap: '24px',
        alignItems: 'start',
      }}>
        {/* Lista Izquierda: Vehículos paginados (máx. 10 por hoja) */}
        <div style={{
          background: '#FFFFFF',
          borderRadius: '12px',
          border: '1px solid var(--border-color)',
          padding: '24px',
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '16px', gap: '8px' }}>
            <h3 style={{ fontSize: '16px', fontWeight: 700, color: '#0F172A' }}>
              Vehículos registrados ({vehiculosPage.count})
            </h3>
            {cargandoLista && (
              <span style={{ fontSize: '12px', color: '#64748B' }}>Actualizando...</span>
            )}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {vehiculosEnHoja.map((v) => {
              const isSelected = vehiculoSeleccionado?.id === v.id;
              const estaActivo = v.activo !== false;
              return (
                <div
                  key={v.id}
                  onClick={() => {
                    setVehiculoActivoId(v.id);
                    setEditandoVehiculo(false);
                  }}
                  style={{
                    padding: '14px 16px',
                    borderRadius: '8px',
                    cursor: 'pointer',
                    background: isSelected ? '#EFF6FF' : estaActivo ? '#F8FAFC' : '#FEF2F2',
                    border: isSelected ? '1px solid #BFDBFE' : estaActivo ? '1px solid #F1F5F9' : '1px solid #FECACA',
                    opacity: estaActivo ? 1 : 0.85,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
                    <div style={{ fontSize: '14px', fontWeight: 700, color: '#0F172A' }}>
                      {v.patente} · {v.marca} {v.modelo} ({v.anio})
                    </div>
                    <span
                      style={{
                        padding: '2px 8px',
                        borderRadius: '999px',
                        fontSize: '11px',
                        fontWeight: 700,
                        background: estaActivo ? '#DCFCE7' : '#FEE2E2',
                        color: estaActivo ? '#166534' : '#991B1B',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {estaActivo ? 'Activo' : 'Deshabilitado'}
                    </span>
                  </div>
                  <div style={{ fontSize: '12px', color: '#64748B', marginTop: '4px' }}>
                    Propietario: {v.cliente_detalle?.nombre_completo || 'Sin propietario'}
                    {v.cliente_detalle?.rut ? ` (${v.cliente_detalle.rut})` : ''} · {(v.kilometraje || 0).toLocaleString('es-CL')} km
                  </div>
                </div>
              );
            })}

            {!cargandoLista && vehiculosEnHoja.length === 0 && (
              <div style={{ padding: '20px', textAlign: 'center', fontSize: '13px', color: '#64748B' }}>
                No se encontraron vehículos con los filtros aplicados.
              </div>
            )}
          </div>

          <PaginacionLista
            pagina={pagina}
            totalRegistros={vehiculosPage.count}
            cantidadActual={vehiculosEnHoja.length}
            pageSize={ITEMS_POR_PAGINA_CATALOGO}
            etiqueta="vehículos"
            cargando={cargandoLista}
            onCambiarPagina={(nuevaPagina) => {
              setPagina(nuevaPagina);
              setEditandoVehiculo(false);
            }}
          />
        </div>

        {/* Panel Derecho: Ficha del Vehículo */}
        <div style={{
          background: '#FFFFFF',
          borderRadius: '12px',
          border: '1px solid var(--border-color)',
          padding: '28px',
        }}>
          {vehiculoSeleccionado ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px', flexWrap: 'wrap' }}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                    <h3 style={{ fontSize: '22px', fontWeight: 700, color: '#0F172A' }}>
                      {vehiculoSeleccionado.patente} · {vehiculoSeleccionado.marca} {vehiculoSeleccionado.modelo}
                    </h3>
                    <span
                      style={{
                        padding: '4px 10px',
                        borderRadius: '999px',
                        fontSize: '12px',
                        fontWeight: 700,
                        background: vehiculoSeleccionado.activo !== false ? '#DCFCE7' : '#FEE2E2',
                        color: vehiculoSeleccionado.activo !== false ? '#166534' : '#991B1B',
                      }}
                    >
                      {vehiculoSeleccionado.activo !== false ? 'Activo' : 'Deshabilitado'}
                    </span>
                  </div>
                  <p style={{ fontSize: '13px', color: '#64748B', marginTop: '4px' }}>
                    Año {vehiculoSeleccionado.anio} · {(vehiculoSeleccionado.kilometraje || 0).toLocaleString('es-CL')} km
                  </p>
                </div>

                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={handleIniciarEdicionVehiculo}
                    style={{ height: '36px', padding: '0 12px', fontSize: '12px', fontWeight: 600 }}
                  >
                    <Edit3 size={14} />
                    <span>Editar Vehículo</span>
                  </button>

                  {puedeGestionarEstado && (
                    <button
                      type="button"
                      className="btn-secondary"
                      disabled={togglingActivo}
                      onClick={handleToggleActivoVehiculo}
                      style={{
                        height: '36px',
                        padding: '0 12px',
                        fontSize: '12px',
                        fontWeight: 600,
                        borderColor: vehiculoSeleccionado.activo !== false ? '#FECACA' : '#BBF7D0',
                        color: vehiculoSeleccionado.activo !== false ? '#991B1B' : '#166534',
                        background: vehiculoSeleccionado.activo !== false ? '#FEF2F2' : '#ECFDF5',
                      }}
                    >
                      <Power size={14} />
                      <span>{vehiculoSeleccionado.activo !== false ? 'Deshabilitar' : 'Reactivar'}</span>
                    </button>
                  )}
                </div>
              </div>

              {editandoVehiculo ? (
                <form
                  onSubmit={handleGuardarEdicionVehiculo}
                  style={{
                    background: '#F8FAFC',
                    padding: '16px',
                    borderRadius: '10px',
                    border: '1px solid #CBD5E1',
                    display: 'grid',
                    gridTemplateColumns: '1fr 1fr',
                    gap: '12px',
                  }}
                >
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Patente *</label>
                    <input className="input-control" maxLength={LIMITES_CAMPOS.vehiculo.patente} required value={formVehiculo.patente} onChange={(e) => setFormVehiculo({ ...formVehiculo, patente: limpiarPatente(e.target.value) })} />
                  </div>
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Propietario *</label>
                    <select className="input-control" required value={formVehiculo.cliente} onChange={(e) => setFormVehiculo({ ...formVehiculo, cliente: e.target.value })}>
                      {clientesParaEdicion.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.nombre_completo} ({c.rut}){c.activo === false ? ' — Deshabilitado' : ''}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Marca *</label>
                    <input className="input-control" maxLength={LIMITES_CAMPOS.vehiculo.marca} required value={formVehiculo.marca} onChange={(e) => setFormVehiculo({ ...formVehiculo, marca: e.target.value })} />
                  </div>
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Modelo *</label>
                    <input className="input-control" maxLength={LIMITES_CAMPOS.vehiculo.modelo} required value={formVehiculo.modelo} onChange={(e) => setFormVehiculo({ ...formVehiculo, modelo: e.target.value })} />
                  </div>
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Año *</label>
                    <input type="number" className="input-control" required value={formVehiculo.anio} onChange={(e) => setFormVehiculo({ ...formVehiculo, anio: e.target.value })} />
                  </div>
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Kilometraje *</label>
                    <input type="number" className="input-control" required value={formVehiculo.kilometraje} onChange={(e) => setFormVehiculo({ ...formVehiculo, kilometraje: e.target.value })} />
                  </div>
                  <div style={{ gridColumn: '1 / -1', display: 'flex', gap: '8px', justifyContent: 'flex-end' }}>
                    <button type="button" className="btn-secondary" onClick={() => setEditandoVehiculo(false)} style={{ height: '36px', padding: '0 12px', fontSize: '12px' }}>
                      Cancelar
                    </button>
                    <button type="submit" className="btn-primary" style={{ height: '36px', padding: '0 14px', fontSize: '12px' }}>
                      Guardar cambios
                    </button>
                  </div>
                </form>
              ) : (
                <div>
                  <h4 style={{ fontSize: '14px', fontWeight: 700, color: '#0F172A', marginBottom: '10px' }}>
                    Propietario actual
                  </h4>
                  <div style={{ fontSize: '13px', color: '#334155', lineHeight: '1.8' }}>
                    <div>
                      <span style={{ color: '#64748B' }}>Cliente:</span>{' '}
                      <strong>{vehiculoSeleccionado.cliente_detalle?.nombre_completo || 'Sin propietario'}</strong>
                      {vehiculoSeleccionado.cliente_detalle?.activo === false && (
                        <span
                          style={{
                            marginLeft: '8px',
                            padding: '2px 8px',
                            borderRadius: '999px',
                            fontSize: '11px',
                            fontWeight: 700,
                            background: '#FEE2E2',
                            color: '#991B1B',
                          }}
                        >
                          Deshabilitado
                        </span>
                      )}
                    </div>
                    <div><span style={{ color: '#64748B' }}>RUT:</span> {vehiculoSeleccionado.cliente_detalle?.rut || '—'}</div>
                    <div><span style={{ color: '#64748B' }}>Teléfono:</span> {vehiculoSeleccionado.cliente_detalle?.telefono || '—'}</div>
                  </div>
                </div>
              )}

              <div>
                <h4 style={{ fontSize: '14px', fontWeight: 700, color: '#0F172A', marginBottom: '10px' }}>
                  Historial de órdenes ({ordenesDelVehiculo.length})
                </h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  {ordenesDelVehiculo.map((ot) => {
                    const estadoInfo = BADGE_MAP[ot.estado] || BADGE_MAP.ING;
                    return (
                      <div
                        key={ot.numero}
                        style={{
                          background: '#F8FAFC',
                          border: '1px solid #E2E8F0',
                          borderRadius: '10px',
                          padding: '12px 16px',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                        }}
                      >
                        <div>
                          <div style={{ fontSize: '14px', fontWeight: 700, color: '#0F172A' }}>
                            OT-{String(ot.numero).padStart(4, '0')} · {estadoInfo.label}
                          </div>
                          <div style={{ fontSize: '12px', color: '#64748B', marginTop: '2px' }}>
                            Ingreso: {ot.fecha_ingreso} · {ot.diagnostico || 'Sin diagnóstico'}
                          </div>
                        </div>
                      </div>
                    );
                  })}

                  {ordenesDelVehiculo.length === 0 && (
                    <div style={{ fontSize: '13px', color: '#64748B' }}>
                      Este vehículo aún no tiene órdenes de trabajo registradas.
                    </div>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div style={{ fontSize: '14px', color: '#64748B' }}>
              Selecciona un vehículo de la lista para revisar su ficha.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
