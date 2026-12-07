
import { useAuth } from '../auth/auth-context';
import { Outlet, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import Sidebar from '../components/Sidebar';
import './UserLayout.css';

export default function UserLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate('/', { replace: true });
  }

  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className={`user-layout ${collapsed ? 'collapsed' : ''}`}>

      <Sidebar
        collapsed={collapsed}
        onToggleCollapsed={() => setCollapsed(!collapsed)}
        onLogout={handleLogout}
        isAdmin={user?.role === 'admin'}
      />

      <div className="main-area">

        <header className="dashboard-header">
          <div>
            <span className="header-label">ESCUELA SUPERIOR DE DISEÑO</span>
          </div>

          <div className="header-user">
            <div className="user-avatar">U</div>
            {!collapsed && (
              <div className="user-details">
                <strong>{user?.username ?? 'Usuario demo'}</strong>
                <span>{user?.role ?? 'admin'}</span>
              </div>
            )}
          </div>
        </header>

        <main className="dashboard-content">
          <Outlet />
        </main>

      </div>
    </div>
  );
}
