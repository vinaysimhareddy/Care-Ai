import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Stethoscope,
  Search,
  Calendar,
  Clock,
  DollarSign,
  Award,
  Building,
  CheckCircle,
  AlertCircle,
  Lock,
  X,
  Sparkles,
} from 'lucide-react';
import Card from '../../components/common/Card';
import Button from '../../components/common/Button';
import Badge from '../../components/common/Badge';
import useAuth from '../../hooks/useAuth';
import doctorService from '../../services/doctorService';
import appointmentService from '../../services/appointmentService';
import { formatCurrency } from '../../utils/formatters';

function toLocalDateStr(dateObj) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function addMinutesToTimeStr(timeStr, minutesToAdd) {
  const [hh, mm] = timeStr.split(':').map(Number);
  const total = hh * 60 + mm + minutesToAdd;
  const endH = String(Math.floor(total / 60) % 24).padStart(2, '0');
  const endM = String(total % 60).padStart(2, '0');
  return `${endH}:${endM}:00`;
}

export function DoctorDirectoryPage() {
  const { isAuthenticated, isPatient } = useAuth();
  const navigate = useNavigate();

  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedDoctor, setSelectedDoctor] = useState(null);

  // Booking Modal Form State
  const [bookingDate, setBookingDate] = useState('');
  const [bookingTime, setBookingTime] = useState('');
  const [availableSlots, setAvailableSlots] = useState([]);
  const [slotDetails, setSlotDetails] = useState([]);
  const [slotDuration, setSlotDuration] = useState(30);
  const [slotMetadata, setSlotMetadata] = useState(null);
  const [calendarDays, setCalendarDays] = useState([]);
  const [weeklySummary, setWeeklySummary] = useState([]);
  const [loadingCalendar, setLoadingCalendar] = useState(false);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [reason, setReason] = useState('');
  const [patientNotes, setPatientNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [bookingError, setBookingError] = useState(null);
  const [bookingSuccess, setBookingSuccess] = useState(false);

  useEffect(() => {
    loadDoctors();
  }, []);

  // Fetch slots whenever selected doctor or booking date changes
  useEffect(() => {
    if (selectedDoctor && bookingDate) {
      loadSlots(selectedDoctor.id, bookingDate);
    }
  }, [selectedDoctor, bookingDate]);

  const loadDoctors = async (query = '') => {
    try {
      setLoading(true);
      const data = await doctorService.getDirectory(query);
      setDoctors(data || []);
    } catch (err) {
      console.error('Failed to load doctors directory:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadSlots = async (docId, dateStr) => {
    try {
      setLoadingSlots(true);
      setBookingTime('');
      const res = await doctorService.getAvailableSlots(docId, dateStr);
      const slots = res.available_slots || [];
      setAvailableSlots(slots);
      setSlotDetails(res.slots || []);
      setSlotDuration(res.slot_duration_minutes || 30);
      setSlotMetadata(res);
      if (slots.length > 0) {
        setBookingTime(slots[0]); // Select first open slot by default
      }
    } catch (err) {
      console.error('Failed to load available slots:', err);
      setAvailableSlots([]);
      setSlotDetails([]);
      setSlotMetadata(null);
    } finally {
      setLoadingSlots(false);
    }
  };

  const loadCalendar = async (docId) => {
    try {
      setLoadingCalendar(true);
      const todayStr = toLocalDateStr(new Date());
      const cal = await doctorService.getAvailabilityCalendar(docId, todayStr, 28);
      const days = cal?.calendar_days || [];
      setCalendarDays(days);
      setWeeklySummary(cal?.weekly_schedule || []);
      const firstBookable = days.find((d) => d.available_count > 0);
      const fallbackDate = days[0]?.date || todayStr;
      setBookingDate(firstBookable ? firstBookable.date : fallbackDate);
    } catch (err) {
      console.error('Failed to load availability calendar:', err);
      setCalendarDays([]);
      setWeeklySummary([]);
      const tomorrow = new Date();
      tomorrow.setDate(tomorrow.getDate() + 1);
      setBookingDate(toLocalDateStr(tomorrow));
    } finally {
      setLoadingCalendar(false);
    }
  };

  const handleSearch = (e) => {
    e.preventDefault();
    loadDoctors(searchTerm);
  };

  const openBookingModal = (doc) => {
    if (!isAuthenticated) {
      navigate('/login');
      return;
    }
    if (!isPatient) {
      alert('Only registered patients can book consultations.');
      return;
    }
    setSelectedDoctor(doc);
    setBookingError(null);
    setBookingSuccess(false);
    setAvailableSlots([]);
    setSlotDetails([]);
    setSlotMetadata(null);
    setBookingTime('');
    setReason('');
    setPatientNotes('');
    loadCalendar(doc.id);
  };

  const handleBookAppointment = async (e) => {
    e.preventDefault();
    if (!bookingDate || !bookingTime) {
      setBookingError('Please select both a consultation date and an available time slot.');
      return;
    }
    if (!reason.trim()) {
      setBookingError('Please enter a brief reason for the consultation.');
      return;
    }

    try {
      setSubmitting(true);
      setBookingError(null);

      // Validate in local wall-clock time without UTC-shifting the selected slot
      const timeParts = bookingTime.split(':');
      const hours = parseInt(timeParts[0], 10) || 0;
      const minutes = parseInt(timeParts[1], 10) || 0;
      const [year, month, day] = bookingDate.split('-').map(Number);
      const localCheck = new Date(year, month - 1, day, hours, minutes, 0);

      if (isNaN(localCheck.getTime()) || localCheck <= new Date()) {
        setBookingError('Consultation time must be valid and scheduled in the future.');
        setSubmitting(false);
        return;
      }

      const activeSlotObj = slotDetails.find((s) => s.time === bookingTime);
      const effectiveDuration = activeSlotObj?.duration_minutes || slotDuration || 30;
      const hhmm = `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:00`;
      const scheduledStartWall = `${bookingDate}T${hhmm}`;
      const scheduledEndWall = `${bookingDate}T${addMinutesToTimeStr(bookingTime, effectiveDuration)}`;

      await appointmentService.createAppointment({
        doctor_id: selectedDoctor.id,
        scheduled_start: scheduledStartWall,
        scheduled_end: scheduledEndWall,
        reason: reason.trim(),
        patient_notes: patientNotes.trim() || undefined,
      });

      setBookingSuccess(true);
      setTimeout(() => {
        navigate('/patient/appointments');
      }, 1500);
    } catch (err) {
      console.error('Booking failed:', err);
      setBookingError(err.message || 'Failed to book appointment. Please choose another time slot.');
      if (err.status === 409 && selectedDoctor && bookingDate) {
        loadSlots(selectedDoctor.id, bookingDate);
        loadCalendar(selectedDoctor.id);
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="page-container animate-fade-in" style={{ padding: '2rem 1.5rem' }}>
      {/* Header */}
      <div style={{ marginBottom: '2rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
          <div style={{ background: 'var(--primary-100)', color: 'var(--primary-700)', padding: '0.5rem', borderRadius: '10px' }}>
            <Stethoscope size={24} />
          </div>
          <div>
            <h1 style={{ fontSize: '1.875rem', fontWeight: 800 }}>Verified Doctor Directory</h1>
            <p style={{ color: 'var(--secondary-500)', fontSize: '0.9375rem' }}>
              Discover approved medical specialists, check live consultation availability, and book verified appointments.
            </p>
          </div>
        </div>
      </div>

      {/* Search Filter Bar */}
      <Card style={{ marginBottom: '2rem' }}>
        <form onSubmit={handleSearch} style={{ display: 'flex', gap: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <div style={{ flex: '1 1 300px', position: 'relative' }}>
            <Search size={18} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)', color: 'var(--secondary-400)' }} />
            <input
              type="text"
              className="form-input"
              style={{ paddingLeft: '2.5rem' }}
              placeholder="Search by specialization (e.g. Cardiology, Neurology, Pediatrics)..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
          <Button type="submit" variant="primary" icon={Search}>
            Search Doctors
          </Button>
          {searchTerm && (
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setSearchTerm('');
                loadDoctors('');
              }}
            >
              Clear Filter
            </Button>
          )}
        </form>
      </Card>

      {/* Doctor Cards Grid */}
      {loading ? (
        <div style={{ textAlign: 'center', padding: '3rem', color: 'var(--secondary-500)' }}>
          Loading certified practitioners...
        </div>
      ) : doctors.length === 0 ? (
        <Card style={{ textAlign: 'center', padding: '3rem 1rem' }}>
          <Stethoscope size={40} color="var(--secondary-400)" style={{ marginBottom: '1rem' }} />
          <h3 style={{ fontSize: '1.125rem', marginBottom: '0.5rem' }}>No Approved Doctors Found</h3>
          <p style={{ color: 'var(--secondary-500)', fontSize: '0.875rem' }}>
            {searchTerm ? `No specialists match "${searchTerm}". Try another search term.` : 'No approved doctors available at the moment.'}
          </p>
        </Card>
      ) : (
        <div className="grid grid-cols-3 gap-6">
          {doctors.map((doc) => (
            <Card key={doc.id} hover className="glass-panel" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    <div
                      style={{
                        width: '44px',
                        height: '44px',
                        borderRadius: '50%',
                        background: 'var(--primary-100)',
                        color: 'var(--primary-700)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        fontWeight: 800,
                        fontSize: '1.125rem',
                      }}
                    >
                      {doc.user?.full_name ? doc.user.full_name.charAt(0) : 'D'}
                    </div>
                    <div>
                      <h3 style={{ fontSize: '1.125rem', fontWeight: 700 }}>
                        Dr. {doc.user?.full_name || 'Medical Specialist'}
                      </h3>
                      <div style={{ color: 'var(--primary-600)', fontSize: '0.875rem', fontWeight: 600 }}>
                        {doc.specialization}
                      </div>
                    </div>
                  </div>
                  <Badge variant="teal">Verified</Badge>
                </div>

                <p style={{ color: 'var(--secondary-600)', fontSize: '0.8125rem', lineHeight: 1.5, marginBottom: '1rem', minHeight: '38px' }}>
                  {doc.bio || 'Experienced medical practitioner providing personalized clinical consultation and care.'}
                </p>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', borderTop: '1px solid var(--secondary-200)', paddingTop: '0.75rem', marginBottom: '1.25rem', fontSize: '0.8125rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--secondary-700)' }}>
                    <Award size={16} color="var(--primary-600)" />
                    <span><strong>Experience:</strong> {doc.experience_years} years</span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--secondary-700)' }}>
                    <Building size={16} color="var(--primary-600)" />
                    <span><strong>Affiliation:</strong> {doc.hospital_affiliation || 'CareAI Health Network'}</span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--secondary-700)' }}>
                    <DollarSign size={16} color="var(--accent-emerald)" />
                    <span><strong>Consultation Fee:</strong> {formatCurrency(doc.consultation_fee)}</span>
                  </div>
                </div>
              </div>

              <Button
                variant="primary"
                icon={Calendar}
                style={{ width: '100%', padding: '0.625rem' }}
                onClick={() => openBookingModal(doc)}
              >
                Book Appointment
              </Button>
            </Card>
          ))}
        </div>
      )}

      {/* Booking Modal */}
      {selectedDoctor && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.65)',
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
              maxWidth: '640px',
              width: '100%',
              maxHeight: '92vh',
              overflowY: 'auto',
              boxShadow: 'var(--shadow-xl)',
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
                background: 'linear-gradient(135deg, var(--primary-50) 0%, #ffffff 100%)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem' }}>
                <Calendar size={20} color="var(--primary-700)" />
                <div>
                  <h3 style={{ fontSize: '1.125rem', fontWeight: 700 }}>Schedule Consultation</h3>
                  <div style={{ fontSize: '0.8125rem', color: 'var(--secondary-500)' }}>
                    Dr. {selectedDoctor.user?.full_name} • {selectedDoctor.specialization}
                  </div>
                </div>
              </div>
              <button
                onClick={() => setSelectedDoctor(null)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--secondary-400)', padding: '4px' }}
              >
                <X size={20} />
              </button>
            </div>

            {/* Modal Body */}
            <form onSubmit={handleBookAppointment} style={{ padding: '1.5rem' }}>
              {bookingSuccess ? (
                <div style={{ textAlign: 'center', padding: '1.5rem 0' }}>
                  <CheckCircle size={48} color="var(--accent-emerald)" style={{ marginBottom: '1rem' }} />
                  <h3 style={{ fontSize: '1.25rem', fontWeight: 700, color: 'var(--secondary-900)', marginBottom: '0.5rem' }}>
                    Appointment Request Submitted!
                  </h3>
                  <p style={{ color: 'var(--secondary-500)', fontSize: '0.875rem' }}>
                    Your consultation request has been sent to Dr. {selectedDoctor.user?.full_name}. Redirecting to your appointments...
                  </p>
                </div>
              ) : (
                <>
                  {bookingError && (
                    <div
                      style={{
                        background: '#fff1f2',
                        border: '1px solid #fecdd3',
                        color: '#9f1239',
                        padding: '0.75rem 1rem',
                        borderRadius: 'var(--radius-md)',
                        marginBottom: '1.25rem',
                        fontSize: '0.8125rem',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.5rem',
                      }}
                    >
                      <AlertCircle size={16} />
                      <span>{bookingError}</span>
                    </div>
                  )}

                  {/* Consultation Fee Banner */}
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: '#f8fafc', padding: '0.75rem 1rem', borderRadius: '8px', border: '1px solid var(--secondary-200)', marginBottom: '1.25rem', fontSize: '0.875rem' }}>
                    <span style={{ color: 'var(--secondary-600)' }}>Consultation Fee:</span>
                    <strong style={{ color: 'var(--primary-700)', fontSize: '1.125rem' }}>
                      {formatCurrency(selectedDoctor.consultation_fee)}
                    </strong>
                  </div>

                  {/* Doctor Weekly Availability Summary & Calendar Dates */}
                  <div className="form-group">
                    <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span>Doctor Availability Calendar *</span>
                      {loadingCalendar && <span style={{ fontSize: '0.75rem', color: 'var(--primary-600)' }}>Loading calendar...</span>}
                    </label>

                    {weeklySummary.length > 0 && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem', marginBottom: '0.65rem' }}>
                        {weeklySummary.filter((w) => w.is_active).map((w) => (
                          <span
                            key={w.id}
                            style={{
                              fontSize: '0.7rem',
                              fontWeight: 600,
                              padding: '0.2rem 0.5rem',
                              borderRadius: '6px',
                              background: 'var(--primary-50)',
                              color: 'var(--primary-800)',
                              border: '1px solid var(--primary-200)',
                            }}
                          >
                            {(w.day_name || '').slice(0, 3)}: {String(w.start_time).slice(0, 5)}–{String(w.end_time).slice(0, 5)}
                          </span>
                        ))}
                      </div>
                    )}

                    {calendarDays.length > 0 && (
                      <div style={{ display: 'flex', gap: '0.45rem', overflowX: 'auto', paddingBottom: '0.5rem', marginBottom: '0.65rem' }}>
                        {calendarDays.map((day) => {
                          const isSelected = day.date === bookingDate;
                          const dateObj = new Date(`${day.date}T00:00:00`);
                          const dateNum = dateObj.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
                          const hasOpen = day.available_count > 0;
                          const isFull = day.is_working_day && day.available_count === 0 && day.booked_count > 0;
                          return (
                            <button
                              key={day.date}
                              type="button"
                              onClick={() => setBookingDate(day.date)}
                              style={{
                                minWidth: '84px',
                                flexShrink: 0,
                                padding: '0.45rem 0.5rem',
                                borderRadius: '8px',
                                textAlign: 'center',
                                cursor: 'pointer',
                                border: isSelected
                                  ? '2px solid var(--primary-700)'
                                  : `1px solid ${hasOpen ? '#5eead4' : isFull ? '#fecdd3' : 'var(--secondary-200)'}`,
                                background: isSelected
                                  ? 'var(--primary-50)'
                                  : hasOpen
                                    ? '#f0fdfa'
                                    : isFull
                                      ? '#fff1f2'
                                      : '#f8fafc',
                                color: day.is_unavailable_date || isFull
                                  ? '#9f1239'
                                  : hasOpen
                                    ? '#115e59'
                                    : 'var(--secondary-500)',
                              }}
                            >
                              <div style={{ fontSize: '0.68rem', fontWeight: 700 }}>{day.day_name.slice(0, 3)}</div>
                              <div style={{ fontSize: '0.8rem', fontWeight: 800 }}>{dateNum}</div>
                              <div style={{ fontSize: '0.65rem', fontWeight: 600, marginTop: '2px' }}>
                                {day.is_unavailable_date
                                  ? 'Leave'
                                  : hasOpen
                                    ? `${day.available_count} open`
                                    : isFull
                                      ? 'All booked'
                                      : 'Off'}
                              </div>
                            </button>
                          );
                        })}
                      </div>
                    )}

                    <input
                      type="date"
                      className="form-input"
                      required
                      min={toLocalDateStr(new Date())}
                      value={bookingDate}
                      onChange={(e) => setBookingDate(e.target.value)}
                    />
                  </div>

                  {/* Dynamic Available & Booked Time Slot Picker */}
                  <div className="form-group">
                    <label className="form-label" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
                      <span>Consultation Time Slots *</span>
                      {loadingSlots && <span style={{ fontSize: '0.75rem', color: 'var(--primary-600)' }}>Checking live slots...</span>}
                    </label>
                    {slotMetadata?.windows?.length > 0 && !slotMetadata?.is_unavailable_date && (
                      <div style={{ fontSize: '0.75rem', color: 'var(--secondary-600)', marginBottom: '0.5rem' }}>
                        Doctor hours on {slotMetadata.day_name || bookingDate}: <strong>{slotMetadata.windows.join(' | ')}</strong>
                      </div>
                    )}

                    {loadingSlots ? (
                      <div style={{ padding: '1rem', textAlign: 'center', fontSize: '0.8125rem', color: 'var(--secondary-500)' }}>
                        Loading available slots for {bookingDate}...
                      </div>
                    ) : slotDetails.length === 0 && availableSlots.length === 0 ? (
                      <div
                        style={{
                          padding: '1rem',
                          background: '#fffbeb',
                          border: '1px solid #fde68a',
                          borderRadius: '8px',
                          color: '#92400e',
                          fontSize: '0.8125rem',
                          textAlign: 'center',
                        }}
                      >
                        {slotMetadata?.is_unavailable_date
                          ? `Doctor is unavailable on ${bookingDate} (${slotMetadata.unavailable_reason || 'Scheduled leave'}). Please choose another date.`
                          : `No consultation hours are scheduled on ${slotMetadata?.day_name || bookingDate}. Please pick a highlighted available date from the calendar above.`}
                      </div>
                    ) : (
                      <>
                        {availableSlots.length === 0 && (
                          <div
                            style={{
                              padding: '0.65rem 0.85rem',
                              background: '#fff1f2',
                              border: '1px solid #fecdd3',
                              borderRadius: '8px',
                              color: '#9f1239',
                              fontSize: '0.8rem',
                              marginBottom: '0.65rem',
                            }}
                          >
                            All scheduled slots on {bookingDate} are already booked for other patients. Please select another date.
                          </div>
                        )}
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem', maxHeight: '190px', overflowY: 'auto', padding: '2px' }}>
                          {(slotDetails.length > 0 ? slotDetails : availableSlots.map((s) => ({ time: s, booked: false }))).map((slotObj) => {
                            const isBooked = Boolean(slotObj.booked);
                            const isPicked = !isBooked && bookingTime === slotObj.time;
                            return (
                              <button
                                key={slotObj.time}
                                type="button"
                                disabled={isBooked}
                                title={isBooked ? 'This time is already booked for another patient' : `Book ${slotObj.time}`}
                                onClick={() => !isBooked && setBookingTime(slotObj.time)}
                                style={{
                                  padding: '0.5rem 0.45rem',
                                  borderRadius: 'var(--radius-sm)',
                                  border: isBooked
                                    ? '1px solid #fecdd3'
                                    : isPicked
                                      ? '2px solid var(--primary-600)'
                                      : '1px solid var(--secondary-200)',
                                  background: isBooked ? '#fff1f2' : isPicked ? 'var(--primary-50)' : '#ffffff',
                                  color: isBooked ? '#9f1239' : isPicked ? 'var(--primary-800)' : 'var(--secondary-700)',
                                  fontWeight: isPicked ? 700 : 500,
                                  fontSize: '0.8rem',
                                  cursor: isBooked ? 'not-allowed' : 'pointer',
                                  display: 'flex',
                                  flexDirection: 'column',
                                  alignItems: 'center',
                                  justifyContent: 'center',
                                  gap: '2px',
                                }}
                              >
                                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                                  {isBooked ? <Lock size={11} /> : <Clock size={12} />}
                                  {slotObj.time}
                                </span>
                                {isBooked && (
                                  <span style={{ fontSize: '0.65rem', fontWeight: 700 }}>
                                    Booked
                                  </span>
                                )}
                              </button>
                            );
                          })}
                        </div>
                        {slotDetails.some((s) => s.booked) && (
                          <div style={{ fontSize: '0.72rem', color: '#9f1239', marginTop: '0.4rem' }}>
                            Slots marked <strong>Booked</strong> are already reserved for another patient.
                          </div>
                        )}
                      </>
                    )}
                  </div>

                  {/* Reason for Consultation */}
                  <div className="form-group">
                    <label className="form-label">Reason for Consultation *</label>
                    <input
                      type="text"
                      className="form-input"
                      required
                      placeholder="e.g. Chest pain, Follow-up consultation, Prescription renewal"
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                    />
                  </div>

                  {/* Patient Notes */}
                  <div className="form-group">
                    <label className="form-label">Additional Symptoms / Notes (Optional)</label>
                    <textarea
                      className="form-input"
                      rows={2}
                      placeholder="Describe any relevant symptoms, recent medications, or health concerns..."
                      value={patientNotes}
                      onChange={(e) => setPatientNotes(e.target.value)}
                    />
                  </div>

                  {/* Actions */}
                  <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'flex-end', marginTop: '1.5rem' }}>
                    <Button variant="secondary" onClick={() => setSelectedDoctor(null)} disabled={submitting}>
                      Cancel
                    </Button>
                    <Button
                      type="submit"
                      variant="primary"
                      disabled={submitting || availableSlots.length === 0 || !bookingTime}
                    >
                      {submitting ? 'Confirming Booking...' : 'Confirm & Request Consultation'}
                    </Button>
                  </div>
                </>
              )}
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default DoctorDirectoryPage;
