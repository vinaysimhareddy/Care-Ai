import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';

export function SidebarNavigationItem({
  to,
  label,
  icon: Icon,
  isCollapsed = false,
  onSelect,
}) {
  const [tooltipPos, setTooltipPos] = useState(null);

  const showTooltip = (e) => {
    if (!isCollapsed) return;
    const rect = e.currentTarget.getBoundingClientRect();
    setTooltipPos({
      top: rect.top + rect.height / 2,
      left: rect.right + 10,
    });
  };

  const hideTooltip = () => {
    setTooltipPos(null);
  };

  const handleClick = () => {
    hideTooltip();
    if (onSelect) onSelect();
  };

  return (
    <div className="sidebar-nav-item-wrapper">
      <NavLink
        to={to}
        onClick={handleClick}
        onMouseEnter={showTooltip}
        onMouseLeave={hideTooltip}
        onFocus={showTooltip}
        onBlur={hideTooltip}
        title={isCollapsed ? label : undefined}
        aria-label={label}
        className={({ isActive }) =>
          `sidebar-nav-link ${isActive ? 'is-active' : ''} ${
            isCollapsed ? 'is-collapsed' : ''
          }`.trim()
        }
      >
        <span className="sidebar-nav-icon" aria-hidden="true">
          <Icon size={18} />
        </span>
        {!isCollapsed && <span className="sidebar-nav-label">{label}</span>}
      </NavLink>

      {isCollapsed && tooltipPos && (
        <div
          role="tooltip"
          className="sidebar-floating-tooltip"
          style={{
            top: `${tooltipPos.top}px`,
            left: `${tooltipPos.left}px`,
          }}
        >
          {label}
        </div>
      )}
    </div>
  );
}

export default SidebarNavigationItem;
