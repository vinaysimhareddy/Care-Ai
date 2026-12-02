import React from 'react';
import { Link } from 'react-router-dom';
import { Activity, X } from 'lucide-react';
import SidebarToggle from './SidebarToggle';

export function SidebarHeader({
  dashboardPath = '/',
  isCollapsed = false,
  isMobile = false,
  onToggleCollapse,
  onCloseMobile,
}) {
  return (
    <div
      className={`sidebar-header ${isCollapsed && !isMobile ? 'is-collapsed' : ''}`}
    >
      <Link
        to={dashboardPath}
        onClick={isMobile ? onCloseMobile : undefined}
        title="CareAI SaaS"
        className="sidebar-brand-link"
      >
        <div className="sidebar-brand-icon">
          <Activity size={20} />
        </div>
        {(!isCollapsed || isMobile) && (
          <span className="sidebar-brand-text">
            CareAI <span style={{ color: 'var(--primary-600)' }}>SaaS</span>
          </span>
        )}
      </Link>

      {isMobile ? (
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          title="Close navigation menu"
          className="sidebar-toggle-btn"
        >
          <X size={18} />
        </button>
      ) : (
        <SidebarToggle isCollapsed={isCollapsed} onToggle={onToggleCollapse} />
      )}
    </div>
  );
}

export default SidebarHeader;
