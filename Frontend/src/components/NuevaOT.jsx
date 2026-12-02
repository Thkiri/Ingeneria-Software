import React, { useState, useEffect, useRef } from 'react';
import {
  Plus,
  Info,
  AlertCircle,
  ArrowLeft,
  Search,
  UserCheck,
  Car,
  UserPlus,
  ChevronLeft,
  ChevronRight,
  X,
} from 'lucide-react';
import {
  buscarClientesPaginado,
  verificarClientePorRut,
  createCliente,
  buscarVehiculosPaginado,
  verificarVehiculoPorPatente,
  createVehiculo,
  createOrden,
  getMecanicos,
} from '../services/api';
import {
  LIMITES_CAMPOS,
  formatearRut,
  validarRutChileno,
  limpiarTelefono,
  validarTelefonoNumerico,
  limpiarPatente,
  separarYValidarNombreCompleto,
} from '../utils/validaciones';
import {
  construirPrefillCliente,
  construirPrefillVehiculo,
  calcularTotalPaginas,
} from '../utils/busquedaNuevaOT';

const PAGE_SIZE = 6;
const DEBOUNCE_MS = 300;
const ANIO_ACTUAL = new Date().getFullYear();

const PAGINA_VACIA = {
  results: [],
  count: 0,
  next: null,
  previous: null,
  page: 1,
  pageSize: PAGE_SIZE,
};

