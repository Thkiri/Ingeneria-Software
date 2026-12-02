import React, { useState, useEffect } from 'react';
import { Search, Plus, Edit3, Power } from 'lucide-react';
import {
  LIMITES_CAMPOS,
  formatearRut,
  validarRutChileno,
  limpiarTelefono,
  validarTelefonoNumerico,
  limpiarPatente,
} from '../utils/validaciones';
import { ITEMS_POR_PAGINA_CATALOGO } from '../utils/paginacionCatalogos';
import {
  buscarClientesPaginado,
  getVehiculos,
  createCliente,
  updateCliente,
  deleteCliente,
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

const FILTROS_INICIALES = {
  nombre: '',
  rut: '',
  telefono: '',
  patente: '',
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

export default function VistaClientes({ ordenes = [], usuarioActual, onNuevaOT, onDataChanged }) {
  const [filtros, setFiltros] = useState(FILTROS_INICIALES);
  const [pagina, setPagina] = useState(1);
  const [refreshTick, setRefreshTick] = useState(0);
  const [clientesPage, setClientesPage] = useState(PAGINA_VACIA);
  const [cargandoLista, setCargandoLista] = useState(false);

  const [clienteActivoId, setClienteActivoId] = useState(null);
  const [autosDelCliente, setAutosDelCliente] = useState([]);
  const [cargandoAutos, setCargandoAutos] = useState(false);

  const [crudMsg, setCrudMsg] = useState(null);
  const [togglingActivo, setTogglingActivo] = useState(false);
  const [showNuevoCliente, setShowNuevoCliente] = useState(false);
  const [editandoCliente, setEditandoCliente] = useState(false);

  const puedeGestionarEstado =
    !usuarioActual || ['JEFE_TALLER', 'RECEPCIONISTA'].includes(usuarioActual.rol);

  const [formCliente, setFormCliente] = useState({
    rut: '',
    nombre: '',
    apellido: '',
    telefono: '',
    email: '',
  });

  // Consulta paginada (máximo 10 clientes por hoja) con filtros detallados
  useEffect(() => {
    const controller = new AbortController();
    const tieneTexto = Boolean(
      filtros.nombre.trim() ||
      filtros.rut.trim() ||
      filtros.telefono.trim() ||
      filtros.patente.trim()
    );
    const espera = tieneTexto ? 250 : 0;

    setCargandoLista(true);
    const timer = setTimeout(async () => {
      try {
        const res = await buscarClientesPaginado({
          nombre: filtros.nombre,
          rut: filtros.rut,
          telefono: filtros.telefono,
          patente: filtros.patente,
          estado: filtros.estado,
          soloActivos: false,
          page: pagina,
          pageSize: ITEMS_POR_PAGINA_CATALOGO,
          signal: controller.signal,
        });
        setClientesPage(res);
        if (res.results.length > 0) {
          setClienteActivoId((prev) =>
            res.results.some((c) => c.id === prev) ? prev : res.results[0].id
          );
        } else if (pagina > 1 && res.count > 0) {
          setPagina(1);
        }
      } catch (err) {
        if (err?.name !== 'AbortError') {
          if (err?.status === 404 && pagina > 1) {
            setPagina(1);
          } else {
            console.error('Error cargando clientes:', err);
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

  const clientesEnHoja = clientesPage.results;
  const clienteSeleccionado =
    clientesEnHoja.find((c) => c.id === clienteActivoId) || clientesEnHoja[0] || null;

  // Cargar vehículos asociados solo del cliente seleccionado en la ficha
  useEffect(() => {
    if (!clienteSeleccionado?.id) {
      setAutosDelCliente([]);
      return undefined;
    }
    let cancelado = false;
    setCargandoAutos(true);
    getVehiculos(clienteSeleccionado.id)
      .then((data) => {
        if (!cancelado) setAutosDelCliente(data);
      })
      .catch((err) => {
        if (!cancelado) {
          console.error('Error cargando vehículos del cliente:', err);
          setAutosDelCliente([]);
        }
      })
      .finally(() => {
        if (!cancelado) setCargandoAutos(false);
      });

    return () => {
      cancelado = true;
    };
  }, [clienteSeleccionado?.id, refreshTick]);

  const actualizarFiltro = (campo, valor) => {
    setFiltros((prev) => ({ ...prev, [campo]: valor }));
    setPagina(1);
  };

  const limpiarFiltros = () => {
    setFiltros(FILTROS_INICIALES);
    setPagina(1);
  };

  const recargarLista = () => setRefreshTick((n) => n + 1);

  const handleCrearCliente = async (e) => {
    e.preventDefault();
    setCrudMsg(null);
    const valRut = validarRutChileno(formCliente.rut);
    if (!valRut.valido) { setCrudMsg({ type: 'error', text: valRut.mensaje }); return; }
    const valTel = validarTelefonoNumerico(formCliente.telefono);
    if (!valTel.valido) { setCrudMsg({ type: 'error', text: valTel.mensaje }); return; }
    try {
      const creado = await createCliente({
        rut: formCliente.rut.trim(),
        nombre: formCliente.nombre.trim(),
        apellido: formCliente.apellido.trim(),
        telefono: formCliente.telefono.trim(),
        email: formCliente.email.trim(),
      });
      setClienteActivoId(creado.id);
      setShowNuevoCliente(false);
      setFormCliente({ rut: '', nombre: '', apellido: '', telefono: '', email: '' });
      setPagina(1);
      recargarLista();
      if (onDataChanged) onDataChanged();
      setCrudMsg({ type: 'ok', text: `Cliente ${creado.nombre_completo} registrado exitosamente.` });
    } catch (err) {
      setCrudMsg({ type: 'error', text: err.message || 'Error al crear el cliente.' });
    }
  };

  const handleIniciarEdicionCliente = () => {
    if (!clienteSeleccionado) return;
    setFormCliente({
      rut: clienteSeleccionado.rut || '',
      nombre: clienteSeleccionado.nombre || '',
      apellido: clienteSeleccionado.apellido || '',
      telefono: clienteSeleccionado.telefono || '',
      email: clienteSeleccionado.email || '',
    });
    setEditandoCliente(true);
    setShowNuevoCliente(false);
    setCrudMsg(null);
  };

  const handleGuardarEdicionCliente = async (e) => {
    e.preventDefault();
    if (!clienteSeleccionado) return;
    setCrudMsg(null);
    const valRut = validarRutChileno(formCliente.rut);
    if (!valRut.valido) { setCrudMsg({ type: 'error', text: valRut.mensaje }); return; }
    const valTel = validarTelefonoNumerico(formCliente.telefono);
    if (!valTel.valido) { setCrudMsg({ type: 'error', text: valTel.mensaje }); return; }
    try {
      await updateCliente(clienteSeleccionado.id, {
        rut: formCliente.rut.trim(),
        nombre: formCliente.nombre.trim(),
        apellido: formCliente.apellido.trim(),
        telefono: formCliente.telefono.trim(),
        email: formCliente.email.trim(),
      });
      recargarLista();
      if (onDataChanged) onDataChanged();
      setEditandoCliente(false);
      setCrudMsg({ type: 'ok', text: 'Datos del cliente actualizados correctamente.' });
    } catch (err) {
      setCrudMsg({ type: 'error', text: err.message || 'Error al actualizar el cliente.' });
    }
  };

  const handleToggleActivoCliente = async () => {
    if (!clienteSeleccionado || !puedeGestionarEstado) return;
    setCrudMsg(null);
    setTogglingActivo(true);
    try {
      const estaActivo = clienteSeleccionado.activo !== false;
      if (estaActivo) {
        await deleteCliente(clienteSeleccionado.id);
      } else {
        await updateCliente(clienteSeleccionado.id, { activo: true });
      }
      setClienteActivoId(clienteSeleccionado.id);
      recargarLista();
      if (onDataChanged) onDataChanged();
      setCrudMsg({
        type: 'ok',
        text: estaActivo
          ? `Cliente ${clienteSeleccionado.nombre_completo} deshabilitado. No aparecerá en Nueva OT, pero su ficha e historial permanecen visibles.`
          : `Cliente ${clienteSeleccionado.nombre_completo} reactivado correctamente.`,
      });
    } catch (err) {
      setCrudMsg({ type: 'error', text: err.message || 'No se pudo actualizar el estado del cliente.' });
    } finally {
      setTogglingActivo(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '22px' }}>
      {/* Encabezado + Acciones */}
      <div className="dashboard-header" style={{ flexWrap: 'wrap', gap: '12px', alignItems: 'center' }}>
        <div className="header-title">
          <h2>Clientes</h2>
          <p>
            Registro y actualización de propietarios del taller (teléfono obligatorio, correo opcional).
          </p>
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              setShowNuevoCliente(!showNuevoCliente);
              setEditandoCliente(false);
              setFormCliente({ rut: '', nombre: '', apellido: '', telefono: '', email: '' });
            }}
            style={{ height: '48px', padding: '0 16px', fontWeight: 600, display: 'inline-flex', alignItems: 'center', gap: '8px' }}
          >
            <Plus size={16} />
            <span>{showNuevoCliente ? 'Cancelar' : 'Crear Cliente'}</span>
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
        style={{ gridTemplateColumns: '1.3fr 1fr 0.9fr 0.9fr 0.9fr auto' }}
      >
        <div className="filter-group">
          <label>Nombre o apellido</label>
          <div className="search-input-wrapper">
            <Search size={16} />
            <input
              type="text"
              className="input-control"
              placeholder="Ej. María González"
              value={filtros.nombre}
              onChange={(e) => actualizarFiltro('nombre', e.target.value)}
            />
          </div>
        </div>

        <div className="filter-group">
          <label>RUT</label>
          <input
            type="text"
            className="input-control"
            placeholder="12.345.678-5 o 12345678"
            value={filtros.rut}
            onChange={(e) => actualizarFiltro('rut', e.target.value)}
          />
        </div>

        <div className="filter-group">
          <label>Teléfono</label>
          <input
            type="text"
            className="input-control"
            placeholder="Ej. 5698234..."
            value={filtros.telefono}
            onChange={(e) => actualizarFiltro('telefono', e.target.value)}
          />
        </div>

        <div className="filter-group">
          <label>Patente vehículo</label>
          <input
            type="text"
            className="input-control"
            maxLength={LIMITES_CAMPOS.vehiculo.patente}
            placeholder="Ej. GHKL45"
            value={filtros.patente}
            onChange={(e) => actualizarFiltro('patente', limpiarPatente(e.target.value))}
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

      {/* Formulario Superior: Crear Cliente */}
      {showNuevoCliente && (
        <form
          onSubmit={handleCrearCliente}
          style={{
            background: '#FFFFFF',
            borderRadius: '12px',
            border: '1px solid #BFDBFE',
            padding: '20px 24px',
            display: 'grid',
            gridTemplateColumns: 'repeat(5, 1fr) auto',
            gap: '12px',
            alignItems: 'end',
          }}
        >
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>RUT *</label>
            <input className="input-control" maxLength={LIMITES_CAMPOS.cliente.rut} placeholder="12.345.678-5" required value={formCliente.rut} onChange={(e) => setFormCliente({ ...formCliente, rut: formatearRut(e.target.value) })} />
          </div>
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Nombre *</label>
            <input className="input-control" maxLength={LIMITES_CAMPOS.cliente.nombre} placeholder="Juan" required value={formCliente.nombre} onChange={(e) => setFormCliente({ ...formCliente, nombre: e.target.value })} />
          </div>
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Apellido *</label>
            <input className="input-control" maxLength={LIMITES_CAMPOS.cliente.apellido} placeholder="Pérez" required value={formCliente.apellido} onChange={(e) => setFormCliente({ ...formCliente, apellido: e.target.value })} />
          </div>
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Teléfono (Obligatorio) *</label>
            <input className="input-control" maxLength={LIMITES_CAMPOS.cliente.telefono} placeholder="912345678" required value={formCliente.telefono} onChange={(e) => setFormCliente({ ...formCliente, telefono: limpiarTelefono(e.target.value) })} />
          </div>
          <div>
            <label style={{ fontSize: '12px', fontWeight: 600, color: '#475569' }}>Correo (Opcional)</label>
            <input type="email" className="input-control" maxLength={LIMITES_CAMPOS.cliente.email} placeholder="correo@ejemplo.cl" value={formCliente.email} onChange={(e) => setFormCliente({ ...formCliente, email: e.target.value })} />
          </div>
          <button type="submit" className="btn-primary" style={{ height: '48px', padding: '0 18px' }}>
            Guardar Cliente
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
        {/* Lista Izquierda: Clientes paginados (máx. 10 por hoja) */}
        <div style={{
          background: '#FFFFFF',
          borderRadius: '12px',
          border: '1px solid var(--border-color)',
          padding: '24px',
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '16px', gap: '8px' }}>
            <h3 style={{ fontSize: '16px', fontWeight: 700, color: '#0F172A' }}>
              Clientes registrados ({clientesPage.count})
            </h3>
            {cargandoLista && (
              <span style={{ fontSize: '12px', color: '#64748B' }}>Actualizando...</span>
            )}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {clientesEnHoja.map((cli) => {
              const isSelected = clienteSeleccionado?.id === cli.id;
              const numVehiculos = Number(cli.cantidad_vehiculos ?? 0);
              const estaActivo = cli.activo !== false;
              return (
                <div
                  key={cli.id}
                  onClick={() => {
                    setClienteActivoId(cli.id);
                    setEditandoCliente(false);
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
                      {cli.nombre_completo}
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
                    {cli.rut} · {cli.telefono} · {numVehiculos} {numVehiculos === 1 ? 'vehículo' : 'vehículos'}
                  </div>
                </div>
              );
            })}

            {!cargandoLista && clientesEnHoja.length === 0 && (
              <div style={{ padding: '20px', textAlign: 'center', fontSize: '13px', color: '#64748B' }}>
                No se encontraron clientes con los filtros aplicados.
              </div>
            )}
          </div>

          <PaginacionLista
            pagina={pagina}
            totalRegistros={clientesPage.count}
            cantidadActual={clientesEnHoja.length}
            pageSize={ITEMS_POR_PAGINA_CATALOGO}
            etiqueta="clientes"
            cargando={cargandoLista}
            onCambiarPagina={(nuevaPagina) => {
              setPagina(nuevaPagina);
              setEditandoCliente(false);
            }}
          />
        </div>

        {/* Panel Derecho: Ficha del Cliente */}
        <div style={{
          background: '#FFFFFF',
          borderRadius: '12px',
          border: '1px solid var(--border-color)',
          padding: '28px',
        }}>
          {clienteSeleccionado ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px', flexWrap: 'wrap' }}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                    <h3 style={{ fontSize: '22px', fontWeight: 700, color: '#0F172A' }}>
                      {clienteSeleccionado.nombre_completo}
                    </h3>
                    <span
                      style={{
                        padding: '4px 10px',
                        borderRadius: '999px',
                        fontSize: '12px',
                        fontWeight: 700,
                        background: clienteSeleccionado.activo !== false ? '#DCFCE7' : '#FEE2E2',
                        color: clienteSeleccionado.activo !== false ? '#166534' : '#991B1B',
                      }}
                    >
                      {clienteSeleccionado.activo !== false ? 'Activo' : 'Deshabilitado'}
                    </span>
                  </div>
                  <p style={{ fontSize: '13px', color: '#64748B', marginTop: '4px' }}>
                    RUT {clienteSeleccionado.rut}
                  </p>
                </div>

                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={handleIniciarEdicionCliente}
                    style={{ height: '36px', padding: '0 12px', fontSize: '12px', fontWeight: 600 }}
                  >
                    <Edit3 size={14} />
                    <span>Editar Cliente</span>
                  </button>

                  {puedeGestionarEstado && (
                    <button
                      type="button"
                      className="btn-secondary"
                      disabled={togglingActivo}
                      onClick={handleToggleActivoCliente}
                      style={{
                        height: '36px',
                        padding: '0 12px',
                        fontSize: '12px',
                        fontWeight: 600,
                        borderColor: clienteSeleccionado.activo !== false ? '#FECACA' : '#BBF7D0',
                        color: clienteSeleccionado.activo !== false ? '#991B1B' : '#166534',
                        background: clienteSeleccionado.activo !== false ? '#FEF2F2' : '#ECFDF5',
                      }}
                    >
                      <Power size={14} />
                      <span>{clienteSeleccionado.activo !== false ? 'Deshabilitar' : 'Reactivar'}</span>
                    </button>
                  )}
                </div>
              </div>

              {editandoCliente ? (
                <form
                  onSubmit={handleGuardarEdicionCliente}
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
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Nombre *</label>
                    <input className="input-control" maxLength={LIMITES_CAMPOS.cliente.nombre} required value={formCliente.nombre} onChange={(e) => setFormCliente({ ...formCliente, nombre: e.target.value })} />
                  </div>
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Apellido *</label>
                    <input className="input-control" maxLength={LIMITES_CAMPOS.cliente.apellido} required value={formCliente.apellido} onChange={(e) => setFormCliente({ ...formCliente, apellido: e.target.value })} />
                  </div>
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Teléfono (Obligatorio) *</label>
                    <input className="input-control" maxLength={LIMITES_CAMPOS.cliente.telefono} required value={formCliente.telefono} onChange={(e) => setFormCliente({ ...formCliente, telefono: limpiarTelefono(e.target.value) })} />
                  </div>
                  <div>
                    <label style={{ fontSize: '11px', fontWeight: 600, color: '#475569' }}>Correo (Opcional)</label>
                    <input type="email" className="input-control" maxLength={LIMITES_CAMPOS.cliente.email} value={formCliente.email} onChange={(e) => setFormCliente({ ...formCliente, email: e.target.value })} />
                  </div>
                  <div style={{ gridColumn: '1 / -1', display: 'flex', gap: '8px', justifyContent: 'flex-end' }}>
                    <button type="button" className="btn-secondary" onClick={() => setEditandoCliente(false)} style={{ height: '36px', padding: '0 12px', fontSize: '12px' }}>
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
                    Datos de contacto
                  </h4>
                  <div style={{ fontSize: '13px', color: '#334155', lineHeight: '1.8' }}>
                    <div><span style={{ color: '#64748B' }}>Teléfono (Obligatorio):</span> <strong>{clienteSeleccionado.telefono || 'No registrado'}</strong></div>
                    <div><span style={{ color: '#64748B' }}>Correo (Opcional):</span> {clienteSeleccionado.email || 'No registrado'}</div>
                  </div>
                </div>
              )}

              {/* Resumen de solo lectura de vehículos asociados */}
              <div>
                <h4 style={{ fontSize: '14px', fontWeight: 700, color: '#0F172A', marginBottom: '10px' }}>
                  Vehículos registrados del cliente ({autosDelCliente.length})
                </h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  {cargandoAutos && (
                    <div style={{ fontSize: '13px', color: '#64748B' }}>Cargando vehículos...</div>
                  )}

                  {!cargandoAutos && autosDelCliente.map((auto) => {
                    const ultimaOT = ordenes.find((o) => o.vehiculo === auto.id);
                    const estadoInfo = ultimaOT ? (BADGE_MAP[ultimaOT.estado] || BADGE_MAP.ING) : null;
                    const autoActivo = auto.activo !== false;
                    return (
                      <div
                        key={auto.id}
                        style={{
                          background: autoActivo ? '#F8FAFC' : '#FEF2F2',
                          border: autoActivo ? '1px solid #E2E8F0' : '1px solid #FECACA',
                          borderRadius: '10px',
                          padding: '14px 18px',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
                          <div style={{ fontSize: '15px', fontWeight: 700, color: '#0F172A' }}>
                            {auto.patente} · {auto.marca} {auto.modelo} ({auto.anio})
                          </div>
                          <span
                            style={{
                              padding: '2px 8px',
                              borderRadius: '999px',
                              fontSize: '11px',
                              fontWeight: 700,
                              background: autoActivo ? '#DCFCE7' : '#FEE2E2',
                              color: autoActivo ? '#166534' : '#991B1B',
                            }}
                          >
                            {autoActivo ? 'Activo' : 'Deshabilitado'}
                          </span>
                        </div>
                        <div style={{ fontSize: '12px', color: '#475569', marginTop: '4px' }}>
                          {(auto.kilometraje || 0).toLocaleString('es-CL')} km ·{' '}
                          {ultimaOT
                            ? `Última orden: OT ${String(ultimaOT.numero).padStart(4, '0')} (${estadoInfo.label})`
                            : 'Sin órdenes registradas'}
                        </div>
                      </div>
                    );
                  })}

                  {!cargandoAutos && autosDelCliente.length === 0 && (
                    <div style={{ fontSize: '13px', color: '#64748B' }}>
                      Este cliente aún no tiene vehículos asociados. Puedes registrarlos desde la sección <strong>Vehículos</strong>.
                    </div>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div style={{ fontSize: '14px', color: '#64748B' }}>
              Selecciona un cliente de la lista para revisar su ficha.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
