import React from 'react';
import SidebarNavigationItem from './SidebarNavigationItem';

export function SidebarNavigation({
  links = [],
  isCollapsed = false,
  onSelectItem,
}) {
  return (
    <div className="sidebar-nav-section">
      {!isCollapsed && (
        <div className="sidebar-section-heading">Navigation</div>
      )}
      <nav aria-label="Dashboard Navigation" className="sidebar-nav-list">
        {links.map((link) => (
          <SidebarNavigationItem
            key={link.to}
            to={link.to}
            label={link.label}
            icon={link.icon}
            isCollapsed={isCollapsed}
            onSelect={onSelectItem}
          />
        ))}
      </nav>
    </div>
  );
}

export default SidebarNavigation;
