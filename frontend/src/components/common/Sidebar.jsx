import React from 'react';
import { useNavigate } from 'react-router-dom';
import useAuth from '../../hooks/useAuth';
import { getRoleSidebarConfig } from './sidebar/navigationConfig';
import SidebarHeader from './sidebar/SidebarHeader';
import SidebarNavigation from './sidebar/SidebarNavigation';
import SidebarFooter from './sidebar/SidebarFooter';
import MobileSidebarDrawer from './sidebar/MobileSidebarDrawer';

export function Sidebar({
  isCollapsed = false,
  onToggleCollapse,
  isMobileOpen = false,
  onCloseMobile,
}) {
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
    <>
      <aside
        aria-label="Primary Sidebar"
        className={`dashboard-sidebar ${isCollapsed ? 'is-collapsed' : ''}`.trim()}
      >
        <SidebarHeader
          dashboardPath={roleConfig.dashboardPath}
          isCollapsed={isCollapsed}
          onToggleCollapse={onToggleCollapse}
        />

        <SidebarNavigation
          links={roleConfig.links}
          isCollapsed={isCollapsed}
        />

        <SidebarFooter
          user={user}
          roleLabel={roleConfig.roleLabel}
          badgeVariant={roleConfig.badgeVariant}
          isCollapsed={isCollapsed}
          onLogout={handleLogout}
        />
      </aside>

      <MobileSidebarDrawer
        isOpen={isMobileOpen}
        onClose={onCloseMobile}
        roleConfig={roleConfig}
        user={user}
        onLogout={handleLogout}
      />
    </>
  );
}

export default Sidebar;
