const API_BASE_URL = 'http://127.0.0.1:8000/api';
const TOKEN_STORAGE_KEY = 'tecnimotor_auth_token';

let memoryToken = '';
let unauthorizedHandler = null;

export function getAuthToken() {
  if (memoryToken) return memoryToken;
  try {
    const stored = window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
    if (stored) {
      memoryToken = stored;
      return stored;
    }
  } catch {
    // Entornos sin sessionStorage
  }
  return '';
}

export function setAuthToken(token) {
  memoryToken = token || '';
  try {
    if (memoryToken) {
      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, memoryToken);
    } else {
      window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Entornos sin sessionStorage
  }
}

export function clearAuthToken() {
  setAuthToken('');
}

export function setOnUnauthorized(handler) {
  unauthorizedHandler = typeof handler === 'function' ? handler : null;
}

/**
 * Función auxiliar para realizar peticiones HTTP seguras y parsear errores.
 */
async function apiRequest(endpoint, options = {}) {
  const { skipAuth = false, ...fetchOptions } = options;
  const url = `${API_BASE_URL}${endpoint}`;
  const headers = {
    'Content-Type': 'application/json',
    ...fetchOptions.headers,
  };

  if (!skipAuth) {
    const token = getAuthToken();
    if (token) {
      headers.Authorization = `Token ${token}`;
    }
  }

  const config = {
    ...fetchOptions,
    headers,
  };

  try {
    const response = await fetch(url, config);

    if (!response.ok) {
      let errorMessage = `Error HTTP ${response.status}`;
      try {
        const errorData = await response.json();
        if (typeof errorData === 'object' && errorData !== null) {
          if (errorData.detail) {
            errorMessage = errorData.detail;
          } else if (errorData.error) {
            errorMessage = errorData.error;
          } else {
            const messages = Object.entries(errorData).map(([field, msgs]) => {
              const text = Array.isArray(msgs) ? msgs.join(' ') : String(msgs);
              if (field === 'non_field_errors' || field === 'detail') return text;
              const fieldLabel = field.charAt(0).toUpperCase() + field.slice(1).replace(/_/g, ' ');
              return `${fieldLabel}: ${text}`;
            });
            errorMessage = messages.join(' · ');
          }
        } else {
          errorMessage = String(errorData);
        }
      } catch {
        // Fallback si la respuesta no es JSON
      }

      if (response.status === 401 && !skipAuth) {
        clearAuthToken();
        if (unauthorizedHandler) {
          unauthorizedHandler(errorMessage);
        }
      }

      const apiError = new Error(errorMessage);
      apiError.status = response.status;
      throw apiError;
    }

    if (response.status === 204) {
      return null;
    }

    return await response.json();
  } catch (error) {
    if (error?.name !== 'AbortError') {
      console.error(`[API Error] ${fetchOptions.method || 'GET'} ${endpoint}:`, error);
    }
    throw error;
  }
}

// ========================================================
// Autenticación de Personal del Taller
// ========================================================

export async function loginTaller(username, password) {
  const data = await apiRequest('/login/', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
    skipAuth: true,
  });
  if (data?.token) {
    setAuthToken(data.token);
  }
  return data;
}

export async function logoutTaller() {
  try {
    if (getAuthToken()) {
      await apiRequest('/logout/', {
        method: 'POST',
      });
    }
  } catch {
    // Si el token ya expiró o falló la red, limpiamos la sesión local de todos modos
  } finally {
    clearAuthToken();
  }
}

export async function getSesionActual() {
  return await apiRequest('/sesion/');
}

// ========================================================
// Órdenes de Trabajo (OT)
// ========================================================

export async function getOrdenes(filters = {}) {
  const params = new URLSearchParams();
  if (filters.estado) params.append('estado', filters.estado);
  if (filters.search) params.append('search', filters.search);
  if (filters.mecanico) params.append('mecanico', filters.mecanico);
  if (filters.cliente) params.append('cliente', filters.cliente);
  if (filters.periodo) params.append('periodo', filters.periodo);
  if (filters.mes) params.append('mes', filters.mes);
  if (filters.fecha_desde) params.append('fecha_desde', filters.fecha_desde);
  if (filters.fecha_hasta) params.append('fecha_hasta', filters.fecha_hasta);

  const query = params.toString() ? `?${params.toString()}` : '';
  const data = await apiRequest(`/ordenes/${query}`);
  // Soporta tanto respuestas paginadas (DRF results) como arrays directos
  return data.results ? data.results : data;
}

export async function getOrden(numero) {
  return await apiRequest(`/ordenes/${numero}/`);
}

