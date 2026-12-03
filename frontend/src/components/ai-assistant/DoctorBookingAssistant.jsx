import React, { useEffect, useMemo, useState } from 'react';
import { AlertCircle, Calendar, CheckCircle, Clock, Search, Stethoscope } from 'lucide-react';
import { Link } from 'react-router-dom';
import doctorService from '../../services/doctorService';
import appointmentService from '../../services/appointmentService';

const DOCTOR_REQUEST_TERMS = /\b(doctor|physician|specialist|appointment|book|consult|clinician|cardiologist|neurologist|dermatologist|pediatrician|psychiatrist|orthopedic|gynecologist|oncologist)\b/i;
const CONDITION_SEARCH_TERMS = [
  'blood pressure', 'headache', 'migraine', 'diabetes', 'hypertension', 'asthma',
  'sore throat', 'stomach pain', 'abdominal pain', 'fever', 'cough', 'rash',
  'skin problem', 'back pain', 'joint pain', 'anxiety', 'depression', 'heart problem',
  'eye problem', 'allergy', 'arthritis', 'thyroid', 'pregnancy',
];
const URGENT_TERMS = /\b(chest pain|heart attack|shortness of breath|can't breathe|cannot breathe|difficulty breathing|stroke|slurred speech|facial droop|severe bleeding|anaphylaxis|overdose|suicid(?:e|al)|sudden severe headache|worst headache|confusion|fainted|stiff neck|head injury|vision loss|loss of vision|blindness|vomit(?:ing)? blood|blue lips|cyanosis)\b/i;

export function shouldOfferDoctorSearch(message = '') {
  const lowerMessage = message.toLowerCase();
  return !URGENT_TERMS.test(message) && (
    DOCTOR_REQUEST_TERMS.test(message) || CONDITION_SEARCH_TERMS.some((term) => lowerMessage.includes(term))
  );
}

export function doctorSearchTermFromMessage(message = '') {
  const lowerMessage = message.toLowerCase();
  const conditionMatch = CONDITION_SEARCH_TERMS.find((term) => lowerMessage.includes(term));
  if (conditionMatch) return conditionMatch;
  return message
    .replace(/\b(?:can you|could you|please|help me|find me|find|show me|search for|look for|recommend|see|consult|book|schedule|appointment|doctor|physician|specialist|specialists|a|an|the|i|am|have|experiencing|my|for|about|with|what|which|who|should|need|me|to|do|and|want|would|like|is|it)\b/gi, ' ')
    .replace(/[^\p{L}\p{N}\s-]/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 80);
}

function localDateString(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function naiveDateTime(date) {
  const year = date.getUTCFullYear();
  const month = String(date.getUTCMonth() + 1).padStart(2, '0');
  const day = String(date.getUTCDate()).padStart(2, '0');
  const hours = String(date.getUTCHours()).padStart(2, '0');
  const minutes = String(date.getUTCMinutes()).padStart(2, '0');
  const seconds = String(date.getUTCSeconds()).padStart(2, '0');
  return `${year}-${month}-${day}T${hours}:${minutes}:${seconds}`;
}

function initialDateString() {
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  return localDateString(tomorrow);
}

function displayedName(doctor) {
  const name = doctor?.user?.full_name?.trim();
  return name ? (name.startsWith('Dr.') ? name : `Dr. ${name}`) : 'Approved doctor';
}

/** Patient-only discovery and booking UI backed by the existing doctor/appointment APIs. */
export function DoctorBookingAssistant({ requestText }) {
  const initialQuery = useMemo(() => doctorSearchTermFromMessage(requestText), [requestText]);
  const [query, setQuery] = useState(initialQuery);
  const [doctors, setDoctors] = useState([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [isSearching, setIsSearching] = useState(false);
  const [selectedDoctor, setSelectedDoctor] = useState(null);
  const [bookingDate, setBookingDate] = useState(initialDateString);
  const [availableSlots, setAvailableSlots] = useState([]);
  const [slotDetails, setSlotDetails] = useState([]);
  const [slotDuration, setSlotDuration] = useState(30);
  const [selectedSlot, setSelectedSlot] = useState('');
  const [isLoadingSlots, setIsLoadingSlots] = useState(false);
  const [reason, setReason] = useState('');
  const [bookingStage, setBookingStage] = useState('choose');
  const [bookingResult, setBookingResult] = useState(null);
  const [error, setError] = useState('');

  const searchDoctors = async (searchTerm = query) => {
    const term = searchTerm.trim();
    if (term.length < 2) {
      setError('Enter a condition or specialty using at least two characters.');
      setDoctors([]);
      return;
    }
    setIsSearching(true);
    setError('');
    setHasSearched(true);
    setDoctors([]);
    setSelectedDoctor(null);
    setAvailableSlots([]);
    setSelectedSlot('');
    setBookingStage('choose');
    try {
      const results = await doctorService.searchApprovedDoctors(term);
      setDoctors(Array.isArray(results) ? results : []);
    } catch (err) {
      setDoctors([]);
      setError(err.message || 'Doctor search is temporarily unavailable.');
    } finally {
      setIsSearching(false);
    }
  };

  useEffect(() => {
    if (initialQuery.length >= 2) searchDoctors(initialQuery);
    // Search once for the triggering chat request. Further searches are user initiated.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuery]);

  useEffect(() => {
    if (!selectedDoctor || !bookingDate) return undefined;
    let active = true;
    setIsLoadingSlots(true);
    setAvailableSlots([]);
    setSlotDetails([]);
    setSelectedSlot('');
    setError('');
    doctorService.getAvailableSlots(selectedDoctor.id, bookingDate)
      .then((data) => {
        if (!active) return;
        setAvailableSlots(data.available_slots || []);
        setSlotDetails(data.slots || []);
        setSlotDuration(data.slot_duration_minutes || 30);
      })
      .catch((err) => {
        if (!active) return;
        setAvailableSlots([]);
        setSlotDetails([]);
        setError(err.message || 'Live appointment slots could not be loaded.');
      })
      .finally(() => {
        if (active) setIsLoadingSlots(false);
      });
    return () => { active = false; };
  }, [selectedDoctor, bookingDate]);

  const reviewRequest = (event) => {
    event.preventDefault();
    if (!selectedDoctor || !selectedSlot || !reason.trim()) {
      setError('Choose a doctor, a live slot, and enter a reason before reviewing.');
      return;
    }
    setError('');
    setBookingStage('review');
  };

  const confirmRequest = async () => {
    if (!selectedDoctor || !selectedSlot || !reason.trim()) return;
    const [year, month, day] = bookingDate.split('-').map(Number);
    const [hours, minutes] = selectedSlot.split(':').map(Number);
    const localStart = new Date(year, month - 1, day, hours, minutes, 0);
    if (Number.isNaN(localStart.getTime()) || localStart <= new Date()) {
      setError('That time is no longer in the future. Refresh the live slots and choose another time.');
      setBookingStage('choose');
      return;
    }
    // Preserve wall-clock values instead of shifting them by browser UTC offset.
    const start = new Date(Date.UTC(year, month - 1, day, hours, minutes, 0));
    const end = new Date(start.getTime() + slotDuration * 60_000);

    setIsSearching(true);
    setError('');
    try {
      const created = await appointmentService.createAppointment({
        doctor_id: selectedDoctor.id,
        scheduled_start: naiveDateTime(start),
        scheduled_end: naiveDateTime(end),
        reason: reason.trim(),
      });
      setBookingResult(created);
      setBookingStage('submitted');
    } catch (err) {
      setError(err.message || 'The appointment request could not be submitted. Refresh the live slots and try again.');
      if (err.status === 409) {
        doctorService.getAvailableSlots(selectedDoctor.id, bookingDate)
          .then((data) => {
            setAvailableSlots(data.available_slots || []);
            setSlotDetails(data.slots || []);
          })
          .catch(() => {
            setAvailableSlots([]);
            setSlotDetails([]);
          });
        setSelectedSlot('');
        setBookingStage('choose');
      }
    } finally {
      setIsSearching(false);
    }
  };

  return (
    <section
      aria-label="Approved doctor search and appointment request"
      style={{ margin: '0.25rem 0 1rem 2.65rem', padding: '1rem', border: '1px solid var(--secondary-200)', borderRadius: '12px', background: '#ffffff', maxWidth: '680px' }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.35rem', color: 'var(--primary-800)' }}>
        <Stethoscope size={18} />
        <strong>Find approved doctors</strong>
      </div>
      <p style={{ margin: '0 0 0.75rem', color: 'var(--secondary-600)', fontSize: '0.82rem' }}>
        Results are matched against approved doctor specialties and profile text. Availability is checked live for the date you select.
      </p>

      <form onSubmit={(event) => { event.preventDefault(); searchDoctors(); }} style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem' }}>
        <input
          aria-label="Condition or specialty"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          maxLength={80}
          placeholder="Condition or specialty"
          style={{ flex: 1, minWidth: 0, padding: '0.55rem 0.7rem', border: '1px solid var(--secondary-300)', borderRadius: '8px' }}
        />
        <button type="submit" disabled={isSearching} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', padding: '0.55rem 0.8rem', border: 0, borderRadius: '8px', background: 'var(--primary-700)', color: '#fff', cursor: 'pointer' }}>
          <Search size={15} /> Search
        </button>
      </form>

      {error && <div role="alert" style={{ color: '#9f1239', background: '#fff1f2', borderRadius: '8px', padding: '0.6rem', marginBottom: '0.7rem', fontSize: '0.82rem' }}><AlertCircle size={14} style={{ verticalAlign: 'middle', marginRight: '0.35rem' }} />{error}</div>}

      {isSearching && !selectedDoctor && <p role="status">Searching approved doctors…</p>}
      {!isSearching && hasSearched && doctors.length === 0 && !selectedDoctor && !error && (
        <p style={{ fontSize: '0.85rem', color: 'var(--secondary-600)' }}>
          No approved doctors matched that search. Try a specialty or use the <Link to="/doctors">doctor directory</Link>.
        </p>
      )}

      {!selectedDoctor && doctors.length > 0 && (
        <div style={{ display: 'grid', gap: '0.5rem' }}>
          {doctors.map((doctor) => (
            <article key={doctor.id} style={{ padding: '0.75rem', border: '1px solid var(--secondary-200)', borderRadius: '8px' }}>
              <div style={{ fontWeight: 700 }}>{displayedName(doctor)}</div>
              <div style={{ color: 'var(--primary-800)', fontSize: '0.85rem' }}>{doctor.specialization}</div>
              {doctor.experience_years > 0 && <div style={{ fontSize: '0.8rem', color: 'var(--secondary-600)' }}>{doctor.experience_years} years of experience</div>}
              {doctor.hospital_affiliation && <div style={{ fontSize: '0.8rem', color: 'var(--secondary-600)' }}>{doctor.hospital_affiliation}</div>}
              {doctor.bio && <p style={{ margin: '0.35rem 0', fontSize: '0.82rem', color: 'var(--secondary-700)' }}>{doctor.bio.slice(0, 280)}</p>}
              <button type="button" onClick={() => { setSelectedDoctor(doctor); setReason(''); }} style={{ marginTop: '0.4rem', padding: '0.45rem 0.7rem', border: 0, borderRadius: '7px', background: 'var(--primary-50)', color: 'var(--primary-800)', cursor: 'pointer' }}>
                Check live slots
              </button>
            </article>
          ))}
        </div>
      )}

      {selectedDoctor && bookingStage === 'choose' && (
        <div style={{ marginTop: '0.7rem', padding: '0.75rem', background: 'var(--secondary-50)', borderRadius: '8px' }}>
          <strong>{displayedName(selectedDoctor)} · {selectedDoctor.specialization}</strong>
          <label style={{ display: 'block', marginTop: '0.7rem', fontSize: '0.82rem' }}>
            Appointment date
            <input type="date" min={localDateString(new Date())} value={bookingDate} onChange={(event) => { setBookingDate(event.target.value); setBookingStage('choose'); }} style={{ display: 'block', marginTop: '0.25rem', padding: '0.45rem', border: '1px solid var(--secondary-300)', borderRadius: '7px' }} />
          </label>
          <div style={{ marginTop: '0.65rem', fontSize: '0.82rem' }}>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}><Calendar size={14} /> Live available times</span>
            {isLoadingSlots ? <p role="status">Checking current availability…</p> : (slotDetails.length === 0 && availableSlots.length === 0) ? <p>No live slots are available on this date. Try another date.</p> : (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: '0.4rem' }}>
                {(slotDetails.length > 0 ? slotDetails : availableSlots.map((s) => ({ time: s, booked: false }))).map((slotObj) => (
                  <button
                    key={slotObj.time}
                    type="button"
                    disabled={slotObj.booked}
                    title={slotObj.booked ? 'Already booked for another patient' : `Select ${slotObj.time}`}
                    aria-pressed={!slotObj.booked && selectedSlot === slotObj.time}
                    onClick={() => { if (!slotObj.booked) { setSelectedSlot(slotObj.time); setBookingStage('choose'); } }}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '0.25rem',
                      padding: '0.4rem 0.55rem',
                      border: `1px solid ${slotObj.booked ? '#fecdd3' : selectedSlot === slotObj.time ? 'var(--primary-700)' : 'var(--secondary-300)'}`,
                      borderRadius: '7px',
                      background: slotObj.booked ? '#fff1f2' : selectedSlot === slotObj.time ? 'var(--primary-50)' : '#fff',
                      color: slotObj.booked ? '#9f1239' : 'inherit',
                      cursor: slotObj.booked ? 'not-allowed' : 'pointer',
                      opacity: slotObj.booked ? 0.85 : 1,
                    }}
                  >
                    <Clock size={13} />
                    {slotObj.time}
                    {slotObj.booked && <span style={{ fontSize: '0.68rem', fontWeight: 700 }}>(Booked)</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
          <form onSubmit={reviewRequest}>
            <label style={{ display: 'block', marginTop: '0.7rem', fontSize: '0.82rem' }}>
              Reason for appointment
              <input required maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} style={{ display: 'block', width: '100%', boxSizing: 'border-box', marginTop: '0.25rem', padding: '0.5rem', border: '1px solid var(--secondary-300)', borderRadius: '7px' }} />
            </label>
            <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.75rem' }}>
              <button type="button" onClick={() => { setSelectedDoctor(null); setSelectedSlot(''); }} style={{ padding: '0.5rem 0.7rem', border: '1px solid var(--secondary-300)', borderRadius: '7px', background: '#fff', cursor: 'pointer' }}>Back to results</button>
              <button type="submit" disabled={!selectedSlot || isLoadingSlots} style={{ padding: '0.5rem 0.7rem', border: 0, borderRadius: '7px', background: 'var(--primary-700)', color: '#fff', cursor: 'pointer' }}>Review request</button>
            </div>
          </form>
        </div>
      )}

      {bookingStage === 'review' && selectedDoctor && (
        <div role="group" aria-label="Review appointment request" style={{ marginTop: '0.7rem', padding: '0.85rem', border: '1px solid var(--primary-200)', borderRadius: '8px' }}>
          <strong>Review before sending</strong>
          <p style={{ margin: '0.4rem 0', fontSize: '0.84rem' }}>{displayedName(selectedDoctor)} · {selectedDoctor.specialization}<br />{bookingDate} at {selectedSlot} · {slotDuration} minutes<br />Reason: {reason}</p>
          <p style={{ margin: '0.35rem 0 0.65rem', fontSize: '0.8rem', color: 'var(--secondary-600)' }}>This sends an appointment request. It does not mean the doctor has confirmed it.</p>
          <button type="button" onClick={confirmRequest} disabled={isSearching} style={{ padding: '0.55rem 0.8rem', border: 0, borderRadius: '7px', background: 'var(--primary-700)', color: '#fff', cursor: 'pointer' }}>Confirm and send request</button>
          <button type="button" onClick={() => setBookingStage('choose')} style={{ marginLeft: '0.5rem', padding: '0.55rem 0.8rem', border: '1px solid var(--secondary-300)', borderRadius: '7px', background: '#fff', cursor: 'pointer' }}>Edit</button>
        </div>
      )}

      {bookingStage === 'submitted' && bookingResult && (
        <div role="status" style={{ marginTop: '0.7rem', padding: '0.8rem', background: '#ecfdf5', color: '#065f46', borderRadius: '8px', fontSize: '0.85rem' }}>
          <CheckCircle size={16} style={{ verticalAlign: 'middle', marginRight: '0.35rem' }} />
          Appointment request #{bookingResult.id} submitted. Current status: {bookingResult.status}. The doctor must confirm the request.
        </div>
      )}
      <p style={{ margin: '0.7rem 0 0', fontSize: '0.74rem', color: 'var(--secondary-500)' }}>
        Slot availability can change before confirmation. If a request is rejected as unavailable, refresh the slots and choose another time.
      </p>
    </section>
  );
}

export default DoctorBookingAssistant;
