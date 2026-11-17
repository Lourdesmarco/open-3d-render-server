import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Layers3,
  // FolderKanban,
  // UserRound,
  // Settings,
  LogOut,
  PanelLeftClose,
  Users,
  Box,
} from 'lucide-react';

type SidebarProps = {
  collapsed: boolean;
  onToggleCollapsed: () => void;
  onLogout: () => void;
  isAdmin: boolean;
};

export default function Sidebar({
  collapsed,
  onToggleCollapsed,
  onLogout,
  isAdmin,
}: SidebarProps) {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="sidebar-logo">
          <Box size={22} />
        </div>

        {!collapsed && (
          <span>OPEN 3D RENDER<span>.</span></span>
        )}
      </div>

      <button
        className="collapse-button"
        onClick={onToggleCollapsed}
        aria-label="Contraer menú"
      >
        <PanelLeftClose size={18} />
      </button>

      <div className="sidebar-section">
        {!collapsed && <p>ESPACIO DE TRABAJO</p>}

        <nav>
          <NavLink to="/app" end title="Dashboard">
            <LayoutDashboard size={19} />
            {!collapsed && <span>Dashboard</span>}
          </NavLink>

          {/* <NavLink to="/app/projects" title="Proyectos">
            <FolderKanban size={19} />
            {!collapsed && <span>Proyectos</span>}
          </NavLink> */}

          <NavLink to="/app/jobs" title="Tus renders">
            <Layers3 size={19} />
            {!collapsed && <span>Tus renders</span>}
          </NavLink>

          {isAdmin && (
            <NavLink to="/app/users" title="Usuarios">
              <Users size={18} />
              {!collapsed && <span>Gestión Usuarios</span>}
              
            </NavLink>
          )}

          <button
            onClick={onLogout}
            className="logout-button"
            aria-label="Cerrar sesión"
          >
            <LogOut size={18} />
            {!collapsed &&<span>Cerrar sesión</span>}
            
          </button>
        </nav>
      </div>

      {/* <div className="sidebar-bottom">
        <div className="sidebar-section">
          {!collapsed && <p>CUENTA</p>}

          <nav>
            <NavLink to="/app/profile" title="Mi perfil">
              <UserRound size={19} />
              {!collapsed && <span>Mi perfil</span>}
            </NavLink>

            <NavLink to="/app/settings" title="Configuración">
              <Settings size={19} />
              {!collapsed && <span>Configuración</span>}
            </NavLink>
          </nav>
        </div>
      </div> */}
    </aside>
  );
}
