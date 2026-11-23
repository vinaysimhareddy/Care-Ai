import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  Calendar,
  Clock,
  User,
  CheckCircle,
  XCircle,
  AlertTriangle,
  FileText,
  Activity,
  HeartPulse,
  Send,
  MessageSquare,
  ShieldCheck,
  Pill,
  FlaskConical,
  Plus,
  Trash2,
  AlertCircle,
  X,
  Search,
  Check,
  Camera,
  Video,
} from 'lucide-react';
import Card from '../../components/common/Card';
import Button from '../../components/common/Button';
import Badge from '../../components/common/Badge';
import CameraModal from '../../components/common/CameraModal';
import VideoConsultationModal from '../../components/common/VideoConsultationModal';
import appointmentService from '../../services/appointmentService';
import prescriptionService from '../../services/prescriptionService';
import labService from '../../services/labService';
import DoctorPatientSummaryModal from '../../components/doctor/DoctorPatientSummaryModal';
import { formatDateTime, formatAllergiesDisplay } from '../../utils/formatters';

export function DoctorAppointmentsPage() {
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('ALL');
  const [actionMessage, setActionMessage] = useState(null);

  // Telehealth Video & Camera State
  const [telehealthAppt, setTelehealthAppt] = useState(null);
  const [isTelehealthOpen, setIsTelehealthOpen] = useState(false);
  const [cameraAppt, setCameraAppt] = useState(null);
  const [isCameraOpen, setIsCameraOpen] = useState(false);

  // Reject Modal State
  const [rejectingAppointment, setRejectingAppointment] = useState(null);
  const [rejectionReason, setRejectionReason] = useState('');
  const [submittingReject, setSubmittingReject] = useState(false);

  // Complete Consultation Modal State
  const [completingAppointment, setCompletingAppointment] = useState(null);
  const [doctorNotes, setDoctorNotes] = useState('');
  const [submittingComplete, setSubmittingComplete] = useState(false);
  const [completeError, setCompleteError] = useState(null);

  // Digital Prescription within Complete Modal
  const [includePrescription, setIncludePrescription] = useState(true);
  const [prescriptionDiagnosis, setPrescriptionDiagnosis] = useState('');
  const [prescriptionNotes, setPrescriptionNotes] = useState('');
  const [prescriptionValidUntil, setPrescriptionValidUntil] = useState('');
  const [medications, setMedications] = useState([
    {
      medication_name: '',
      dosage: '1 tablet',
      frequency: 'Twice daily',
      duration: '5 days',
      route_of_administration: 'Oral',
      instructions: 'Take after meals',
    },
  ]);

  // Diagnostic Lab Orders within Complete Modal
  const [requireLabTests, setRequireLabTests] = useState(false);
  const [labPriority, setLabPriority] = useState('ROUTINE');
  const [labClinicalNotes, setLabClinicalNotes] = useState('');
  const [selectedLabTestIds, setSelectedLabTestIds] = useState([]);
  const [labSearchQuery, setLabSearchQuery] = useState('');
  const [labCategoryFilter, setLabCategoryFilter] = useState('ALL');
  const [labCatalog, setLabCatalog] = useState([]);
  const [loadingCatalog, setLoadingCatalog] = useState(false);

  // Patient Medical Summary Modal State
  const [viewingPatientSummaryId, setViewingPatientSummaryId] = useState(null);

  useEffect(() => {
    loadAppointments();
    loadLabCatalog();
  }, []);

  const loadAppointments = async () => {
    try {
      setLoading(true);
      const data = await appointmentService.getMyDoctorAppointments();
      setAppointments(data || []);
    } catch (err) {
      console.error('Failed to load doctor appointments:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadLabCatalog = async () => {
    try {
      setLoadingCatalog(true);
      const tests = await labService.getTests({ active_only: true });
      setLabCatalog(tests || []);
    } catch (err) {
      console.warn('Could not fetch lab test catalog:', err);
    } finally {
      setLoadingCatalog(false);
    }
  };

  const handleConfirm = async (appointmentId) => {
    try {
      await appointmentService.confirmAppointment(appointmentId);
      setActionMessage('Appointment successfully confirmed.');
      loadAppointments();
    } catch (err) {
      console.error('Failed to confirm appointment:', err);
      alert(err.message || 'Error confirming appointment');
    }
  };

  const handleDoctorCameraSnapshot = async (file) => {
    setActionMessage('Clinical snapshot captured successfully from camera.');
    setTimeout(() => setActionMessage(null), 4000);
  };

  const handleRejectSubmit = async (e) => {
    e.preventDefault();
    if (!rejectingAppointment) return;

    try {
      setSubmittingReject(true);
      await appointmentService.rejectAppointment(
        rejectingAppointment.id,
        rejectionReason.trim() || 'Schedule unavailable.'
      );
      setActionMessage('Consultation request declined.');
      setRejectingAppointment(null);
      setRejectionReason('');
      loadAppointments();
    } catch (err) {
      console.error('Failed to reject appointment:', err);
      alert(err.message || 'Error rejecting appointment');
    } finally {
      setSubmittingReject(false);
    }
  };

  const handleOpenCompleteModal = (app) => {
    setCompletingAppointment(app);
    setDoctorNotes(app.doctor_notes || app.reason || '');
    setCompleteError(null);

    // Initialize prescription state prefilled from visit reason
    setIncludePrescription(true);
    setPrescriptionDiagnosis(app.reason || '');
    setPrescriptionNotes('');
    setPrescriptionValidUntil('');
    setMedications([
      {
        medication_name: '',
        dosage: '1 tablet',
        frequency: 'Twice daily',
        duration: '5 days',
        route_of_administration: 'Oral',
        instructions: 'Take after meals',
      },
    ]);

    // Initialize diagnostic lab tests state
    setRequireLabTests(false);
    setLabPriority('ROUTINE');
    setLabClinicalNotes('');
    setSelectedLabTestIds([]);
    setLabSearchQuery('');
    setLabCategoryFilter('ALL');

    if (labCatalog.length === 0) {
      loadLabCatalog();
    }
  };

  const handleAddMedicationRow = () => {
    setMedications((prev) => [
      ...prev,
      {
        medication_name: '',
        dosage: '1 tablet',
        frequency: 'Twice daily',
        duration: '5 days',
        route_of_administration: 'Oral',
        instructions: 'Take after meals',
      },
    ]);
  };

  const handleMedicationChange = (index, field, value) => {
    setMedications((prev) => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: value };
      return updated;
    });
  };

  const handleRemoveMedicationRow = (index) => {
    setMedications((prev) => {
      if (prev.length <= 1) {
        return [
          {
            medication_name: '',
            dosage: '1 tablet',
            frequency: 'Twice daily',
            duration: '5 days',
            route_of_administration: 'Oral',
            instructions: 'Take after meals',
          },
        ];
      }
      return prev.filter((_, i) => i !== index);
    });
  };

  const handleToggleLabTest = (testId) => {
    setSelectedLabTestIds((prev) =>
      prev.includes(testId) ? prev.filter((id) => id !== testId) : [...prev, testId]
    );
  };

  const handleCompleteSubmit = async (e) => {
    e.preventDefault();
    if (!completingAppointment) return;

    if (!doctorNotes.trim()) {
      setCompleteError('Please provide a clinical consultation summary & instructions.');
      return;
    }

    const validMedications = medications.filter(
      (m) => m.medication_name && m.medication_name.trim()
    );

    if (includePrescription && validMedications.length === 0) {
      setCompleteError('You selected to issue a digital prescription. Please specify at least one medication name.');
      return;
    }

    if (requireLabTests && selectedLabTestIds.length === 0) {
      setCompleteError('You selected that diagnostic tests are required. Please select at least one laboratory test from the catalog.');
      return;
    }

    try {
      setSubmittingComplete(true);
      setCompleteError(null);

      // 1. Conclude and complete consultation appointment
      await appointmentService.completeAppointment(
        completingAppointment.id,
        doctorNotes.trim()
      );

      const successTasks = ['Consultation marked as completed'];

      // 2. Author and issue prescription if requested
      if (includePrescription && validMedications.length > 0) {
        try {
          await prescriptionService.createPrescription({
            appointment_id: completingAppointment.id,
            diagnosis: prescriptionDiagnosis.trim() || doctorNotes.trim() || 'Clinical Consultation',
            clinical_notes: prescriptionNotes.trim() || undefined,
            valid_until: prescriptionValidUntil || undefined,
            items: validMedications.map((m) => ({
              medication_name: m.medication_name.trim(),
              dosage: m.dosage?.trim() || 'As directed',
              frequency: m.frequency?.trim() || 'Twice daily',
              duration: m.duration?.trim() || '5 days',
              route_of_administration: m.route_of_administration?.trim() || 'Oral',
              instructions: m.instructions?.trim() || undefined,
            })),
          });
          successTasks.push('Digital prescription routed to Patient portal & Pharmacy logins');
        } catch (rxErr) {
          console.error('Prescription creation failed:', rxErr);
          throw new Error(`Consultation was concluded, but creating prescription failed: ${rxErr.message}`);
        }
      }

      // 3. Create diagnostic lab order if requested
      if (requireLabTests && selectedLabTestIds.length > 0) {
        try {
          await labService.createOrder({
            patient_id: completingAppointment.patient_id,
            priority: labPriority,
            clinical_notes: labClinicalNotes.trim() || doctorNotes.trim() || undefined,
            items: selectedLabTestIds.map((testId) => ({
              lab_test_id: testId,
            })),
          });
          successTasks.push('Diagnostic lab requisition dispatched to Laboratory Technician portal');
        } catch (labErr) {
          console.error('Lab order creation failed:', labErr);
          throw new Error(`Consultation saved, but lab order dispatch failed: ${labErr.message}`);
        }
      }

      setActionMessage(successTasks.join(' • '));
      setCompletingAppointment(null);
      setDoctorNotes('');
      loadAppointments();
    } catch (err) {
      console.error('Failed to complete consultation:', err);
      setCompleteError(err.message || 'Error completing consultation.');
    } finally {
      setSubmittingComplete(false);
    }
  };

  const getStatusBadge = (status) => {
    switch (status) {
      case 'PENDING':
        return <Badge variant="amber">Pending Your Review</Badge>;
      case 'CONFIRMED':
        return <Badge variant="green">Confirmed</Badge>;
      case 'COMPLETED':
        return <Badge variant="blue">Completed</Badge>;
      case 'CANCELLED':
        return <Badge variant="slate">Cancelled</Badge>;
      case 'REJECTED':
        return <Badge variant="rose">Declined</Badge>;
      default:
        return <Badge>{status}</Badge>;
    }
  };

  const filteredAppointments = appointments.filter((app) => {
    if (activeTab === 'ALL') return true;
    if (activeTab === 'CANCELLED') return app.status === 'CANCELLED' || app.status === 'REJECTED';
    return app.status === activeTab;
  });

  return (
    <div className="animate-fade-in">
      {/* Header */}
      <div style={{ marginBottom: '2rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', marginBottom: '0.25rem' }}>
          <Calendar size={28} color="var(--primary-700)" />
          <h1 style={{ fontSize: '1.875rem', fontWeight: 800 }}>Patient Consultations & Schedule</h1>
        </div>
        <p style={{ color: 'var(--secondary-500)', fontSize: '0.9375rem' }}>
          Manage incoming consultation requests, review clinical histories, and record visit outcomes.
        </p>
      </div>

      {actionMessage && (
        <div
          style={{
            background: '#dcfce7',
            border: '1px solid #bbf7d0',
            color: '#15803d',
            padding: '0.75rem 1rem',
            borderRadius: 'var(--radius-md)',
            marginBottom: '1.5rem',
            fontSize: '0.875rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
          }}
        >
          <CheckCircle size={16} />
          <span>{actionMessage}</span>
        </div>
      )}

      {/* Tabs */}
      <div style={{ display: 'flex', gap: '0.5rem', borderBottom: '1px solid var(--secondary-200)', marginBottom: '1.5rem', overflowX: 'auto', paddingBottom: '0.25rem' }}>
        {[
          { id: 'ALL', label: 'All Consultations', count: appointments.length },
          { id: 'PENDING', label: 'Pending Requests', count: appointments.filter((a) => a.status === 'PENDING').length },
          { id: 'CONFIRMED', label: 'Confirmed Visits', count: appointments.filter((a) => a.status === 'CONFIRMED').length },
          { id: 'COMPLETED', label: 'Completed History', count: appointments.filter((a) => a.status === 'COMPLETED').length },
          { id: 'CANCELLED', label: 'Cancelled / Declined', count: appointments.filter((a) => a.status === 'CANCELLED' || a.status === 'REJECTED').length },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            style={{
              padding: '0.5rem 1rem',
              borderRadius: 'var(--radius-md) var(--radius-md) 0 0',
              border: 'none',
              borderBottom: activeTab === tab.id ? '2px solid var(--primary-600)' : '2px solid transparent',
              background: activeTab === tab.id ? 'var(--primary-50)' : 'transparent',
              color: activeTab === tab.id ? 'var(--primary-800)' : 'var(--secondary-600)',
              fontWeight: activeTab === tab.id ? 700 : 500,
              fontSize: '0.875rem',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              whiteSpace: 'nowrap',
            }}
          >
            <span>{tab.label}</span>
            <span
              style={{
                fontSize: '0.75rem',
                padding: '2px 6px',
                borderRadius: '10px',
                background: activeTab === tab.id ? 'var(--primary-200)' : 'var(--secondary-200)',
                color: activeTab === tab.id ? 'var(--primary-900)' : 'var(--secondary-700)',
              }}
            >
              {tab.count}
            </span>
          </button>
        ))}
      </div>

      {/* Consultations List */}
      {loading ? (
        <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--secondary-500)' }}>
          Loading consultation schedule...
        </div>
      ) : filteredAppointments.length === 0 ? (
        <Card style={{ textAlign: 'center', padding: '3.5rem 1rem' }}>
          <Calendar size={40} color="var(--secondary-400)" style={{ marginBottom: '1rem' }} />
          <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '0.5rem' }}>No Consultations in this View</h3>
          <p style={{ color: 'var(--secondary-500)', fontSize: '0.875rem' }}>
            {activeTab === 'ALL' ? 'No patient appointments scheduled yet.' : `No consultations with status "${activeTab}".`}
          </p>
        </Card>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {filteredAppointments.map((app) => (
            <Card key={app.id} hover className="glass-panel">
              {/* Card Header & Actions */}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
                <div style={{ display: 'flex', gap: '1rem', alignItems: 'center' }}>
                  <div
                    style={{
                      width: '46px',
                      height: '46px',
                      borderRadius: '12px',
                      background: 'var(--primary-100)',
                      color: 'var(--primary-700)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontWeight: 800,
                      fontSize: '1.125rem',
                    }}
                  >
                    {app.patient?.user?.full_name ? app.patient.user.full_name.charAt(0) : 'P'}
                  </div>

                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap', marginBottom: '2px' }}>
                      <h3 style={{ fontSize: '1.125rem', fontWeight: 700 }}>
                        {app.patient?.user?.full_name || `Patient #${app.patient_id}`}
                      </h3>
                      {getStatusBadge(app.status)}
                    </div>
                    <div style={{ fontSize: '0.8125rem', color: 'var(--secondary-500)' }}>
                      Email: {app.patient?.user?.email || 'N/A'} • Contact: {app.patient?.emergency_contact || 'N/A'}
                    </div>
                  </div>
                </div>

                {/* Workflow Actions */}
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
                  <Button
                    variant="secondary"
                    style={{ padding: '0.4rem 0.75rem', fontSize: '0.8125rem' }}
                    onClick={() => setViewingPatientSummaryId(app.patient_id)}
                  >
                    <HeartPulse size={14} color="var(--primary-600)" /> Medical Summary
                  </Button>

                  {app.status === 'PENDING' && (
                    <>
                      <Button
                        variant="primary"
                        style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem' }}
                        onClick={() => handleConfirm(app.id)}
                      >
                        <CheckCircle size={14} /> Accept & Confirm
                      </Button>
                      <Button
                        variant="danger"
                        style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem' }}
                        onClick={() => {
                          setRejectingAppointment(app);
                          setRejectionReason('');
                        }}
                      >
                        <XCircle size={14} /> Decline
                      </Button>
                    </>
                  )}

                  {(app.status === 'CONFIRMED' || app.status === 'PENDING') && (
                    <>
                      <Button
                        variant="primary"
                        style={{
                          padding: '0.4rem 0.875rem',
                          fontSize: '0.8125rem',
                          background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '6px',
                        }}
                        onClick={() => {
                          setTelehealthAppt(app);
                          setIsTelehealthOpen(true);
                        }}
                      >
                        <Video size={14} /> Video / Camera Call
                      </Button>

                      <Button
                        variant="outline"
                        style={{
                          padding: '0.4rem 0.875rem',
                          fontSize: '0.8125rem',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '6px',
                          borderColor: '#38bdf8',
                          color: '#0284c7',
                        }}
                        onClick={() => {
                          setCameraAppt(app);
                          setIsCameraOpen(true);
                        }}
                      >
                        <Camera size={14} /> Camera Snapshot
                      </Button>
                    </>
                  )}

                  {app.status === 'CONFIRMED' && (
                    <Button
                      variant="primary"
                      style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem', background: 'var(--accent-emerald)' }}
                      onClick={() => handleOpenCompleteModal(app)}
                    >
                      <CheckCircle size={14} /> Mark as Completed
                    </Button>
                  )}
                </div>
              </div>

              {/* Consultation Timing and Reason */}
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                  gap: '1rem',
                  padding: '0.875rem 1rem',
                  background: '#f8fafc',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--secondary-200)',
                  marginBottom: '1rem',
                  fontSize: '0.8125rem',
                }}
              >
                <div>
                  <div style={{ color: 'var(--secondary-500)', marginBottom: '2px' }}>Scheduled Date & Time</div>
                  <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <Clock size={14} color="var(--primary-600)" />
                    {formatDateTime(app.scheduled_start)}
                  </div>
                </div>

                <div>
                  <div style={{ color: 'var(--secondary-500)', marginBottom: '2px' }}>Reason for Visit</div>
                  <div style={{ fontWeight: 600 }}>{app.reason || app.reason_for_visit || 'General Consultation'}</div>
                </div>

                <div>
                  <div style={{ color: 'var(--secondary-500)', marginBottom: '2px' }}>Patient Allergies / Blood Group</div>
                  <div style={{ fontWeight: 600, color: 'var(--accent-rose)' }}>
                    Allergies: {formatAllergiesDisplay(app.patient?.allergies)} • {app.patient?.blood_group || 'Blood: O+'}
                  </div>
                </div>
              </div>

              {/* Patient Notes */}
              {app.patient_notes && (
                <div style={{ fontSize: '0.8125rem', color: 'var(--secondary-700)', marginBottom: '0.75rem', padding: '0.5rem 0.75rem', background: '#ffffff', borderRadius: '6px', border: '1px solid var(--secondary-200)' }}>
                  <strong>Patient Symptoms Note:</strong> {app.patient_notes}
                </div>
              )}

              {/* Recorded Outcome / Notes */}
              {app.status === 'COMPLETED' && app.doctor_notes && (
                <div style={{ background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: '8px', padding: '0.75rem', color: '#166534', fontSize: '0.8125rem' }}>
                  <strong>Physician Clinical Notes:</strong> {app.doctor_notes}
                </div>
              )}

              {app.status === 'REJECTED' && app.rejection_reason && (
                <div style={{ background: '#fff1f2', border: '1px solid #fecdd3', borderRadius: '8px', padding: '0.75rem', color: '#9f1239', fontSize: '0.8125rem' }}>
                  <strong>Decline Reason:</strong> {app.rejection_reason}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}

      {/* Reject Reason Modal */}
      {rejectingAppointment && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.6)',
            backdropFilter: 'blur(4px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 100,
            padding: '1rem',
          }}
        >
          <div
            className="animate-fade-in"
            style={{
              backgroundColor: '#ffffff',
              borderRadius: 'var(--radius-lg)',
              maxWidth: '460px',
              width: '100%',
              boxShadow: 'var(--shadow-xl)',
              overflow: 'hidden',
              padding: '1.5rem',
            }}
          >
            <h3 style={{ fontSize: '1.125rem', fontWeight: 700, marginBottom: '0.75rem' }}>
              Decline Consultation Request
            </h3>
            <p style={{ fontSize: '0.875rem', color: 'var(--secondary-600)', marginBottom: '1.25rem' }}>
              Decline booking request for <strong>{rejectingAppointment.patient?.user?.full_name}</strong>.
            </p>

            <form onSubmit={handleRejectSubmit}>
              <div className="form-group">
                <label className="form-label">Reason / Feedback for Patient</label>
                <textarea
                  className="form-input"
                  rows={3}
                  required
                  placeholder="e.g. Schedule clash with clinical rounds; please re-book for tomorrow afternoon."
                  value={rejectionReason}
                  onChange={(e) => setRejectionReason(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'flex-end', marginTop: '1.5rem' }}>
                <Button variant="secondary" onClick={() => setRejectingAppointment(null)} disabled={submittingReject}>
                  Cancel
                </Button>
                <Button type="submit" variant="danger" disabled={submittingReject}>
                  {submittingReject ? 'Declining...' : 'Confirm Decline'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Complete Notes, Prescription & Lab Requisition Modal */}
      {completingAppointment && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.65)',
            backdropFilter: 'blur(5px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 100,
            padding: '1rem',
          }}
        >
          <div
            className="animate-fade-in"
            style={{
              backgroundColor: '#ffffff',
              borderRadius: 'var(--radius-lg)',
              maxWidth: '840px',
              width: '100%',
              maxHeight: '92vh',
              display: 'flex',
              flexDirection: 'column',
              boxShadow: 'var(--shadow-xl)',
              overflow: 'hidden',
            }}
          >
            {/* Modal Header */}
            <div
              style={{
                padding: '1.25rem 1.5rem',
                borderBottom: '1px solid var(--secondary-200)',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                background: 'linear-gradient(to right, #f8fafc, #ffffff)',
              }}
            >
              <div>
                <h3 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--secondary-900)', margin: 0 }}>
                  Complete Clinical Consultation
                </h3>
                <p style={{ fontSize: '0.8125rem', color: 'var(--secondary-600)', margin: '0.25rem 0 0' }}>
                  Patient: <strong>{completingAppointment.patient?.user?.full_name}</strong> • Visit ID #{completingAppointment.id}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setCompletingAppointment(null)}
                style={{
                  background: 'none',
                  border: 'none',
                  cursor: 'pointer',
                  color: 'var(--secondary-500)',
                  padding: '0.25rem',
                  display: 'flex',
                  alignItems: 'center',
                }}
              >
                <X size={20} />
              </button>
            </div>

            {/* Modal Scrollable Body */}
            <form onSubmit={handleCompleteSubmit} style={{ display: 'flex', flexDirection: 'column', overflow: 'hidden', flex: 1 }}>
              <div style={{ padding: '1.5rem', overflowY: 'auto', flex: 1, display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                {completeError && (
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
                    }}
                  >
                    <AlertCircle size={18} style={{ flexShrink: 0 }} />
                    <span>{completeError}</span>
                  </div>
                )}

                {/* Section 1: Clinical Observations & Notes */}
                <div style={{ background: '#f8fafc', padding: '1.25rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--secondary-200)' }}>
                  <label className="form-label" style={{ fontWeight: 700, fontSize: '0.9375rem', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <FileText size={18} color="var(--primary-600)" />
                    Clinical Consultation Summary & Instructions <span style={{ color: 'var(--accent-rose)' }}>*</span>
                  </label>
                  <textarea
                    className="form-input"
                    rows={3}
                    required
                    placeholder="Record clinical observations, visit outcome, lifestyle advice, follow-up timeline..."
                    value={doctorNotes}
                    onChange={(e) => setDoctorNotes(e.target.value)}
                    style={{ background: '#ffffff' }}
                  />
                </div>

                {/* Section 2: Prescription Authoring (Routes to Pharmacy & Patient) */}
                <div style={{ border: '1px solid #bfdbfe', borderRadius: 'var(--radius-md)', background: '#eff6ff', padding: '1.25rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', cursor: 'pointer', fontWeight: 700, fontSize: '0.9375rem', color: '#1e40af' }}>
                      <input
                        type="checkbox"
                        checked={includePrescription}
                        onChange={(e) => setIncludePrescription(e.target.checked)}
                        style={{ width: '18px', height: '18px', accentColor: 'var(--primary-600)', cursor: 'pointer' }}
                      />
                      <Pill size={18} color="#2563eb" />
                      Prescribe Medications for this Patient
                    </label>
                    <Badge variant="blue">Routes to Pharmacy & Patient Portal</Badge>
                  </div>
                  <p style={{ fontSize: '0.8125rem', color: '#3b82f6', marginBottom: includePrescription ? '1rem' : 0 }}>
                    Prescribed drugs will automatically update in the Pharmacy dispensing portal and be added to the patient's medical history.
                  </p>

                  {includePrescription && (
                    <div style={{ background: '#ffffff', padding: '1rem', borderRadius: 'var(--radius-md)', border: '1px solid #dbeafe', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="form-label" style={{ fontSize: '0.8125rem' }}>Diagnosis / Medical Condition</label>
                          <input
                            type="text"
                            className="form-input"
                            placeholder="e.g. Acute Pharyngitis, Seasonal Rhinitis"
                            value={prescriptionDiagnosis}
                            onChange={(e) => setPrescriptionDiagnosis(e.target.value)}
                          />
                        </div>
                        <div>
                          <label className="form-label" style={{ fontSize: '0.8125rem' }}>Pharmacy / Patient Instructions</label>
                          <input
                            type="text"
                            className="form-input"
                            placeholder="e.g. Dispense generic if available; take with meals"
                            value={prescriptionNotes}
                            onChange={(e) => setPrescriptionNotes(e.target.value)}
                          />
                        </div>
                      </div>

                      {/* Medication Rows */}
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                          <span style={{ fontSize: '0.8125rem', fontWeight: 700, color: 'var(--secondary-700)' }}>
                            Medication Items ({medications.length})
                          </span>
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={handleAddMedicationRow}
                            style={{ padding: '0.25rem 0.625rem', fontSize: '0.75rem', gap: '4px' }}
                          >
                            <Plus size={13} /> Add Another Drug
                          </Button>
                        </div>

                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                          {medications.map((med, idx) => (
                            <div
                              key={idx}
                              style={{
                                display: 'grid',
                                gridTemplateColumns: '1.6fr 1fr 1fr 0.9fr 1fr 1.2fr auto',
                                gap: '0.5rem',
                                alignItems: 'center',
                                padding: '0.625rem',
                                background: '#f8fafc',
                                borderRadius: '6px',
                                border: '1px solid var(--secondary-200)',
                              }}
                            >
                              <div>
                                <input
                                  type="text"
                                  className="form-input"
                                  placeholder="Drug name *"
                                  value={med.medication_name}
                                  onChange={(e) => handleMedicationChange(idx, 'medication_name', e.target.value)}
                                  style={{ fontSize: '0.8125rem', padding: '0.35rem 0.5rem' }}
                                />
                              </div>
                              <div>
                                <input
                                  type="text"
                                  className="form-input"
                                  placeholder="Dosage (500mg)"
                                  value={med.dosage}
                                  onChange={(e) => handleMedicationChange(idx, 'dosage', e.target.value)}
                                  style={{ fontSize: '0.8125rem', padding: '0.35rem 0.5rem' }}
                                />
                              </div>
                              <div>
                                <select
                                  className="form-input"
                                  value={med.frequency}
                                  onChange={(e) => handleMedicationChange(idx, 'frequency', e.target.value)}
                                  style={{ fontSize: '0.8125rem', padding: '0.35rem 0.5rem' }}
                                >
                                  <option value="Once daily">Once daily</option>
                                  <option value="Twice daily">Twice daily</option>
                                  <option value="Three times daily">Three times daily</option>
                                  <option value="Four times daily">Four times daily</option>
                                  <option value="Every 8 hours">Every 8 hours</option>
                                  <option value="As needed (PRN)">As needed (PRN)</option>
                                </select>
                              </div>
                              <div>
                                <input
                                  type="text"
                                  className="form-input"
                                  placeholder="Duration (5d)"
                                  value={med.duration}
                                  onChange={(e) => handleMedicationChange(idx, 'duration', e.target.value)}
                                  style={{ fontSize: '0.8125rem', padding: '0.35rem 0.5rem' }}
                                />
                              </div>
                              <div>
                                <select
                                  className="form-input"
                                  value={med.route_of_administration}
                                  onChange={(e) => handleMedicationChange(idx, 'route_of_administration', e.target.value)}
                                  style={{ fontSize: '0.8125rem', padding: '0.35rem 0.5rem' }}
                                >
                                  <option value="Oral">Oral</option>
                                  <option value="Topical">Topical</option>
                                  <option value="Inhalation">Inhalation</option>
                                  <option value="Intravenous">Intravenous</option>
                                  <option value="Ophthalmic">Ophthalmic</option>
                                </select>
                              </div>
                              <div>
                                <input
                                  type="text"
                                  className="form-input"
                                  placeholder="Instructions"
                                  value={med.instructions}
                                  onChange={(e) => handleMedicationChange(idx, 'instructions', e.target.value)}
                                  style={{ fontSize: '0.8125rem', padding: '0.35rem 0.5rem' }}
                                />
                              </div>
                              <div>
                                <button
                                  type="button"
                                  onClick={() => handleRemoveMedicationRow(idx)}
                                  disabled={medications.length <= 1}
                                  style={{
                                    border: 'none',
                                    background: 'none',
                                    color: medications.length <= 1 ? 'var(--secondary-300)' : 'var(--accent-rose)',
                                    cursor: medications.length <= 1 ? 'not-allowed' : 'pointer',
                                    padding: '0.25rem',
                                  }}
                                  title="Remove item"
                                >
                                  <Trash2 size={16} />
                                </button>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  )}
                </div>

                {/* Section 3: Diagnostic Lab Orders (Routes to Lab Technician Portal) */}
                <div style={{ border: '1px solid #a7f3d0', borderRadius: 'var(--radius-md)', background: '#ecfdf5', padding: '1.25rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', cursor: 'pointer', fontWeight: 700, fontSize: '0.9375rem', color: '#065f46' }}>
                      <input
                        type="checkbox"
                        checked={requireLabTests}
                        onChange={(e) => setRequireLabTests(e.target.checked)}
                        style={{ width: '18px', height: '18px', accentColor: 'var(--accent-emerald)', cursor: 'pointer' }}
                      />
                      <FlaskConical size={18} color="#059669" />
                      Any Diagnostic Lab Tests Required?
                    </label>
                    <Badge variant="emerald">Routes to Lab Technician Portal</Badge>
                  </div>
                  <p style={{ fontSize: '0.8125rem', color: '#047857', marginBottom: requireLabTests ? '1rem' : 0 }}>
                    Select diagnostic tests to be performed. Requisitions will appear in the Laboratory Technician work queue for sample collection & analysis.
                  </p>

                  {requireLabTests && (
                    <div style={{ background: '#ffffff', padding: '1rem', borderRadius: 'var(--radius-md)', border: '1px solid #d1fae5', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="form-label" style={{ fontSize: '0.8125rem' }}>Requisition Priority</label>
                          <select
                            className="form-input"
                            value={labPriority}
                            onChange={(e) => setLabPriority(e.target.value)}
                            style={{ fontSize: '0.875rem' }}
                          >
                            <option value="ROUTINE">Routine (Standard turnaround)</option>
                            <option value="URGENT">Urgent (Expedited processing)</option>
                            <option value="STAT">STAT (Immediate emergency turnaround)</option>
                          </select>
                        </div>
                        <div>
                          <label className="form-label" style={{ fontSize: '0.8125rem' }}>Clinical Instructions for Lab Staff</label>
                          <input
                            type="text"
                            className="form-input"
                            placeholder="e.g. Fasting 10hrs required; handle with EDTA tube"
                            value={labClinicalNotes}
                            onChange={(e) => setLabClinicalNotes(e.target.value)}
                          />
                        </div>
                      </div>

                      {/* Lab Test Catalog Selector */}
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem', flexWrap: 'wrap', gap: '0.5rem' }}>
                          <span style={{ fontSize: '0.8125rem', fontWeight: 700, color: 'var(--secondary-700)' }}>
                            Select Tests from Catalog ({selectedLabTestIds.length} selected)
                          </span>
                          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                            <div style={{ position: 'relative', width: '200px' }}>
                              <Search size={14} style={{ position: 'absolute', left: '8px', top: '50%', transform: 'translateY(-50%)', color: 'var(--secondary-400)' }} />
                              <input
                                type="text"
                                className="form-input"
                                placeholder="Filter tests..."
                                value={labSearchQuery}
                                onChange={(e) => setLabSearchQuery(e.target.value)}
                                style={{ paddingLeft: '26px', fontSize: '0.75rem', padding: '0.25rem 0.5rem 0.25rem 26px' }}
                              />
                            </div>
                          </div>
                        </div>

                        {/* Category filter pills */}
                        <div style={{ display: 'flex', gap: '0.35rem', overflowX: 'auto', paddingBottom: '0.25rem', marginBottom: '0.75rem' }}>
                          {['ALL', ...Array.from(new Set(labCatalog.map((t) => t.category).filter(Boolean)))].map((cat) => (
                            <button
                              key={cat}
                              type="button"
                              onClick={() => setLabCategoryFilter(cat)}
                              style={{
                                padding: '2px 8px',
                                borderRadius: '12px',
                                border: '1px solid',
                                borderColor: labCategoryFilter === cat ? 'var(--accent-emerald)' : 'var(--secondary-200)',
                                background: labCategoryFilter === cat ? '#d1fae5' : '#f8fafc',
                                color: labCategoryFilter === cat ? '#065f46' : 'var(--secondary-600)',
                                fontSize: '0.6875rem',
                                fontWeight: labCategoryFilter === cat ? 700 : 500,
                                cursor: 'pointer',
                                whiteSpace: 'nowrap',
                              }}
                            >
                              {cat}
                            </button>
                          ))}
                        </div>

                        {/* Test Cards List */}
                        {loadingCatalog ? (
                          <div style={{ textAlign: 'center', padding: '1rem', fontSize: '0.8125rem', color: 'var(--secondary-500)' }}>
                            Loading laboratory test catalog...
                          </div>
                        ) : labCatalog.filter((test) => {
                            const q = labSearchQuery.trim().toLowerCase();
                            const matchesSearch =
                              !q ||
                              test.test_name?.toLowerCase().includes(q) ||
                              test.test_code?.toLowerCase().includes(q) ||
                              test.category?.toLowerCase().includes(q) ||
                              test.specimen_type?.toLowerCase().includes(q);
                            const matchesCategory =
                              !labCategoryFilter || labCategoryFilter === 'ALL' || test.category === labCategoryFilter;
                            return matchesSearch && matchesCategory;
                          }).length === 0 ? (
                          <div style={{ textAlign: 'center', padding: '1rem', fontSize: '0.8125rem', color: 'var(--secondary-500)' }}>
                            No catalog tests found matching filter.
                          </div>
                        ) : (
                          <div
                            style={{
                              display: 'grid',
                              gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))',
                              gap: '0.5rem',
                              maxHeight: '180px',
                              overflowY: 'auto',
                              padding: '2px',
                            }}
                          >
                            {labCatalog
                              .filter((test) => {
                                const q = labSearchQuery.trim().toLowerCase();
                                const matchesSearch =
                                  !q ||
                                  test.test_name?.toLowerCase().includes(q) ||
                                  test.test_code?.toLowerCase().includes(q) ||
                                  test.category?.toLowerCase().includes(q) ||
                                  test.specimen_type?.toLowerCase().includes(q);
                                const matchesCategory =
                                  !labCategoryFilter || labCategoryFilter === 'ALL' || test.category === labCategoryFilter;
                                return matchesSearch && matchesCategory;
                              })
                              .map((t) => {
                                const isSelected = selectedLabTestIds.includes(t.id);
                                return (
                                  <div
                                    key={t.id}
                                    onClick={() => handleToggleLabTest(t.id)}
                                    style={{
                                      border: isSelected ? '1.5px solid #059669' : '1px solid var(--secondary-200)',
                                      background: isSelected ? '#ecfdf5' : '#ffffff',
                                      borderRadius: '6px',
                                      padding: '0.5rem 0.625rem',
                                      cursor: 'pointer',
                                      display: 'flex',
                                      alignItems: 'center',
                                      gap: '0.5rem',
                                      transition: 'all 0.15s ease',
                                    }}
                                  >
                                    <div
                                      style={{
                                        width: '18px',
                                        height: '18px',
                                        borderRadius: '4px',
                                        border: isSelected ? 'none' : '1px solid var(--secondary-300)',
                                        background: isSelected ? '#059669' : '#ffffff',
                                        color: '#ffffff',
                                        display: 'flex',
                                        alignItems: 'center',
                                        justifyContent: 'center',
                                        flexShrink: 0,
                                      }}
                                    >
                                      {isSelected && <Check size={12} strokeWidth={3} />}
                                    </div>
                                    <div style={{ minWidth: 0, flex: 1 }}>
                                      <div style={{ fontSize: '0.8125rem', fontWeight: 600, color: 'var(--secondary-900)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                                        {t.test_name}
                                      </div>
                                      <div style={{ fontSize: '0.6875rem', color: 'var(--secondary-500)' }}>
                                        {t.test_code} • {t.specimen_type || t.category}
                                      </div>
                                    </div>
                                  </div>
                                );
                              })}
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Modal Footer */}
              <div
                style={{
                  padding: '1rem 1.5rem',
                  borderTop: '1px solid var(--secondary-200)',
                  display: 'flex',
                  justifyContent: 'flex-end',
                  gap: '0.75rem',
                  background: '#f8fafc',
                }}
              >
                <Button variant="secondary" onClick={() => setCompletingAppointment(null)} disabled={submittingComplete}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" disabled={submittingComplete} style={{ background: 'var(--accent-emerald)', gap: '6px' }}>
                  <CheckCircle size={16} />
                  {submittingComplete ? 'Concluding Consultation...' : 'Conclude & Dispatch Workflows'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* Patient Medical Summary Modal */}
      {viewingPatientSummaryId && (
        <DoctorPatientSummaryModal
          patientId={viewingPatientSummaryId}
          onClose={() => setViewingPatientSummaryId(null)}
        />
      )}

      {/* Live Telehealth Video Consultation Modal */}
      <VideoConsultationModal
        isOpen={isTelehealthOpen}
        onClose={() => {
          setIsTelehealthOpen(false);
          setTelehealthAppt(null);
        }}
        appointment={telehealthAppt}
        currentUserRole="DOCTOR"
        onSnapshotCaptured={handleDoctorCameraSnapshot}
      />

      {/* Doctor Camera Snapshot Modal */}
      <CameraModal
        isOpen={isCameraOpen}
        onClose={() => {
          setIsCameraOpen(false);
          setCameraAppt(null);
        }}
        onCapture={handleDoctorCameraSnapshot}
        title="Doctor Clinical Camera"
        subtitle="Capture high-resolution patient symptoms, dermatology lesions, or clinical documentation."
      />
    </div>
  );
}

export default DoctorAppointmentsPage;
