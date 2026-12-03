import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { UserPlus, Activity, AlertCircle, Clock, ShieldAlert, CheckCircle2 } from 'lucide-react';
import Card from '../../components/common/Card';
import Button from '../../components/common/Button';
import useAuth from '../../hooks/useAuth';
import { USER_ROLES } from '../../utils/constants';

export function RegisterPage() {
  const [countryCode, setCountryCode] = useState('+91');
  const [formData, setFormData] = useState({
    full_name: '',
    email: '',
    phone_number: '',
    password: '',
    confirm_password: '',
    organization_name: '',
    address: '',
    license_number: '',
    role: USER_ROLES.PATIENT,
  });
  const [submittedPendingRole, setSubmittedPendingRole] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const { register, isAuthenticated, user, loading: authLoading } = useAuth();
  const navigate = useNavigate();

  // If already authenticated and not pending, redirect to appropriate role dashboard
  React.useEffect(() => {
    if (isAuthenticated && !authLoading && user) {
      if (user.role === USER_ROLES.DOCTOR) {
        navigate('/doctor/dashboard', { replace: true });
      } else if (user.role === USER_ROLES.ADMIN) {
        navigate('/admin/dashboard', { replace: true });
      } else if (user.role === USER_ROLES.LAB_TECHNICIAN) {
        navigate('/lab/dashboard', { replace: true });
      } else if (user.role === USER_ROLES.PHARMACY_STAFF) {
        navigate('/pharmacy/dashboard', { replace: true });
      } else {
        navigate('/patient/dashboard', { replace: true });
      }
    }
  }, [isAuthenticated, authLoading, user, navigate]);

  const handleChange = (e) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const getRoleDisplayName = (role) => {
    switch (role) {
      case USER_ROLES.DOCTOR:
        return 'Doctor';
      case USER_ROLES.LAB_TECHNICIAN:
        return 'Laboratory';
      case USER_ROLES.PHARMACY_STAFF:
        return 'Pharmacy';
      case USER_ROLES.PATIENT:
      default:
        return 'Patient';
    }
  };

  const isFacilityRole =
    formData.role === USER_ROLES.LAB_TECHNICIAN ||
    formData.role === USER_ROLES.PHARMACY_STAFF;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);

    if (formData.password.length < 6) {
      setError('Password must be at least 6 characters long.');
      return;
    }

    if (isFacilityRole) {
      const facilityLabel =
        formData.role === USER_ROLES.LAB_TECHNICIAN ? 'Laboratory' : 'Pharmacy';
      if (!formData.organization_name.trim()) {
        setError(`${facilityLabel} name is required.`);
        return;
      }
      if (!formData.address.trim()) {
        setError(`${facilityLabel} address is required.`);
        return;
      }
      if (!formData.license_number.trim()) {
        setError(`${facilityLabel} license or registration number is required.`);
        return;
      }
      if (formData.password !== formData.confirm_password) {
        setError('Passwords do not match.');
        return;
      }
    }

    setLoading(true);

    try {
      const formattedPhone = formData.phone_number?.trim()
        ? (formData.phone_number.trim().startsWith('+')
            ? formData.phone_number.trim()
            : `${countryCode} ${formData.phone_number.trim()}`)
        : null;

      const payload = {
        full_name: formData.full_name.trim(),
        email: formData.email.trim(),
        phone_number: formattedPhone,
        password: formData.password,
        role: formData.role,
      };

      if (isFacilityRole) {
        payload.organization_name = formData.organization_name.trim();
        payload.address = formData.address.trim();
        payload.license_number = formData.license_number.trim();
      }

      await register(payload);

      // Doctors, Lab Technicians, and Pharmacy Staff must wait for Admin review
      if (formData.role !== USER_ROLES.PATIENT) {
        setSubmittedPendingRole(formData.role);
        return;
      }

      // Patients get direct access to their portal
      navigate('/patient/dashboard', { replace: true });
    } catch (err) {
      setError(err.message || 'Registration failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  // Confirmation view when a Doctor, Lab Technician, or Pharmacy Staff account is created
  if (submittedPendingRole) {
    const roleTitle = getRoleDisplayName(submittedPendingRole);
    return (
      <Card className="glass-panel" style={{ padding: '2.5rem 2rem', textAlign: 'center' }}>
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
            boxShadow: 'var(--shadow-sm)',
          }}
        >
          <Clock size={32} />
        </div>

        <h2 style={{ fontSize: '1.5rem', marginBottom: '0.5rem', color: 'var(--secondary-900)' }}>
          Registration Submitted!
        </h2>
        <div style={{ display: 'inline-block', padding: '0.25rem 0.75rem', borderRadius: '12px', background: 'var(--primary-50)', color: 'var(--primary-700)', fontWeight: 700, fontSize: '0.8125rem', marginBottom: '1rem' }}>
          Role: {roleTitle}
        </div>

        <p style={{ fontSize: '0.9375rem', color: 'var(--secondary-600)', lineHeight: 1.6, marginBottom: '1.5rem' }}>
          Your <strong>{roleTitle}</strong> account has been registered successfully.
        </p>

        <div
          style={{
            background: '#fffbeb',
            border: '1px solid #fde68a',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            textAlign: 'left',
            marginBottom: '1.75rem',
            fontSize: '0.875rem',
            color: '#92400e',
            lineHeight: 1.5,
          }}
        >
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
            <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <div>
              <strong>Administrative Approval Required</strong>
              <p style={{ marginTop: '0.25rem', marginBottom: 0 }}>
                To maintain clinical safety and regulatory standards, <strong>Doctor</strong>, <strong>Lab Technician</strong>, and <strong>Pharmacy</strong> accounts do not have direct access. An administrator must approve your application before you can access the platform.
              </p>
            </div>
          </div>
        </div>

        <Button
          variant="primary"
          style={{ width: '100%' }}
          onClick={() => navigate('/login')}
        >
          Return to Sign In
        </Button>
      </Card>
    );
  }

  return (
    <Card className="glass-panel" style={{ padding: '2rem' }}>
      <div style={{ textAlign: 'center', marginBottom: '1.5rem' }}>
        <div
          style={{
            background: 'linear-gradient(135deg, var(--primary-600) 0%, var(--accent-blue) 100%)',
            color: '#ffffff',
            width: '48px',
            height: '48px',
            borderRadius: '12px',
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            marginBottom: '0.75rem',
            boxShadow: 'var(--shadow-sm)',
          }}
        >
          <Activity size={24} />
        </div>
        <h2 style={{ fontSize: '1.5rem', marginBottom: '0.25rem' }}>Create an Account</h2>
        <p style={{ fontSize: '0.875rem', color: 'var(--secondary-500)' }}>
          Join the AI Healthcare SaaS ecosystem
        </p>
      </div>

      {error && (
        <div
          style={{
            background: '#fff1f2',
            border: '1px solid #fecdd3',
            color: '#be123c',
            padding: '0.75rem 1rem',
            borderRadius: 'var(--radius-md)',
            fontSize: '0.875rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            marginBottom: '1.25rem',
          }}
        >
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label className="form-label" htmlFor="role-select">
            I am registering as:
          </label>
          <select
            id="role-select"
            name="role"
            className="form-input"
            value={formData.role}
            onChange={handleChange}
            style={{ fontWeight: 600, fontSize: '0.9375rem', cursor: 'pointer' }}
          >
            <option value={USER_ROLES.PATIENT}>Patient</option>
            <option value={USER_ROLES.DOCTOR}>Doctor</option>
            <option value={USER_ROLES.LAB_TECHNICIAN}>Laboratory</option>
            <option value={USER_ROLES.PHARMACY_STAFF}>Pharmacy</option>
          </select>
        </div>

        {formData.role !== USER_ROLES.PATIENT && (
          <div
            style={{
              background: '#fffbeb',
              border: '1px solid #fef3c7',
              color: '#92400e',
              padding: '0.625rem 0.875rem',
              borderRadius: 'var(--radius-md)',
              fontSize: '0.8125rem',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              marginBottom: '1rem',
            }}
          >
            <ShieldAlert size={16} style={{ flexShrink: 0 }} />
            <span>
              <strong>Admin Verification:</strong> {getRoleDisplayName(formData.role)} accounts require administrator approval before direct access is granted.
            </span>
          </div>
        )}

        {isFacilityRole && (
          <div className="form-group">
            <label className="form-label">
              {formData.role === USER_ROLES.LAB_TECHNICIAN ? 'Laboratory Name' : 'Pharmacy Name'}
            </label>
            <input
              type="text"
              name="organization_name"
              required
              className="form-input"
              placeholder={
                formData.role === USER_ROLES.LAB_TECHNICIAN
                  ? 'Apex Clinical Diagnostics'
                  : 'CarePlus Pharmacy & Dispensary'
              }
              value={formData.organization_name}
              onChange={handleChange}
            />
          </div>
        )}

        <div className="form-group">
          <label className="form-label">
            {isFacilityRole ? 'Contact Person Name' : 'Full Name'}
          </label>
          <input
            type="text"
            name="full_name"
            required
            className="form-input"
            placeholder={
              formData.role === USER_ROLES.DOCTOR
                ? 'Dr. Jane Smith'
                : formData.role === USER_ROLES.LAB_TECHNICIAN
                ? 'Alex Rivera'
                : formData.role === USER_ROLES.PHARMACY_STAFF
                ? 'Elena Rostova'
                : 'Jane Smith'
            }
            value={formData.full_name}
            onChange={handleChange}
          />
        </div>

        <div className="form-group">
          <label className="form-label">Email Address</label>
          <input
            type="email"
            name="email"
            required
            className="form-input"
            placeholder="name@example.com"
            value={formData.email}
            onChange={handleChange}
          />
        </div>

        <div className="form-group">
          <label className="form-label">Phone Number (Optional)</label>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <select
              value={countryCode}
              onChange={(e) => setCountryCode(e.target.value)}
              className="form-input"
              style={{ width: '100px', fontWeight: 600, paddingLeft: '0.5rem', paddingRight: '0.5rem' }}
            >
              <option value="+91">+91 (IN)</option>
              <option value="+1">+1 (US)</option>
              <option value="+44">+44 (UK)</option>
              <option value="+61">+61 (AU)</option>
              <option value="+971">+971 (AE)</option>
            </select>
            <input
              type="tel"
              name="phone_number"
              className="form-input"
              style={{ flex: 1 }}
              placeholder="98765 43210"
              value={formData.phone_number}
              onChange={handleChange}
            />
          </div>
        </div>

        {isFacilityRole && (
          <>
            <div className="form-group">
              <label className="form-label">
                {formData.role === USER_ROLES.LAB_TECHNICIAN
                  ? 'Laboratory Address'
                  : 'Pharmacy Address'}
              </label>
              <input
                type="text"
                name="address"
                required
                className="form-input"
                placeholder="120 Medical Center Blvd, Suite 200"
                value={formData.address}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label">
                {formData.role === USER_ROLES.LAB_TECHNICIAN
                  ? 'Laboratory Registration / License Number'
                  : 'Pharmacy License / Registration Number'}
              </label>
              <input
                type="text"
                name="license_number"
                required
                className="form-input"
                placeholder={
                  formData.role === USER_ROLES.LAB_TECHNICIAN
                    ? 'LAB-REG-2026-001'
                    : 'PHARM-LIC-2026-001'
                }
                value={formData.license_number}
                onChange={handleChange}
              />
            </div>
          </>
        )}

        <div className="form-group">
          <label className="form-label">Password</label>
          <input
            type="password"
            name="password"
            required
            className="form-input"
            placeholder="••••••••"
            value={formData.password}
            onChange={handleChange}
          />
        </div>

        {isFacilityRole && (
          <div className="form-group">
            <label className="form-label">Confirm Password</label>
            <input
              type="password"
              name="confirm_password"
              required
              className="form-input"
              placeholder="••••••••"
              value={formData.confirm_password}
              onChange={handleChange}
            />
          </div>
        )}

        <Button
          type="submit"
          disabled={loading}
          variant="primary"
          style={{ width: '100%', marginTop: '0.5rem' }}
          icon={UserPlus}
        >
          {loading ? 'Creating Account...' : 'Complete Registration'}
        </Button>
      </form>

      <div style={{ marginTop: '1.5rem', textAlign: 'center', fontSize: '0.875rem', color: 'var(--secondary-500)' }}>
        Already have an account?{' '}
        <Link to="/login" style={{ color: 'var(--primary-600)', fontWeight: 600, textDecoration: 'none' }}>
          Sign In
        </Link>
      </div>
    </Card>
  );
}

export default RegisterPage;