export async function createOrden(ordenData) {
  return await apiRequest('/ordenes/', {
    method: 'POST',
    body: JSON.stringify(ordenData),
  });
}

export async function updateOrden(numero, ordenData) {
  return await apiRequest(`/ordenes/${numero}/`, {
    method: 'PATCH',
    body: JSON.stringify(ordenData),
  });
}

export async function cambiarEstadoOrden(numero, nuevoEstado, observacion = '') {
  return await apiRequest(`/ordenes/${numero}/cambiar-estado/`, {
    method: 'POST',
    body: JSON.stringify({
      nuevo_estado: nuevoEstado,
      observacion,
    }),
  });
}

export async function notificarClienteOrden(numero, observacion = '') {
  return await apiRequest(`/ordenes/${numero}/notificar-cliente/`, {
    method: 'POST',
    body: JSON.stringify({ observacion }),
  });
}

export async function registrarCobroParcialOrden(numero, observacion = '') {
  return await apiRequest(`/ordenes/${numero}/registrar-cobro-parcial/`, {
    method: 'POST',
    body: JSON.stringify({ observacion }),
  });
}

export async function reingresoGarantiaOrden(numero, observacion = '') {
  return await apiRequest(`/ordenes/${numero}/reingreso-garantia/`, {
    method: 'POST',
    body: JSON.stringify({ observacion }),
  });
}

// ========================================================
// Clientes
// ========================================================

export async function getClientes(search = '', options = {}) {
  const params = new URLSearchParams();
  if (search) params.append('search', search);
  if (options.soloActivos) params.append('solo_activos', 'true');

  const query = params.toString() ? `?${params.toString()}` : '';
  const data = await apiRequest(`/clientes/${query}`);
  return data.results ? data.results : data;
}

export async function buscarClientesPaginado({
  search = '',
  nombre = '',
  rut = '',
  telefono = '',
  patente = '',
  estado = 'todos',
  soloActivos = true,
  page = 1,
  pageSize = 6,
  signal,
} = {}) {
  const params = new URLSearchParams();
  if (search.trim()) params.append('search', search.trim());
  if (nombre.trim()) params.append('nombre', nombre.trim());
  if (rut.trim()) params.append('rut', rut.trim());
  if (telefono.trim()) params.append('telefono', telefono.trim());
  if (patente.trim()) params.append('patente', patente.trim());
  if (soloActivos) {
    params.append('solo_activos', 'true');
  } else if (estado === 'activos') {
    params.append('activo', 'true');
  } else if (estado === 'deshabilitados') {
    params.append('activo', 'false');
  }
  params.append('page', String(page));
  params.append('page_size', String(pageSize));

  const data = await apiRequest(`/clientes/?${params.toString()}`, { signal });
  if (Array.isArray(data)) {
    return { results: data, count: data.length, next: null, previous: null, page, pageSize };
  }
  return {
    results: data.results || [],
    count: Number(data.count ?? (data.results ? data.results.length : 0)),
    next: data.next || null,
    previous: data.previous || null,
    page,
    pageSize,
  };
}

export async function verificarClientePorRut(rut) {
  const limpio = String(rut || '').trim();
  if (!limpio) return null;
  const params = new URLSearchParams({ rut_exacto: limpio, page_size: '1' });
  const data = await apiRequest(`/clientes/?${params.toString()}`);
  const results = data.results ? data.results : data;
  return results[0] || null;
}

export async function createCliente(clienteData) {
  return await apiRequest('/clientes/', {
    method: 'POST',
    body: JSON.stringify(clienteData),
  });
}

