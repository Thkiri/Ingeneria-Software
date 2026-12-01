import React, { useState, useEffect, useCallback } from 'react';
import Sidebar from './components/Sidebar';
import Topbar from './components/Topbar';
import Dashboard from './components/Dashboard';
import NuevaOT from './components/NuevaOT';
import DetalleOTModal from './components/DetalleOTModal';
import ConsultaCliente from './components/ConsultaCliente';
import LoginTaller, { USUARIOS_DEMO } from './components/LoginTaller';
import VistaRecepcion from './components/VistaRecepcion';
import VistaClientes from './components/VistaClientes';
import VistaVehiculos from './components/VistaVehiculos';
import VistaMecanico from './components/VistaMecanico';
import VistaCobros from './components/VistaCobros';
import VistaUsuarios from './components/VistaUsuarios';
import {
  getOrdenes,
  getMecanicos,
  getAuthToken,
  getSesionActual,
  loginTaller,
  logoutTaller,
  setOnUnauthorized,
} from './services/api';
import { FILTRO_FECHA_INICIAL } from './utils/fechasChile';

const DEMO_POR_USERNAME = Object.values(USUARIOS_DEMO).reduce((acc, item) => {
  acc[item.username.toLowerCase()] = item.demoKey;
  return acc;
}, {});

function enriquecerPerfilConDemoKey(perfil) {
  if (!perfil) return null;
  if (perfil.demoKey) return perfil;
  const demoKey = DEMO_POR_USERNAME[(perfil.username || '').toLowerCase()];
  return demoKey ? { ...perfil, demoKey } : perfil;
}

