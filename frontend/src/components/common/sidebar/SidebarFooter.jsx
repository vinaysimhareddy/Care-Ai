import React, { useState } from 'react';
import { LogOut, Sparkles } from 'lucide-react';
import Badge from '../Badge';

export function SidebarFooter({
  user,
  roleLabel,
  badgeVariant = 'teal',
  isCollapsed = false,
  onLogout,
}) {
  const [logoutTooltipPos, setLogoutTooltipPos] = useState(null);

  const showLogoutTooltip = (e) => {
    if (!isCollapsed) return;
    const rect = e.currentTarget.getBoundingClientRect();
    setLogoutTooltipPos({
      top: rect.top + rect.height / 2,
      left: rect.right + 10,
    });
  };

  const hideLogoutTooltip = () => setLogoutTooltipPos(null);

  return (
    <div className={`sidebar-footer ${isCollapsed ? 'is-collapsed' : ''}`}>
      <div
        className="sidebar-engine-status"
        title={isCollapsed ? 'AI Clinical Engine Active' : undefined}
      >
        <Sparkles size={14} color="var(--primary-600)" style={{ flexShrink: 0 }} />
        {!isCollapsed && <span>AI Clinical Engine Active</span>}
      </div>

      {!isCollapsed && user && (
        <div className="sidebar-user-card">
          <div className="sidebar-user-meta">
            <span className="sidebar-user-name">
              {user.full_name || user.email}
            </span>
            <div>
              <Badge variant={badgeVariant}>{roleLabel}</Badge>
            </div>
          </div>
        </div>
      )}

      <button
        type="button"
        onClick={onLogout}
        onMouseEnter={showLogoutTooltip}
        onMouseLeave={hideLogoutTooltip}
        onFocus={showLogoutTooltip}
        onBlur={hideLogoutTooltip}
        aria-label="Sign out"
        title={isCollapsed ? 'Sign out' : undefined}
        className={`sidebar-logout-btn ${isCollapsed ? 'is-collapsed' : ''}`}
      >
        <LogOut size={17} />
        {!isCollapsed && <span>Sign Out</span>}
      </button>

      {isCollapsed && logoutTooltipPos && (
        <div
          role="tooltip"
          className="sidebar-floating-tooltip"
          style={{
            top: `${logoutTooltipPos.top}px`,
            left: `${logoutTooltipPos.left}px`,
          }}
        >
          Sign Out
        </div>
      )}
    </div>
  );
}

export default SidebarFooter;
