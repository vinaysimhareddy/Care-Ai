import {
  LayoutDashboard,
  Calendar,
  FileText,
  UserCheck,
  Users,
  Search,
  Sparkles,
  ShieldAlert,
  Clock,
  Bell,
  FolderOpen,
  FlaskConical,
  Pill,
} from 'lucide-react';

export const ROLE_SIDEBAR_CONFIG = {
  PATIENT: {
    roleKey: 'PATIENT',
    roleLabel: 'Patient',
    badgeVariant: 'teal',
    workspaceTitle: 'Patient Health Portal',
    dashboardPath: '/patient/dashboard',
    links: [
      { to: '/patient/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/patient/profile', label: 'Health Profile', icon: UserCheck },
      { to: '/patient/documents', label: 'Medical Records', icon: FolderOpen },
      { to: '/patient/prescriptions', label: 'My Prescriptions', icon: FileText },
      { to: '/patient/lab-reports', label: 'Diagnostic Reports', icon: FlaskConical },
      { to: '/patient/appointments', label: 'Appointments', icon: Calendar },
      { to: '/doctors', label: 'Find Doctors', icon: Search },
      { to: '/notifications', label: 'Notifications', icon: Bell },
    ],
  },
  DOCTOR: {
    roleKey: 'DOCTOR',
    roleLabel: 'Doctor',
    badgeVariant: 'blue',
    workspaceTitle: 'Doctor Clinical Workspace',
    dashboardPath: '/doctor/dashboard',
    links: [
      { to: '/doctor/dashboard', label: 'Doctor Dashboard', icon: LayoutDashboard },
      { to: '/doctor/profile', label: 'Clinical Profile', icon: UserCheck },
      { to: '/doctor/appointments', label: 'Patient Consultations', icon: Calendar },
      { to: '/doctor/availability', label: 'Working Schedule', icon: Clock },
      { to: '/doctor/prescriptions', label: 'Prescription Writer', icon: FileText },
      { to: '/doctor/lab-orders', label: 'Diagnostic Lab Orders', icon: FlaskConical },
      { to: '/doctor/ai-analyzer', label: 'AI Drug Safety', icon: Sparkles },
      { to: '/notifications', label: 'Notifications', icon: Bell },
    ],
  },
  ADMIN: {
    roleKey: 'ADMIN',
    roleLabel: 'Admin',
    badgeVariant: 'rose',
    workspaceTitle: 'Admin Operations Console',
    dashboardPath: '/admin/dashboard',
    links: [
      { to: '/admin/dashboard', label: 'Admin Overview', icon: LayoutDashboard },
      { to: '/admin/doctors', label: 'Doctor Verifications', icon: ShieldAlert },
      { to: '/admin/users', label: 'User Directory', icon: Users },
      { to: '/admin/lab-catalog', label: 'Lab Test Catalog', icon: FlaskConical },
      { to: '/notifications', label: 'Notifications', icon: Bell },
    ],
  },
  LAB_TECHNICIAN: {
    roleKey: 'LAB_TECHNICIAN',
    roleLabel: 'Lab Tech',
    badgeVariant: 'purple',
    workspaceTitle: 'Laboratory Workspace',
    dashboardPath: '/lab/dashboard',
    links: [
      { to: '/lab/dashboard', label: 'Lab Workspace', icon: LayoutDashboard },
      { to: '/lab/tests', label: 'Diagnostic Requisitions', icon: FlaskConical },
      { to: '/lab/notifications', label: 'Notifications', icon: Bell },
    ],
  },
  PHARMACY_STAFF: {
    roleKey: 'PHARMACY_STAFF',
    roleLabel: 'Pharmacy',
    badgeVariant: 'amber',
    workspaceTitle: 'Pharmacy Dispensary',
    dashboardPath: '/pharmacy/dashboard',
    links: [
      { to: '/pharmacy/dashboard', label: 'Dispensary Overview', icon: LayoutDashboard },
      { to: '/pharmacy/prescriptions', label: 'Prescription Queue', icon: Pill },
      { to: '/pharmacy/notifications', label: 'Notifications', icon: Bell },
    ],
  },
};

export function getRoleSidebarConfig({
  isPatient,
  isDoctor,
  isAdmin,
  isLabTechnician,
  isPharmacyStaff,
}) {
  if (isAdmin) return ROLE_SIDEBAR_CONFIG.ADMIN;
  if (isDoctor) return ROLE_SIDEBAR_CONFIG.DOCTOR;
  if (isLabTechnician) return ROLE_SIDEBAR_CONFIG.LAB_TECHNICIAN;
  if (isPharmacyStaff) return ROLE_SIDEBAR_CONFIG.PHARMACY_STAFF;
  if (isPatient) return ROLE_SIDEBAR_CONFIG.PATIENT;
  return ROLE_SIDEBAR_CONFIG.PATIENT;
}
