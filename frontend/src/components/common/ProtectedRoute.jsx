import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { Activity, Clock } from 'lucide-react';
import useAuth from '../../hooks/useAuth';
import { USER_ROLES } from '../../utils/constants';

export function ProtectedRoute({ children, allowedRoles = [] }) {
  const { user, isAuthenticated, loading, logout } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          alignItems: 'center',
          minHeight: '100vh',
          background: 'var(--bg-main)',
          gap: '1rem',
        }}
      >
        <div
          style={{
            background: 'linear-gradient(135deg, var(--primary-600) 0%, var(--accent-blue) 100%)',
            color: '#ffffff',
            padding: '0.875rem',
            borderRadius: '16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: 'var(--shadow-md)',
            animation: 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
          }}
        >
          <Activity size={32} />
        </div>
        <div style={{ color: 'var(--secondary-700)', fontWeight: 600, fontSize: '0.9375rem' }}>
          Verifying secure healthcare session...
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles.length > 0 && !allowedRoles.includes(user?.role)) {
    // Safely redirect to user's assigned role dashboard
    if (user?.role === USER_ROLES.DOCTOR) {
      return <Navigate to="/doctor/dashboard" replace />;
    }
    if (user?.role === USER_ROLES.ADMIN) {
      return <Navigate to="/admin/dashboard" replace />;
    }
    if (user?.role === USER_ROLES.LAB_TECHNICIAN) {
      return <Navigate to="/lab/dashboard" replace />;
    }
    if (user?.role === USER_ROLES.PHARMACY_STAFF) {
      return <Navigate to="/pharmacy/dashboard" replace />;
    }
    if (user?.role === USER_ROLES.PATIENT) {
      return <Navigate to="/patient/dashboard" replace />;
    }
    return <Navigate to="/login" replace />;
  }

  if (
    user &&
    user.role !== USER_ROLES.PATIENT &&
    user.role !== USER_ROLES.ADMIN &&
    (user.requires_approval || user.is_verified === false)
  ) {
    const roleName =
      user.role === USER_ROLES.DOCTOR
        ? 'Doctor'
        : user.role === USER_ROLES.LAB_TECHNICIAN
        ? 'Lab Technician'
        : 'Pharmacy Staff';

    return (
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          alignItems: 'center',
          minHeight: '100vh',
          background: 'var(--bg-main)',
          padding: '1.5rem',
        }}
      >
        <div
          className="card glass-panel"
          style={{ maxWidth: '480px', width: '100%', padding: '2.5rem 2rem', textAlign: 'center' }}
        >
          <div
            style={{
              background: '#fef3c7',
              color: '#d97706',
              width: '64px',
              height: '64px',
              borderRadius: '16px',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '1rem',
            }}
          >
            <Clock size={32} />
          </div>
          <h2 style={{ fontSize: '1.375rem', fontWeight: 800, marginBottom: '0.5rem', color: 'var(--secondary-900)' }}>
            Account Pending Approval
          </h2>
          <p style={{ fontSize: '0.875rem', color: 'var(--secondary-600)', lineHeight: 1.6, marginBottom: '1.5rem' }}>
            Your <strong>{roleName}</strong> account has been created and is currently awaiting administrator verification. For healthcare safety and regulatory compliance, clinical and operational access is restricted until an administrator approves your account request.
          </p>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ width: '100%' }}
            onClick={logout}
          >
            Sign Out
          </button>
        </div>
      </div>
    );
  }

  return children;
}

export default ProtectedRoute;