export default function App() {
  const [currentView, setCurrentView] = useState('consulta-cliente');
  const [usuarioActual, setUsuarioActual] = useState(null);
  const [ordenes, setOrdenes] = useState([]);
  const [mecanicos, setMecanicos] = useState([]);
  const [selectedOrden, setSelectedOrden] = useState(null);
  const [filtroFechaOrdenes, setFiltroFechaOrdenes] = useState(FILTRO_FECHA_INICIAL);
  const [loading, setLoading] = useState(false);
  const [notification, setNotification] = useState(null);

  const showNotification = useCallback((message, type = 'success') => {
    setNotification({ message, type });
    setTimeout(() => setNotification(null), 4500);
  }, []);

  const loadData = useCallback(async () => {
    if (!getAuthToken()) return;
    setLoading(true);
    try {
      const [ordenesData, mecanicosData] = await Promise.all([
        getOrdenes(),
        getMecanicos(),
      ]);
      setOrdenes(ordenesData);
      setMecanicos(mecanicosData);
    } catch (err) {
      console.error('Error cargando datos de TecniMotor:', err);
      if (err.status === 401) return;
      showNotification(
        err.message || 'No se pudo conectar con el servidor Django (¿está corriendo en el puerto 8000?)',
        'error'
      );
    } finally {
      setLoading(false);
    }
  }, [showNotification]);

  useEffect(() => {
    setOnUnauthorized(() => {
      setUsuarioActual(null);
      setOrdenes([]);
      setMecanicos([]);
      setSelectedOrden(null);
      setCurrentView((prev) => (prev === 'consulta-cliente' ? prev : 'login'));
      showNotification('Tu sesión expiró o no está autorizada. Inicia sesión nuevamente.', 'error');
    });
    return () => setOnUnauthorized(null);
  }, [showNotification]);

  useEffect(() => {
    if (!getAuthToken()) return;
    let cancelled = false;
    getSesionActual()
      .then((perfil) => {
        if (!cancelled) {
          setUsuarioActual(enriquecerPerfilConDemoKey(perfil));
        }
      })
      .catch(() => {
        // Token inválido o expirado; apiRequest limpia la sesión
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (usuarioActual) {
      loadData();
    }
  }, [usuarioActual, loadData]);

  const handleLoginSuccess = (perfil) => {
    const perfilNormalizado = enriquecerPerfilConDemoKey(perfil);
    setUsuarioActual(perfilNormalizado);
    setCurrentView(perfilNormalizado.vistaInicial);
    setSelectedOrden(null);
    setFiltroFechaOrdenes(FILTRO_FECHA_INICIAL);
    showNotification(`Sesión iniciada como ${perfilNormalizado.nombre} (${perfilNormalizado.rolLabel})`);
  };

  const handleCambiarRolDemo = async (nuevoPerfil) => {
    try {
      const perfilAutenticado = await loginTaller(nuevoPerfil.username, nuevoPerfil.password);
      const perfilNormalizado = {
        ...perfilAutenticado,
        demoKey: nuevoPerfil.demoKey,
      };
      setUsuarioActual(perfilNormalizado);
      setCurrentView(perfilNormalizado.vistaInicial);
      setSelectedOrden(null);
      setFiltroFechaOrdenes(FILTRO_FECHA_INICIAL);
      showNotification(`Rol cambiado a: ${perfilNormalizado.rolLabel} (${perfilNormalizado.nombre})`);
    } catch (err) {
      showNotification(
        err.message || `No se pudo cambiar de sesión a ${nuevoPerfil.nombre}.`,
        'error'
      );
    }
  };

  const handleLogout = async () => {
    await logoutTaller();
    setUsuarioActual(null);
    setOrdenes([]);
    setMecanicos([]);
    setSelectedOrden(null);
    setFiltroFechaOrdenes(FILTRO_FECHA_INICIAL);
    setCurrentView('login');
  };

  const handleOTCreated = (nuevaOT) => {
    showNotification(`¡OT-${String(nuevaOT.numero).padStart(4, '0')} creada exitosamente para la patente ${nuevaOT.vehiculo_detalle?.patente || ''}!`);
    loadData();
    setCurrentView(usuarioActual?.vistaInicial || 'dashboard');
  };

  const handleStateChanged = (updatedOrden) => {
    showNotification(`OT-${String(updatedOrden.numero).padStart(4, '0')} actualizada.`);
    setSelectedOrden(updatedOrden);
    loadData();
  };

  // 1. Vista Pública para Clientes (Sin Cuenta)
  if (currentView === 'consulta-cliente') {
    return (
      <ConsultaCliente
        onIrATaller={() => setCurrentView(usuarioActual ? usuarioActual.vistaInicial : 'login')}
      />
    );
  }

  // 2. Pantalla de Login del Personal (o si no existe sesión autenticada)
  if (currentView === 'login' || !usuarioActual) {
    return (
      <LoginTaller
        onLoginSuccess={handleLoginSuccess}
        onVolverACliente={() => setCurrentView('consulta-cliente')}
      />
    );
  }

  // 3. Layout Interno del Taller según Rol
  return (
    <div className="app-layout">
      {/* Toast de Notificación Global */}
      {notification && (
        <div style={{
          position: 'fixed',
          top: '20px',
          right: '24px',
          zIndex: 9999,
          padding: '14px 22px',
          borderRadius: '8px',
          background: notification.type === 'error' ? '#991B1B' : '#047857',
          color: '#FFFFFF',
          fontSize: '14px',
          fontWeight: 600,
          boxShadow: '0 8px 24px rgba(0, 0, 0, 0.2)',
          display: 'flex',
          alignItems: 'center',
          gap: '10px'
        }}>
          <span>{notification.type === 'error' ? '⚠️' : '✓'}</span>
          <span>{notification.message}</span>
        </div>
      )}

      {/* Barra Lateral Navegación Dinámica por Rol */}
      <Sidebar
        currentView={currentView}
        onNavigate={(view) => setCurrentView(view)}
        usuarioActual={usuarioActual}
      />

      {/* Área Principal de Contenido */}
      <div className="main-wrapper">
        <Topbar
          subtitle="Gestión de Órdenes de Trabajo y Repuestos"
          usuarioActual={usuarioActual}
          onCambiarRolDemo={handleCambiarRolDemo}
          onLogout={handleLogout}
        />

        <main className="content-container">
          {currentView === 'dashboard' && (
            <Dashboard
              ordenes={ordenes}
              mecanicos={mecanicos}
              filtroFecha={filtroFechaOrdenes}
              onChangeFiltroFecha={setFiltroFechaOrdenes}
              onNuevaOT={() => setCurrentView('nueva-ot')}
              onSelectOrden={(orden) => setSelectedOrden(orden)}
              onReload={loadData}
              loading={loading}
            />
          )}

          {currentView === 'recepcion-inicio' && (
            <VistaRecepcion
              subView={currentView}
              ordenes={ordenes}
              onNuevaOT={() => setCurrentView('nueva-ot')}
              onSelectOrden={(orden) => setSelectedOrden(orden)}
            />
          )}

          {currentView === 'clientes' && (
            <VistaClientes
              ordenes={ordenes}
              usuarioActual={usuarioActual}
              onNuevaOT={() => setCurrentView('nueva-ot')}
              onDataChanged={loadData}
            />
          )}

          {currentView === 'vehiculos' && (
            <VistaVehiculos
              ordenes={ordenes}
              usuarioActual={usuarioActual}
              onNuevaOT={() => setCurrentView('nueva-ot')}
              onDataChanged={loadData}
            />
          )}

          {currentView === 'mecanico-ordenes' && (
            <VistaMecanico
              ordenes={ordenes}
              usuarioActual={usuarioActual}
              onSelectOrden={(orden) => setSelectedOrden(orden)}
            />
          )}

          {currentView === 'cobros' && (
            <VistaCobros
              ordenes={ordenes}
              filtroFecha={filtroFechaOrdenes}
              onChangeFiltroFecha={setFiltroFechaOrdenes}
              onSelectOrden={(orden) => setSelectedOrden(orden)}
            />
          )}

          {currentView === 'usuarios' && (
            <VistaUsuarios
              onUsuariosChanged={loadData}
            />
          )}

          {currentView === 'nueva-ot' && (
            <NuevaOT
              onCancel={() => setCurrentView(usuarioActual.vistaInicial)}
              onSuccess={handleOTCreated}
            />
          )}
        </main>
      </div>

      {/* Modal Detalle de OT */}
      {selectedOrden && (
        <DetalleOTModal
          orden={selectedOrden}
          usuarioActual={usuarioActual}
          mecanicos={mecanicos}
          onClose={() => setSelectedOrden(null)}
          onStateChanged={handleStateChanged}
        />
      )}
    </div>
  );
}