export default function NuevaOT({ onCancel, onSuccess }) {
  const [formData, setFormData] = useState({
    nombreCompleto: '',
    rut: '',
    telefono: '',
    email: '',
    patente: '',
    marca: '',
    modelo: '',
    anio: ANIO_ACTUAL,
    kilometraje: '',
    motivoIngreso: '',
    mecanicoId: '',
  });

  // Catálogo ligero: al abrir Nueva OT solo se cargan mecánicos (NO clientes ni vehículos)
  const [mecanicos, setMecanicos] = useState([]);

  // Estado buscador paginado de Clientes
  const [clienteSeleccionado, setClienteSeleccionado] = useState(null);
  const [busquedaCliente, setBusquedaCliente] = useState('');
  const [paginaClientes, setPaginaClientes] = useState(1);
  const [clientesPage, setClientesPage] = useState(PAGINA_VACIA);
  const [buscandoClientes, setBuscandoClientes] = useState(false);
  const [busquedaClienteEjecutada, setBusquedaClienteEjecutada] = useState(false);
  const [explorarClientes, setExplorarClientes] = useState(false);
  const [modoNuevoCliente, setModoNuevoCliente] = useState(false);
  const [clienteDuplicado, setClienteDuplicado] = useState(null);

  // Estado buscador paginado de Vehículos
  const [vehiculoSeleccionado, setVehiculoSeleccionado] = useState(null);
  const [busquedaVehiculo, setBusquedaVehiculo] = useState('');
  const [paginaVehiculos, setPaginaVehiculos] = useState(1);
  const [vehiculosPage, setVehiculosPage] = useState(PAGINA_VACIA);
  const [buscandoVehiculos, setBuscandoVehiculos] = useState(false);
  const [busquedaVehiculoEjecutada, setBusquedaVehiculoEjecutada] = useState(false);
  const [explorarVehiculos, setExplorarVehiculos] = useState(false);
  const [modoNuevoVehiculo, setModoNuevoVehiculo] = useState(false);
  const [vehiculoDuplicado, setVehiculoDuplicado] = useState(null);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const inputNombreRef = useRef(null);
  const inputPatenteRef = useRef(null);

  useEffect(() => {
    getMecanicos()
      .then((mecanicosData) => setMecanicos(mecanicosData))
      .catch((err) => console.error('Error cargando mecánicos en Nueva OT:', err));
  }, []);

  // Búsqueda incremental paginada de clientes con pausa breve (debounce)
  useEffect(() => {
    const termino = busquedaCliente.trim();
    if (clienteSeleccionado || (!termino && !explorarClientes)) {
      setClientesPage(PAGINA_VACIA);
      setBuscandoClientes(false);
      setBusquedaClienteEjecutada(false);
      return undefined;
    }

    const controller = new AbortController();
    setBuscandoClientes(true);
    const espera = termino ? DEBOUNCE_MS : 80;
    const timer = setTimeout(async () => {
      try {
        const res = await buscarClientesPaginado({
          search: termino,
          soloActivos: true,
          page: paginaClientes,
          pageSize: PAGE_SIZE,
          signal: controller.signal,
        });
        setClientesPage(res);
        setBusquedaClienteEjecutada(true);
      } catch (err) {
        if (err?.name !== 'AbortError') {
          console.error('Error buscando clientes:', err);
          setClientesPage(PAGINA_VACIA);
        }
      } finally {
        if (!controller.signal.aborted) {
          setBuscandoClientes(false);
        }
      }
    }, espera);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [busquedaCliente, paginaClientes, clienteSeleccionado, explorarClientes]);

  // Búsqueda incremental paginada de vehículos:
  // - Con cliente seleccionado: busca sus vehículos activos (carga solo la página actual)
  // - Sin cliente seleccionado: permite buscar primero por patente (mín. 2 chars) o explorar página 1
  useEffect(() => {
    const termino = busquedaVehiculo.trim();
    if (vehiculoSeleccionado) {
      setVehiculosPage(PAGINA_VACIA);
      setBuscandoVehiculos(false);
      setBusquedaVehiculoEjecutada(false);
      return undefined;
    }

    const clienteId = clienteSeleccionado?.id || null;
    if (!clienteId && !explorarVehiculos && termino.length < 2) {
      setVehiculosPage(PAGINA_VACIA);
      setBuscandoVehiculos(false);
      setBusquedaVehiculoEjecutada(false);
      return undefined;
    }

    const controller = new AbortController();
    setBuscandoVehiculos(true);
    const espera = termino ? DEBOUNCE_MS : 100;
    const timer = setTimeout(async () => {
      try {
        const res = await buscarVehiculosPaginado({
          clienteId,
          search: termino,
          soloActivos: true,
          clienteActivo: true,
          page: paginaVehiculos,
          pageSize: PAGE_SIZE,
          signal: controller.signal,
        });
        setVehiculosPage(res);
        setBusquedaVehiculoEjecutada(true);
      } catch (err) {
        if (err?.name !== 'AbortError') {
          console.error('Error buscando vehículos:', err);
          setVehiculosPage(PAGINA_VACIA);
        }
      } finally {
        if (!controller.signal.aborted) {
          setBuscandoVehiculos(false);
        }
      }
    }, espera);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [clienteSeleccionado, busquedaVehiculo, paginaVehiculos, vehiculoSeleccionado, explorarVehiculos]);

  const limpiarVehiculo = () => {
    setVehiculoSeleccionado(null);
    setBusquedaVehiculo('');
    setPaginaVehiculos(1);
    setVehiculosPage(PAGINA_VACIA);
    setBusquedaVehiculoEjecutada(false);
    setExplorarVehiculos(false);
    setModoNuevoVehiculo(false);
    setVehiculoDuplicado(null);
    setFormData((prev) => ({
      ...prev,
      patente: '',
      marca: '',
      modelo: '',
      anio: ANIO_ACTUAL,
      kilometraje: '',
    }));
  };

  const seleccionarCliente = (cli, { conservarVehiculo = false } = {}) => {
    const cambioDeCliente = !clienteSeleccionado || clienteSeleccionado.id !== cli.id;
    setClienteSeleccionado(cli);
    setBusquedaCliente('');
    setPaginaClientes(1);
    setClientesPage(PAGINA_VACIA);
    setBusquedaClienteEjecutada(false);
    setExplorarClientes(false);
    setModoNuevoCliente(false);
    setClienteDuplicado(null);
    setErrorMsg('');

    setFormData((prev) => ({
      ...prev,
      nombreCompleto: cli.nombre_completo || `${cli.nombre} ${cli.apellido}`.trim(),
      rut: cli.rut || '',
      telefono: cli.telefono || '',
      email: cli.email || '',
      ...(!conservarVehiculo && cambioDeCliente
        ? {
            patente: '',
            marca: '',
            modelo: '',
            anio: ANIO_ACTUAL,
            kilometraje: '',
          }
        : {}),
    }));

    if (!conservarVehiculo && cambioDeCliente) {
      setVehiculoSeleccionado(null);
      setBusquedaVehiculo('');
      setPaginaVehiculos(1);
      setVehiculosPage(PAGINA_VACIA);
      setBusquedaVehiculoEjecutada(false);
      setModoNuevoVehiculo(false);
      setVehiculoDuplicado(null);
    }
  };

  const handleCambiarCliente = () => {
    setClienteSeleccionado(null);
    setBusquedaCliente('');
    setPaginaClientes(1);
    setClientesPage(PAGINA_VACIA);
    setBusquedaClienteEjecutada(false);
    setExplorarClientes(false);
    setModoNuevoCliente(false);
    setClienteDuplicado(null);
    setFormData((prev) => ({
      ...prev,
      nombreCompleto: '',
      rut: '',
      telefono: '',
      email: '',
    }));
    // Al cambiar de cliente siempre se limpia el vehículo seleccionado
    limpiarVehiculo();
  };

  const seleccionarVehiculo = (veh) => {
    setVehiculoSeleccionado(veh);
    setBusquedaVehiculo('');
    setPaginaVehiculos(1);
    setVehiculosPage(PAGINA_VACIA);
    setBusquedaVehiculoEjecutada(false);
    setExplorarVehiculos(false);
    setModoNuevoVehiculo(false);
    setVehiculoDuplicado(null);
    setErrorMsg('');

    // Si se buscó primero por patente (sin cliente o con otro cliente), cargar el cliente asociado
    const propietario = veh.cliente_detalle;
    if (propietario && (!clienteSeleccionado || clienteSeleccionado.id !== propietario.id)) {
      seleccionarCliente(propietario, { conservarVehiculo: true });
    }

    setFormData((prev) => ({
      ...prev,
      patente: veh.patente || '',
      marca: veh.marca || '',
      modelo: veh.modelo || '',
      anio: veh.anio || ANIO_ACTUAL,
      kilometraje: veh.kilometraje ?? 0,
    }));
  };

  const handleActivarCrearCliente = () => {
    setClienteSeleccionado(null);
    setModoNuevoCliente(true);
    setExplorarClientes(false);
    setClienteDuplicado(null);
    setFormData((prev) => construirPrefillCliente(busquedaCliente, prev));
    setBusquedaCliente('');
    setClientesPage(PAGINA_VACIA);
    setBusquedaClienteEjecutada(false);
    setTimeout(() => inputNombreRef.current?.focus(), 0);
  };

  const handleActivarRegistrarVehiculo = () => {
    setVehiculoSeleccionado(null);
    setModoNuevoVehiculo(true);
    setExplorarVehiculos(false);
    setVehiculoDuplicado(null);
    setFormData((prev) => construirPrefillVehiculo(busquedaVehiculo, prev));
    setBusquedaVehiculo('');
    setVehiculosPage(PAGINA_VACIA);
    setBusquedaVehiculoEjecutada(false);
    setTimeout(() => inputPatenteRef.current?.focus(), 0);
  };

  const handleVerificarRutDuplicado = async (rutValor) => {
    if (clienteSeleccionado) return;
    const limpio = String(rutValor || '').trim();
    if (!limpio || !validarRutChileno(limpio).valido) {
      setClienteDuplicado(null);
      return;
    }
    try {
      const existente = await verificarClientePorRut(limpio);
      setClienteDuplicado(existente || null);
    } catch {
      // Se revalida igualmente al confirmar la OT
    }
  };

  const handleVerificarPatenteDuplicada = async (patenteValor) => {
    if (vehiculoSeleccionado) return;
    const limpia = limpiarPatente(patenteValor);
    if (limpia.length < 5) {
      setVehiculoDuplicado(null);
      return;
    }
    try {
      const existente = await verificarVehiculoPorPatente(limpia);
      setVehiculoDuplicado(existente || null);
    } catch {
      // Se revalida igualmente al confirmar la OT
    }
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    if (name === 'rut') setClienteDuplicado(null);
    if (name === 'patente') setVehiculoDuplicado(null);
    setFormData((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');

    if (!formData.nombreCompleto || !formData.rut || !formData.telefono) {
      setErrorMsg('Por favor completa todos los datos obligatorios del cliente.');
      return;
    }
    const valNombre = separarYValidarNombreCompleto(formData.nombreCompleto);
    if (!valNombre.valido) {
      setErrorMsg(valNombre.mensaje);
      return;
    }
    const valRut = validarRutChileno(formData.rut);
    if (!valRut.valido) {
      setErrorMsg(valRut.mensaje);
      return;
    }
    const valTel = validarTelefonoNumerico(formData.telefono);
    if (!valTel.valido) {
      setErrorMsg(valTel.mensaje);
      return;
    }
    if (!formData.patente || !formData.marca || !formData.modelo || !formData.motivoIngreso) {
      setErrorMsg('Por favor completa los datos del vehículo y el motivo de ingreso.');
      return;
    }

    setLoading(true);

    try {
      const { nombre, apellido } = valNombre;

      // 1. Comprobar duplicados ANTES de crear cliente o vehículo (evita duplicados y registros huérfanos)
      let clienteFinal = clienteSeleccionado;
      if (!clienteFinal) {
        const clienteExistente = await verificarClientePorRut(formData.rut.trim());
        if (clienteExistente) {
          setClienteDuplicado(clienteExistente);
          if (clienteExistente.activo === false) {
            setErrorMsg(
              `El RUT ${clienteExistente.rut} pertenece a ${clienteExistente.nombre_completo}, quien está deshabilitado. Reactívalo en Clientes antes de crear una OT.`
            );
          } else {
            setErrorMsg(
              `El RUT ${clienteExistente.rut} ya está registrado para ${clienteExistente.nombre_completo}. Selecciónalo para evitar duplicados.`
            );
          }
          return;
        }
      }

      let vehiculoFinal = vehiculoSeleccionado;
      if (!vehiculoFinal) {
        const vehiculoExistente = await verificarVehiculoPorPatente(formData.patente.trim());
        if (vehiculoExistente) {
          setVehiculoDuplicado(vehiculoExistente);
          if (vehiculoExistente.activo === false) {
            setErrorMsg(
              `La patente ${vehiculoExistente.patente} ya existe pero está deshabilitada. Reactívala en Vehículos antes de crear una OT.`
            );
          } else if (vehiculoExistente.cliente_detalle?.activo === false) {
            setErrorMsg(
              `La patente ${vehiculoExistente.patente} pertenece a un cliente deshabilitado (${vehiculoExistente.cliente_detalle.nombre_completo}). Reactívalo en Clientes.`
            );
          } else {
            const dueno = vehiculoExistente.cliente_detalle;
            setErrorMsg(
              `La patente ${vehiculoExistente.patente} ya está registrada${dueno ? ` para ${dueno.nombre_completo} (RUT ${dueno.rut})` : ''}. Selecciónala para evitar duplicados.`
            );
          }
          return;
        }
      } else if (clienteFinal && vehiculoFinal.cliente !== clienteFinal.id) {
        setErrorMsg(
          `El vehículo ${vehiculoFinal.patente} no pertenece al cliente seleccionado. Selecciona un vehículo válido.`
        );
        return;
      }

      // 2. Crear cliente nuevo si corresponde
      if (!clienteFinal) {
        clienteFinal = await createCliente({
          rut: formData.rut.trim(),
          nombre,
          apellido,
          telefono: formData.telefono.trim(),
          email: formData.email.trim(),
        });
      }

      // 3. Crear vehículo nuevo si corresponde
      if (!vehiculoFinal) {
        vehiculoFinal = await createVehiculo({
          patente: limpiarPatente(formData.patente),
          marca: formData.marca.trim(),
          modelo: formData.modelo.trim(),
          anio: parseInt(formData.anio, 10) || ANIO_ACTUAL,
          kilometraje: parseInt(formData.kilometraje, 10) || 0,
          cliente: clienteFinal.id,
        });
      }

      // 4. Crear la Orden de Trabajo
      const nuevaOrden = await createOrden({
        cliente: clienteFinal.id,
        vehiculo: vehiculoFinal.id,
        mecanico_asignado: formData.mecanicoId ? parseInt(formData.mecanicoId, 10) : null,
        diagnostico: formData.motivoIngreso.trim(),
        estado: 'ING',
      });

      onSuccess(nuevaOrden);
    } catch (err) {
      setErrorMsg(err.message || 'Error al registrar la orden de trabajo.');
    } finally {
      setLoading(false);
    }
  };

  const fechaHoy = new Intl.DateTimeFormat('es-CL', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(new Date());

  const horaActual = new Date().toLocaleTimeString('es-CL', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });

  const totalPaginasClientes = calcularTotalPaginas(clientesPage.count, PAGE_SIZE);
  const totalPaginasVehiculos = calcularTotalPaginas(vehiculosPage.count, PAGE_SIZE);
  const camposClienteBloqueados = Boolean(clienteSeleccionado);
  const camposVehiculoBloqueados = Boolean(vehiculoSeleccionado);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* Encabezado */}
      <div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', color: 'var(--text-muted)' }}>
          <button
            type="button"
            onClick={onCancel}
            style={{ background: 'none', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '4px' }}
          >
            <ArrowLeft size={14} /> Órdenes de trabajo
          </button>
          <span>/</span>
          <span>Nueva OT</span>
        </div>
        <h2 style={{ fontSize: '24px', fontWeight: 700, marginTop: '8px' }}>Nueva OT</h2>
        <p style={{ fontSize: '14px', color: 'var(--text-muted)', marginTop: '2px' }}>
          Busca por cliente o directamente por patente, o registra un cliente y vehículo nuevo sin perder lo ingresado.
        </p>
      </div>

      {errorMsg && (
        <div style={{
          background: '#FEE2E2',
          border: '1px solid #FCA5A5',
          color: '#991B1B',
          padding: '12px 16px',
          borderRadius: '8px',
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          fontSize: '14px',
        }}>
          <AlertCircle size={18} style={{ flexShrink: 0 }} />
          <span>{errorMsg}</span>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="form-grid">
          {/* Columna Izquierda: Formularios */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
            {/* 01 Datos del Cliente */}
            <div className="form-card">
              <div className="form-section-title" style={{ justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <span className="form-section-number">01</span>
                  <span>Datos del cliente</span>
                </div>
                {modoNuevoCliente && !clienteSeleccionado && (
                  <span style={{
                    fontSize: '11px',
                    fontWeight: 700,
                    background: '#FFF7ED',
                    color: '#C2410C',
                    border: '1px solid #FDBA74',
                    padding: '3px 10px',
                    borderRadius: '999px',
                  }}>
                    Creando cliente nuevo
                  </span>
                )}
              </div>

              {/* Buscador incremental de clientes */}
              <div style={{
                marginBottom: '16px',
                background: '#F8FAFC',
                padding: '14px',
                borderRadius: '10px',
                border: '1px solid #E2E8F0',
                display: 'flex',
                flexDirection: 'column',
                gap: '10px',
              }}>
                {clienteSeleccionado ? (
                  <div style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: '12px',
                    background: '#ECFDF5',
                    border: '1px solid #A7F3D0',
                    borderRadius: '8px',
                    padding: '10px 14px',
                    flexWrap: 'wrap',
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <UserCheck size={18} color="#047857" />
                      <div>
                        <div style={{ fontSize: '14px', fontWeight: 700, color: '#065F46' }}>
                          {clienteSeleccionado.nombre_completo}
                        </div>
                        <div style={{ fontSize: '12px', color: '#047857' }}>
                          RUT {clienteSeleccionado.rut} · Tel: {clienteSeleccionado.telefono}
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={handleCambiarCliente}
                      style={{ height: '32px', padding: '0 10px', fontSize: '12px' }}
                    >
                      <X size={14} />
                      <span>Cambiar cliente</span>
                    </button>
                  </div>
                ) : (
                  <>
                    <label style={{ fontSize: '12px', fontWeight: 700, color: '#1E3A8A' }}>
                      Buscar cliente registrado (RUT, nombre o apellido)
                    </label>
                    <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                      <div className="search-input-wrapper" style={{ flex: 1 }}>
                        <Search size={16} />
                        <input
                          type="text"
                          className="input-control"
                          placeholder="Ej. María González, Pérez o 12.345.678-5..."
                          value={busquedaCliente}
                          onChange={(e) => {
                            setBusquedaCliente(e.target.value);
                            setPaginaClientes(1);
                          }}
                        />
                      </div>
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() => {
                          setPaginaClientes(1);
                          setExplorarClientes((prev) => !prev);
                        }}
                        style={{ height: '42px', padding: '0 12px', fontSize: '12px', whiteSpace: 'nowrap' }}
                      >
                        {explorarClientes ? 'Ocultar lista' : 'Ver lista'}
                      </button>
                    </div>

                    {buscandoClientes && (
                      <div style={{ fontSize: '12px', color: '#64748B' }}>
                        Buscando clientes activos...
                      </div>
                    )}

                    {!buscandoClientes && clientesPage.results.length > 0 && (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                        {clientesPage.results.map((c) => (
                          <button
                            key={c.id}
                            type="button"
                            onClick={() => seleccionarCliente(c)}
                            style={{
                              width: '100%',
                              textAlign: 'left',
                              padding: '10px 12px',
                              borderRadius: '8px',
                              border: '1px solid #CBD5E1',
                              background: '#FFFFFF',
                              cursor: 'pointer',
                              display: 'flex',
                              justifyContent: 'space-between',
                              alignItems: 'center',
                              gap: '10px',
                            }}
                          >
                            <div>
                              <div style={{ fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>
                                {c.nombre_completo}
                              </div>
                              <div style={{ fontSize: '12px', color: '#475569' }}>
                                RUT <strong>{c.rut}</strong> · Tel: {c.telefono}
                              </div>
                            </div>
                            <span style={{ fontSize: '11px', fontWeight: 700, color: 'var(--primary)' }}>
                              Seleccionar
                            </span>
                          </button>
                        ))}

                        {clientesPage.count > PAGE_SIZE && (
                          <div style={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            paddingTop: '6px',
                            fontSize: '12px',
                            color: '#475569',
                          }}>
                            <span>
                              Página {paginaClientes} de {totalPaginasClientes} ({clientesPage.count} resultados)
                            </span>
                            <div style={{ display: 'flex', gap: '6px' }}>
                              <button
                                type="button"
                                className="btn-secondary"
                                disabled={!clientesPage.previous}
                                onClick={() => setPaginaClientes((p) => Math.max(1, p - 1))}
                                style={{ height: '30px', padding: '0 8px', fontSize: '12px' }}
                              >
                                <ChevronLeft size={14} /> Anterior
                              </button>
                              <button
                                type="button"
                                className="btn-secondary"
                                disabled={!clientesPage.next}
                                onClick={() => setPaginaClientes((p) => p + 1)}
                                style={{ height: '30px', padding: '0 8px', fontSize: '12px' }}
                              >
                                Siguiente <ChevronRight size={14} />
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    )}

                    {!buscandoClientes && busquedaClienteEjecutada && clientesPage.results.length === 0 && (
                      <div style={{
                        background: '#FFF7ED',
                        border: '1px solid #FDBA74',
                        borderRadius: '8px',
                        padding: '10px 12px',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: '10px',
                        flexWrap: 'wrap',
                      }}>
                        <span style={{ fontSize: '12px', color: '#9A3412' }}>
                          No se encontraron clientes activos para <strong>“{busquedaCliente.trim()}”</strong>.
                        </span>
                        <button
                          type="button"
                          className="btn-primary"
                          onClick={handleActivarCrearCliente}
                          style={{ height: '32px', padding: '0 12px', fontSize: '12px' }}
                        >
                          <UserPlus size={14} />
                          <span>Crear cliente</span>
                        </button>
                      </div>
                    )}
                  </>
                )}
              </div>

              {clienteDuplicado && !clienteSeleccionado && (
                <div style={{
                  marginBottom: '14px',
                  padding: '10px 12px',
                  borderRadius: '8px',
                  background: clienteDuplicado.activo ? '#FFFBEB' : '#FEF2F2',
                  border: clienteDuplicado.activo ? '1px solid #FDE68A' : '1px solid #FECACA',
                  color: clienteDuplicado.activo ? '#92400E' : '#991B1B',
                  fontSize: '12px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '10px',
                  flexWrap: 'wrap',
                }}>
                  <span>
                    {clienteDuplicado.activo
                      ? `El RUT ${clienteDuplicado.rut} ya pertenece a ${clienteDuplicado.nombre_completo}.`
                      : `El RUT ${clienteDuplicado.rut} pertenece a ${clienteDuplicado.nombre_completo} (deshabilitado). Reactívalo en Clientes.`}
                  </span>
                  {clienteDuplicado.activo && (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => seleccionarCliente(clienteDuplicado)}
                      style={{ height: '30px', padding: '0 10px', fontSize: '12px' }}
                    >
                      Usar este cliente
                    </button>
                  )}
                </div>
              )}

              <div className="form-row">
                <div className="form-group">
                  <label>Nombre completo *</label>
                  <input
                    ref={inputNombreRef}
                    type="text"
                    name="nombreCompleto"
                    className="input-control"
                    maxLength={LIMITES_CAMPOS.cliente.nombreCompleto}
                    placeholder="Ej. María González"
                    value={formData.nombreCompleto}
                    onChange={handleChange}
                    readOnly={camposClienteBloqueados}
                    style={camposClienteBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>RUT *</label>
                  <input
                    type="text"
                    name="rut"
                    className="input-control"
                    maxLength={LIMITES_CAMPOS.cliente.rut}
                    placeholder="Ej. 12.345.678-5"
                    value={formData.rut}
                    onChange={(e) => handleChange({ target: { name: 'rut', value: formatearRut(e.target.value) } })}
                    onBlur={(e) => handleVerificarRutDuplicado(e.target.value)}
                    readOnly={camposClienteBloqueados}
                    style={camposClienteBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                    required
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Teléfono *</label>
                  <input
                    type="text"
                    name="telefono"
                    className="input-control"
                    maxLength={LIMITES_CAMPOS.cliente.telefono}
                    placeholder="Ej. 912345678"
                    value={formData.telefono}
                    onChange={(e) => handleChange({ target: { name: 'telefono', value: limpiarTelefono(e.target.value) } })}
                    readOnly={camposClienteBloqueados}
                    style={camposClienteBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Correo electrónico (opcional)</label>
                  <input
                    type="email"
                    name="email"
                    className="input-control"
                    maxLength={LIMITES_CAMPOS.cliente.email}
                    placeholder="Ej. nombre@correo.cl"
                    value={formData.email}
                    onChange={handleChange}
                    readOnly={camposClienteBloqueados}
                    style={camposClienteBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                  />
                </div>
              </div>
            </div>

            {/* 02 Datos del Vehículo */}
            <div className="form-card">
              <div className="form-section-title" style={{ justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <span className="form-section-number">02</span>
                  <span>Datos del vehículo</span>
                </div>
                {modoNuevoVehiculo && !vehiculoSeleccionado && (
                  <span style={{
                    fontSize: '11px',
                    fontWeight: 700,
                    background: '#FFF7ED',
                    color: '#C2410C',
                    border: '1px solid #FDBA74',
                    padding: '3px 10px',
                    borderRadius: '999px',
                  }}>
                    Registrando vehículo nuevo
                  </span>
                )}
              </div>

              {/* Buscador incremental de vehículos (por cliente o directamente por patente) */}
              <div style={{
                marginBottom: '16px',
                background: '#F8FAFC',
                padding: '14px',
                borderRadius: '10px',
                border: '1px solid #E2E8F0',
                display: 'flex',
                flexDirection: 'column',
                gap: '10px',
              }}>
                {vehiculoSeleccionado ? (
                  <div style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: '12px',
                    background: '#ECFDF5',
                    border: '1px solid #A7F3D0',
                    borderRadius: '8px',
                    padding: '10px 14px',
                    flexWrap: 'wrap',
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                      <Car size={18} color="#047857" />
                      <div>
                        <div style={{ fontSize: '14px', fontWeight: 700, color: '#065F46' }}>
                          {vehiculoSeleccionado.patente} — {vehiculoSeleccionado.marca} {vehiculoSeleccionado.modelo} ({vehiculoSeleccionado.anio})
                        </div>
                        <div style={{ fontSize: '12px', color: '#047857' }}>
                          Kilometraje registrado: {Number(vehiculoSeleccionado.kilometraje || 0).toLocaleString('es-CL')} km
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={limpiarVehiculo}
                      style={{ height: '32px', padding: '0 10px', fontSize: '12px' }}
                    >
                      <X size={14} />
                      <span>Cambiar vehículo</span>
                    </button>
                  </div>
                ) : (
                  <>
                    <label style={{ fontSize: '12px', fontWeight: 700, color: '#1E3A8A' }}>
                      {clienteSeleccionado
                        ? `Buscar vehículos activos de ${clienteSeleccionado.nombre_completo} (patente, marca o modelo)`
                        : '¿Solo conoces la patente? Búscala aquí para cargar el vehículo y su cliente'}
                    </label>
                    <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                      <div className="search-input-wrapper" style={{ flex: 1 }}>
                        <Search size={16} />
                        <input
                          type="text"
                          className="input-control"
                          placeholder={
                            clienteSeleccionado
                              ? 'Ej. GHKL45, Toyota o Hilux...'
                              : 'Ingresa al menos 2 caracteres de la patente (ej. GHKL45)...'
                          }
                          value={busquedaVehiculo}
                          onChange={(e) => {
                            setBusquedaVehiculo(e.target.value);
                            setPaginaVehiculos(1);
                          }}
                        />
                      </div>
                      {!clienteSeleccionado && (
                        <button
                          type="button"
                          className="btn-secondary"
                          onClick={() => {
                            setPaginaVehiculos(1);
                            setExplorarVehiculos((prev) => !prev);
                          }}
                          style={{ height: '42px', padding: '0 12px', fontSize: '12px', whiteSpace: 'nowrap' }}
                        >
                          {explorarVehiculos ? 'Ocultar lista' : 'Ver lista'}
                        </button>
                      )}
                    </div>

                    {buscandoVehiculos && (
                      <div style={{ fontSize: '12px', color: '#64748B' }}>
                        Buscando vehículos activos...
                      </div>
                    )}

                    {!buscandoVehiculos && vehiculosPage.results.length > 0 && (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                        {vehiculosPage.results.map((v) => (
                          <button
                            key={v.id}
                            type="button"
                            onClick={() => seleccionarVehiculo(v)}
                            style={{
                              width: '100%',
                              textAlign: 'left',
                              padding: '10px 12px',
                              borderRadius: '8px',
                              border: '1px solid #CBD5E1',
                              background: '#FFFFFF',
                              cursor: 'pointer',
                              display: 'flex',
                              justifyContent: 'space-between',
                              alignItems: 'center',
                              gap: '10px',
                            }}
                          >
                            <div>
                              <div style={{ fontSize: '13px', fontWeight: 700, color: '#0F172A' }}>
                                {v.patente} — {v.marca} {v.modelo} ({v.anio})
                              </div>
                              {!clienteSeleccionado && v.cliente_detalle && (
                                <div style={{ fontSize: '12px', color: '#475569' }}>
                                  Cliente: <strong>{v.cliente_detalle.nombre_completo}</strong> · RUT {v.cliente_detalle.rut}
                                </div>
                              )}
                            </div>
                            <span style={{ fontSize: '11px', fontWeight: 700, color: 'var(--primary)' }}>
                              {clienteSeleccionado ? 'Seleccionar' : 'Cargar con cliente'}
                            </span>
                          </button>
                        ))}

                        {vehiculosPage.count > PAGE_SIZE && (
                          <div style={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            paddingTop: '6px',
                            fontSize: '12px',
                            color: '#475569',
                          }}>
                            <span>
                              Página {paginaVehiculos} de {totalPaginasVehiculos} ({vehiculosPage.count} resultados)
                            </span>
                            <div style={{ display: 'flex', gap: '6px' }}>
                              <button
                                type="button"
                                className="btn-secondary"
                                disabled={!vehiculosPage.previous}
                                onClick={() => setPaginaVehiculos((p) => Math.max(1, p - 1))}
                                style={{ height: '30px', padding: '0 8px', fontSize: '12px' }}
                              >
                                <ChevronLeft size={14} /> Anterior
                              </button>
                              <button
                                type="button"
                                className="btn-secondary"
                                disabled={!vehiculosPage.next}
                                onClick={() => setPaginaVehiculos((p) => p + 1)}
                                style={{ height: '30px', padding: '0 8px', fontSize: '12px' }}
                              >
                                Siguiente <ChevronRight size={14} />
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    )}

                    {!buscandoVehiculos && busquedaVehiculoEjecutada && vehiculosPage.results.length === 0 && (
                      <div style={{
                        background: '#FFF7ED',
                        border: '1px solid #FDBA74',
                        borderRadius: '8px',
                        padding: '10px 12px',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: '10px',
                        flexWrap: 'wrap',
                      }}>
                        <span style={{ fontSize: '12px', color: '#9A3412' }}>
                          {busquedaVehiculo.trim()
                            ? <>No se encontraron vehículos activos para <strong>“{busquedaVehiculo.trim()}”</strong>.</>
                            : 'Este cliente aún no tiene vehículos activos registrados.'}
                        </span>
                        <button
                          type="button"
                          className="btn-primary"
                          onClick={handleActivarRegistrarVehiculo}
                          style={{ height: '32px', padding: '0 12px', fontSize: '12px' }}
                        >
                          <Plus size={14} />
                          <span>Registrar vehículo</span>
                        </button>
                      </div>
                    )}
                  </>
                )}
              </div>

              {vehiculoDuplicado && !vehiculoSeleccionado && (
                <div style={{
                  marginBottom: '14px',
                  padding: '10px 12px',
                  borderRadius: '8px',
                  background: vehiculoDuplicado.activo && vehiculoDuplicado.cliente_detalle?.activo !== false
                    ? '#FFFBEB'
                    : '#FEF2F2',
                  border: vehiculoDuplicado.activo && vehiculoDuplicado.cliente_detalle?.activo !== false
                    ? '1px solid #FDE68A'
                    : '1px solid #FECACA',
                  color: vehiculoDuplicado.activo && vehiculoDuplicado.cliente_detalle?.activo !== false
                    ? '#92400E'
                    : '#991B1B',
                  fontSize: '12px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '10px',
                  flexWrap: 'wrap',
                }}>
                  <span>
                    {!vehiculoDuplicado.activo
                      ? `La patente ${vehiculoDuplicado.patente} ya existe pero está deshabilitada. Reactívala en Vehículos.`
                      : vehiculoDuplicado.cliente_detalle?.activo === false
                        ? `La patente ${vehiculoDuplicado.patente} pertenece a un cliente deshabilitado (${vehiculoDuplicado.cliente_detalle.nombre_completo}).`
                        : `La patente ${vehiculoDuplicado.patente} ya está registrada para ${vehiculoDuplicado.cliente_detalle?.nombre_completo || 'otro cliente'} (RUT ${vehiculoDuplicado.cliente_detalle?.rut || '—'}).`}
                  </span>
                  {vehiculoDuplicado.activo && vehiculoDuplicado.cliente_detalle?.activo !== false && (
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => seleccionarVehiculo(vehiculoDuplicado)}
                      style={{ height: '30px', padding: '0 10px', fontSize: '12px' }}
                    >
                      {clienteSeleccionado && vehiculoDuplicado.cliente === clienteSeleccionado.id
                        ? 'Usar este vehículo'
                        : 'Cargar vehículo y su cliente'}
                    </button>
                  )}
                </div>
              )}

              <div className="form-row">
                <div className="form-group">
                  <label>Patente *</label>
                  <input
                    ref={inputPatenteRef}
                    type="text"
                    name="patente"
                    className="input-control"
                    maxLength={LIMITES_CAMPOS.vehiculo.patente}
                    placeholder="Ej. GHKL45"
                    value={formData.patente}
                    onChange={(e) => handleChange({ target: { name: 'patente', value: limpiarPatente(e.target.value) } })}
                    onBlur={(e) => handleVerificarPatenteDuplicada(e.target.value)}
                    readOnly={camposVehiculoBloqueados}
                    style={camposVehiculoBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Marca *</label>
                  <input
                    type="text"
                    name="marca"
                    className="input-control"
                    maxLength={LIMITES_CAMPOS.vehiculo.marca}
                    placeholder="Ej. Toyota"
                    value={formData.marca}
                    onChange={handleChange}
                    readOnly={camposVehiculoBloqueados}
                    style={camposVehiculoBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                    required
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Modelo *</label>
                  <input
                    type="text"
                    name="modelo"
                    className="input-control"
                    maxLength={LIMITES_CAMPOS.vehiculo.modelo}
                    placeholder="Ej. Yaris"
                    value={formData.modelo}
                    onChange={handleChange}
                    readOnly={camposVehiculoBloqueados}
                    style={camposVehiculoBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Año *</label>
                  <input
                    type="number"
                    name="anio"
                    className="input-control"
                    placeholder="Ej. 2020"
                    value={formData.anio}
                    onChange={handleChange}
                    readOnly={camposVehiculoBloqueados}
                    style={camposVehiculoBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                    required
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Kilometraje actual (km) *</label>
                  <input
                    type="number"
                    name="kilometraje"
                    className="input-control"
                    placeholder="Ej. 85000"
                    value={formData.kilometraje}
                    onChange={handleChange}
                    readOnly={camposVehiculoBloqueados}
                    style={camposVehiculoBloqueados ? { background: '#F8FAFC', color: '#334155' } : undefined}
                    required
                  />
                </div>

                <div className="form-group">
                  <label>Mecánico asignado (opcional)</label>
                  <select
                    name="mecanicoId"
                    className="input-control"
                    value={formData.mecanicoId}
                    onChange={handleChange}
                  >
                    <option value="">Sin asignar aún</option>
                    {mecanicos.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.nombre_completo || m.username}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="form-group">
                <label>Motivo de ingreso *</label>
                <textarea
                  name="motivoIngreso"
                  placeholder="Describe la falla o el servicio que solicita el cliente..."
                  value={formData.motivoIngreso}
                  onChange={handleChange}
                  required
                />
                <span className="helper-text">
                  Incluye síntomas, desde cuándo ocurren y observaciones de recepción.
                </span>
              </div>
            </div>
          </div>

          {/* Columna Derecha: Tarjeta Informativa de Ingreso */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
            <div className="form-card" style={{ background: '#FFFFFF' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '15px', fontWeight: 700 }}>
                <span>📋 Registro de ingreso</span>
              </div>
              <p style={{ fontSize: '13px', color: 'var(--text-muted)' }}>
                Estos datos se asignan automáticamente al crear la OT.
              </p>

              <hr style={{ border: 'none', borderTop: '1px solid var(--border-subtle)' }} />

              <div>
                <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Fecha de ingreso</div>
                <div style={{ fontSize: '15px', fontWeight: 700, marginTop: '2px' }}>{fechaHoy}</div>
              </div>

              <div>
                <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                  Hora de ingreso · Hora de Chile
                </div>
                <div style={{ fontSize: '15px', fontWeight: 700, marginTop: '2px' }}>{horaActual} hrs</div>
              </div>

              <hr style={{ border: 'none', borderTop: '1px solid var(--border-subtle)' }} />

              <div>
                <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '6px' }}>Estado inicial</div>
                <span className="badge badge-ing" style={{ width: 'auto', display: 'inline-block', padding: '6px 14px' }}>
                  Ingresada
                </span>
              </div>

              <p style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '6px' }}>
                La orden quedará disponible en el tablero de órdenes de trabajo.
              </p>
            </div>

            <div style={{
              background: '#F8FAFC',
              border: '1px solid var(--border-color)',
              borderRadius: '10px',
              padding: '14px',
              display: 'flex',
              gap: '10px',
              alignItems: 'flex-start',
              fontSize: '12px',
              color: 'var(--text-muted)',
            }}>
              <Info size={18} color="var(--primary)" style={{ flexShrink: 0, marginTop: '2px' }} />
              <span>Revisa los datos de contacto y la patente antes de crear la OT para asegurar la trazabilidad.</span>
            </div>
          </div>
        </div>

        {/* Acciones al pie */}
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginTop: '28px',
          paddingTop: '20px',
          borderTop: '1px solid var(--border-color)',
        }}>
          <span style={{ fontSize: '13px', color: 'var(--text-muted)' }}>
            * Campos obligatorios
          </span>

          <div style={{ display: 'flex', gap: '12px' }}>
            <button
              type="button"
              className="btn-secondary"
              onClick={onCancel}
              disabled={loading}
            >
              Cancelar
            </button>

            <button
              type="submit"
              className="btn-primary"
              disabled={loading}
              style={{ opacity: loading ? 0.7 : 1 }}
            >
              <Plus size={18} />
              <span>{loading ? 'Creando...' : 'Crear OT'}</span>
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
