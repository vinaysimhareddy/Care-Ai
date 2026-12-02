import React from 'react';
import { PanelLeftClose, PanelLeftOpen } from 'lucide-react';

export function SidebarToggle({ isCollapsed, onToggle, className = '' }) {
  const label = isCollapsed ? 'Expand sidebar' : 'Collapse sidebar';
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={label}
      aria-expanded={!isCollapsed}
      title={label}
      className={`sidebar-toggle-btn ${className}`.trim()}
    >
      {isCollapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
    </button>
  );
}

export default SidebarToggle;