export async function updateCliente(id, clienteData) {
  return await apiRequest(`/clientes/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(clienteData),
  });
}

export async function deleteCliente(id) {
  return await apiRequest(`/clientes/${id}/`, {
    method: 'DELETE',
  });
}

// ========================================================
// Vehículos
// ========================================================

export async function getVehiculos(clienteId = null, search = '', options = {}) {
  const params = new URLSearchParams();
  if (clienteId) params.append('cliente', clienteId);
  if (search) params.append('search', search);
  if (options.soloActivos) params.append('solo_activos', 'true');
  if (options.clienteActivo) params.append('cliente_activo', 'true');

  const query = params.toString() ? `?${params.toString()}` : '';
  const data = await apiRequest(`/vehiculos/${query}`);
  return data.results ? data.results : data;
}

export async function buscarVehiculosPaginado({
  clienteId = null,
  search = '',
  patente = '',
  marca = '',
  modelo = '',
  anio = '',
  propietario = '',
  estado = 'todos',
  soloActivos = true,
  clienteActivo = true,
  page = 1,
  pageSize = 6,
  signal,
} = {}) {
  const params = new URLSearchParams();
  if (clienteId) params.append('cliente', String(clienteId));
  if (search.trim()) params.append('search', search.trim());
  if (patente.trim()) params.append('patente', patente.trim());
  if (marca.trim()) params.append('marca', marca.trim());
  if (modelo.trim()) params.append('modelo', modelo.trim());
  if (String(anio || '').trim()) params.append('anio', String(anio).trim());
  if (propietario.trim()) params.append('propietario', propietario.trim());
  if (soloActivos) {
    params.append('solo_activos', 'true');
  } else if (estado === 'activos') {
    params.append('activo', 'true');
  } else if (estado === 'deshabilitados') {
    params.append('activo', 'false');
  }
  if (clienteActivo) params.append('cliente_activo', 'true');
  params.append('page', String(page));
  params.append('page_size', String(pageSize));

  const data = await apiRequest(`/vehiculos/?${params.toString()}`, { signal });
  if (Array.isArray(data)) {
    return { results: data, count: data.length, next: null, previous: null, page, pageSize };
  }
  return {
    results: data.results || [],
    count: Number(data.count ?? (data.results ? data.results.length : 0)),
    next: data.next || null,
    previous: data.previous || null,
    page,
    pageSize,
  };
}

export async function verificarVehiculoPorPatente(patente) {
  const limpia = String(patente || '').trim();
  if (!limpia) return null;
  const params = new URLSearchParams({ patente_exacta: limpia, page_size: '1' });
  const data = await apiRequest(`/vehiculos/?${params.toString()}`);
  const results = data.results ? data.results : data;
  return results[0] || null;
}

export async function createVehiculo(vehiculoData) {
  return await apiRequest('/vehiculos/', {
    method: 'POST',
    body: JSON.stringify(vehiculoData),
  });
}

export async function updateVehiculo(id, vehiculoData) {
  return await apiRequest(`/vehiculos/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(vehiculoData),
  });
}

export async function deleteVehiculo(id) {
  return await apiRequest(`/vehiculos/${id}/`, {
    method: 'DELETE',
  });
}

// ========================================================
// Mecánicos / Usuarios
// ========================================================

export async function getMecanicos() {
  const data = await apiRequest('/mecanicos/');
  return data.results ? data.results : data;
}

export async function getUsuariosTaller() {
  const data = await apiRequest('/usuarios/');
  return data.results ? data.results : data;
}

export async function createUsuarioTaller(usuarioData) {
  return await apiRequest('/usuarios/', {
    method: 'POST',
    body: JSON.stringify(usuarioData),
  });
}

export async function updateUsuarioTaller(id, usuarioData) {
  return await apiRequest(`/usuarios/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(usuarioData),
  });
}

// ========================================================
// Consulta Pública de Clientes (HU-08 - Sin Fricción)
// ========================================================

export async function consultarOrdenPublica(rut, patente) {
  const params = new URLSearchParams({
    rut: rut.trim(),
    patente: patente.trim(),
  });
  return await apiRequest(`/consulta-publica/?${params.toString()}`, {
    skipAuth: true,
  });
}

// ========================================================
// Detalle de Repuestos (HU-10)
// ========================================================

export async function getRepuestos(ordenId) {
  const data = await apiRequest(`/repuestos/?orden=${ordenId}`);
  return data.results ? data.results : data;
}

export async function createRepuesto(repuestoData) {
  return await apiRequest('/repuestos/', {
    method: 'POST',
    body: JSON.stringify(repuestoData),
  });
}

export async function deleteRepuesto(id) {
  return await apiRequest(`/repuestos/${id}/`, {
    method: 'DELETE',
  });
}

// ========================================================
// Registro de Horas Hombre (HU-05)
// ========================================================

export async function getHoras(ordenId) {
  const data = await apiRequest(`/horas/?orden=${ordenId}`);
  return data.results ? data.results : data;
}

export async function createHora(horaData) {
  return await apiRequest('/horas/', {
    method: 'POST',
    body: JSON.stringify(horaData),
  });
}

export async function deleteHora(id) {
  return await apiRequest(`/horas/${id}/`, {
    method: 'DELETE',
  });
}

// ========================================================
// Control de Calidad (HU-07)
// ========================================================

export async function createControlCalidad(calidadData) {
  return await apiRequest('/controles-calidad/', {
    method: 'POST',
    body: JSON.stringify(calidadData),
  });
}

export async function updateControlCalidad(id, calidadData) {
  return await apiRequest(`/controles-calidad/${id}/`, {
    method: 'PATCH',
    body: JSON.stringify(calidadData),
  });
}


