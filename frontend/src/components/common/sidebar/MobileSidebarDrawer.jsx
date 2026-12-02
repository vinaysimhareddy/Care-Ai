import React, { useEffect } from 'react';
import SidebarHeader from './SidebarHeader';
import SidebarNavigation from './SidebarNavigation';
import SidebarFooter from './SidebarFooter';

export function MobileSidebarDrawer({
  isOpen,
  onClose,
  roleConfig,
  user,
  onLogout,
}) {
  useEffect(() => {
    if (!isOpen) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    document.addEventListener('keydown', handleKeyDown);

    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="sidebar-drawer-root">
      <div
        className="sidebar-drawer-backdrop"
        onClick={onClose}
        aria-hidden="true"
      />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label="Mobile Navigation Drawer"
        className="sidebar-mobile-drawer"
      >
        <SidebarHeader
          dashboardPath={roleConfig.dashboardPath}
          isMobile
          onCloseMobile={onClose}
        />
        <SidebarNavigation
          links={roleConfig.links}
          isCollapsed={false}
          onSelectItem={onClose}
        />
        <SidebarFooter
          user={user}
          roleLabel={roleConfig.roleLabel}
          badgeVariant={roleConfig.badgeVariant}
          isCollapsed={false}
          onLogout={() => {
            onClose();
            onLogout();
          }}
        />
      </aside>
    </div>
  );
}

export default MobileSidebarDrawer;
