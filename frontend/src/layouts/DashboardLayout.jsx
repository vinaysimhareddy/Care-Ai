import React, { useState, useEffect, useCallback } from 'react';
import { Link, Outlet, useNavigate } from 'react-router-dom';
import { Activity, LogOut, Menu } from 'lucide-react';
import Sidebar from '../components/common/Sidebar';
import Footer from '../components/common/Footer';
import NotificationBell from '../components/common/NotificationBell';
import Badge from '../components/common/Badge';
import AIAssistantLauncher from '../components/ai-assistant/AIAssistantLauncher';
import useAuth from '../hooks/useAuth';
import { getRoleSidebarConfig } from '../components/common/sidebar/navigationConfig';

function getViewportMode() {
  if (typeof window === 'undefined') return 'desktop';
  if (window.innerWidth < 768) return 'mobile';
  if (window.innerWidth < 1024) return 'tablet';
  return 'desktop';
}

export function DashboardLayout() {
  const {
    user,
    logout,
    isPatient,
    isDoctor,
    isAdmin,
    isLabTechnician,
    isPharmacyStaff,
  } = useAuth();
  const navigate = useNavigate();

  const [viewportMode, setViewportMode] = useState(getViewportMode);
  const [isDesktopCollapsed, setIsDesktopCollapsed] = useState(false);
  const [isTabletCollapsed, setIsTabletCollapsed] = useState(true);
  const [isMobileOpen, setIsMobileOpen] = useState(false);

  useEffect(() => {
    const handleResize = () => {
      const nextMode = getViewportMode();
      setViewportMode((prev) => {
        if (prev !== nextMode && nextMode !== 'mobile') {
          setIsMobileOpen(false);
        }
        return nextMode;
      });
    };

    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const isCollapsed =
    viewportMode === 'tablet' ? isTabletCollapsed : isDesktopCollapsed;

  const handleToggleCollapse = useCallback(() => {
    if (viewportMode === 'tablet') {
      setIsTabletCollapsed((prev) => !prev);
    } else {
      setIsDesktopCollapsed((prev) => !prev);
    }
  }, [viewportMode]);

  const roleConfig = getRoleSidebarConfig({
    isPatient,
    isDoctor,
    isAdmin,
    isLabTechnician,
    isPharmacyStaff,
  });

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="dashboard-shell">
      <Sidebar
        isCollapsed={isCollapsed}
        onToggleCollapse={handleToggleCollapse}
        isMobileOpen={isMobileOpen}
        onCloseMobile={() => setIsMobileOpen(false)}
      />

      <div className="dashboard-content-wrapper">
        <header className="dashboard-topbar">
          <div className="dashboard-topbar-left">
            <button
              type="button"
              onClick={() => setIsMobileOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={isMobileOpen}
              className="mobile-menu-trigger"
            >
              <Menu size={20} />
            </button>

            <Link to={roleConfig.dashboardPath} className="mobile-brand-link">
              <span className="sidebar-brand-icon">
                <Activity size={18} />
              </span>
              <span className="sidebar-brand-text" style={{ fontSize: '1.05rem' }}>
                CareAI <span style={{ color: 'var(--primary-600)' }}>SaaS</span>
              </span>
            </Link>

            <div className="dashboard-workspace-pill hide-mobile">
              <span>{roleConfig.workspaceTitle}</span>
            </div>
          </div>

          <div className="dashboard-topbar-right">
            <NotificationBell />

            <div className="dashboard-user-chip hide-mobile">
              <span className="dashboard-user-name">
                {user?.full_name || user?.email}
              </span>
              <Badge variant={roleConfig.badgeVariant}>{roleConfig.roleLabel}</Badge>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="btn btn-secondary dashboard-topbar-logout"
            >
              <LogOut size={16} />
            </button>
          </div>
        </header>

        <main className="main-content">
          <div className="page-container">
            <Outlet />
          </div>
          <Footer />
        </main>
      </div>

      {/* Centralized Role-Aware CareAI Assistant Floating Launcher */}
      <AIAssistantLauncher />
    </div>
  );
}

export default DashboardLayout;
