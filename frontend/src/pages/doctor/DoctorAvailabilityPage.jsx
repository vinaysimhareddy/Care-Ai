import React, { useState, useEffect } from 'react';
import {
  Calendar,
  Clock,
  Plus,
  Trash2,
  CheckCircle,
  AlertCircle,
  CalendarOff,
  Sun,
  Shield,
  Edit2,
  Sliders,
} from 'lucide-react';
import Card from '../../components/common/Card';
import Button from '../../components/common/Button';
import Badge from '../../components/common/Badge';
import doctorService from '../../services/doctorService';
import { formatDate } from '../../utils/formatters';

const DAYS = [
  { id: 0, name: 'Monday' },
  { id: 1, name: 'Tuesday' },
  { id: 2, name: 'Wednesday' },
  { id: 3, name: 'Thursday' },
  { id: 4, name: 'Friday' },
  { id: 5, name: 'Saturday' },
  { id: 6, name: 'Sunday' },
];

function toLocalDateStr(dateObj) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function DoctorAvailabilityPage() {
  const [availabilities, setAvailabilities] = useState([]);
  const [unavailableDates, setUnavailableDates] = useState([]);
  const [calendarDays, setCalendarDays] = useState([]);
  const [selectedCalDate, setSelectedCalDate] = useState('');
  const [loading, setLoading] = useState(true);
  const [actionMessage, setActionMessage] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  // New Availability Form
  const [showAddModal, setShowAddModal] = useState(false);
  const [dayOfWeek, setDayOfWeek] = useState(0);
  const [startTime, setStartTime] = useState('09:00');
  const [endTime, setEndTime] = useState('17:00');
  const [slotDuration, setSlotDuration] = useState(30);
  const [isActive, setIsActive] = useState(true);
  const [submittingAvail, setSubmittingAvail] = useState(false);

  // New Unavailable Date Form
  const [newLeaveDate, setNewLeaveDate] = useState('');
  const [newLeaveReason, setNewLeaveReason] = useState('');
  const [submittingLeave, setSubmittingLeave] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const todayStr = toLocalDateStr(new Date());
      const [availData, leaveData, calData] = await Promise.all([
        doctorService.getMyAvailability().catch(() => []),
        doctorService.getMyUnavailableDates().catch(() => []),
        doctorService.getMyAvailabilityCalendar(todayStr, 28).catch(() => null),
      ]);
      setAvailabilities(availData || []);
      setUnavailableDates(leaveData || []);
      const daysList = calData?.calendar_days || [];
      setCalendarDays(daysList);
      setSelectedCalDate((prev) => {
        if (prev && daysList.some((d) => d.date === prev)) return prev;
        const firstWorking = daysList.find((d) => d.is_working_day);
        return firstWorking ? firstWorking.date : (daysList[0]?.date || '');
      });
    } catch (err) {
      console.error('Failed to load doctor schedule:', err);
      setErrorMessage('Failed to load schedule data.');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateAvailability = async (e) => {
    e.preventDefault();
    try {
      setSubmittingAvail(true);
      setErrorMessage(null);
      setActionMessage(null);

      const payload = {
        day_of_week: Number(dayOfWeek),
        start_time: startTime.length === 5 ? `${startTime}:00` : startTime,
        end_time: endTime.length === 5 ? `${endTime}:00` : endTime,
        slot_duration_minutes: Number(slotDuration),
        is_active: isActive,
      };

      await doctorService.createAvailability(payload);
      setActionMessage('Availability schedule rule successfully added!');
      setShowAddModal(false);
      loadData();
    } catch (err) {
      console.error('Failed to add availability:', err);
      setErrorMessage(err.message || 'Failed to add availability schedule.');
    } finally {
      setSubmittingAvail(false);
    }
  };

  const handleDeleteAvailability = async (id) => {
    if (!window.confirm('Are you sure you want to remove this working schedule?')) return;
    try {
      await doctorService.deleteAvailability(id);
      setActionMessage('Working schedule removed.');
      loadData();
    } catch (err) {
      console.error('Failed to delete availability:', err);
      setErrorMessage(err.message || 'Failed to remove schedule.');
    }
  };

  const handleAddUnavailableDate = async (e) => {
    e.preventDefault();
    if (!newLeaveDate) return;
    try {
      setSubmittingLeave(true);
      setErrorMessage(null);
      setActionMessage(null);

      await doctorService.addUnavailableDate({
        unavailable_date: newLeaveDate,
        reason: newLeaveReason.trim() || 'Personal absence / Leave',
      });

      setActionMessage(`Marked ${newLeaveDate} as unavailable.`);
      setNewLeaveDate('');
      setNewLeaveReason('');
      loadData();
    } catch (err) {
      console.error('Failed to add unavailable date:', err);
      setErrorMessage(err.message || 'Failed to record absence date.');
    } finally {
      setSubmittingLeave(false);
    }
  };

  const handleDeleteUnavailableDate = async (id) => {
    try {
      await doctorService.deleteUnavailableDate(id);
      setActionMessage('Unblocked calendar date.');
      loadData();
    } catch (err) {
      console.error('Failed to remove unavailable date:', err);
      setErrorMessage(err.message || 'Failed to remove leave date.');
    }
  };

  // Group availability by day of week
  const availabilitiesByDay = DAYS.map((day) => ({
    ...day,
    schedules: availabilities.filter((a) => a.day_of_week === day.id),
  }));

  const activeCalendarDay = calendarDays.find((d) => d.date === selectedCalDate) || null;

  const handleQuickBlockDate = async (dateStr) => {
    try {
      setErrorMessage(null);
      setActionMessage(null);
      await doctorService.addUnavailableDate({
        unavailable_date: dateStr,
        reason: 'Blocked via schedule calendar',
      });
      setActionMessage(`Blocked ${dateStr} on your calendar.`);
      loadData();
    } catch (err) {
      setErrorMessage(err.message || 'Failed to block calendar date.');
    }
  };

  return (
    <div className="animate-fade-in" style={{ maxWidth: '1080px', margin: '0 auto', paddingBottom: '3rem' }}>
      {/* Header */}
      <div style={{ marginBottom: '2rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', marginBottom: '0.25rem' }}>
          <Calendar size={28} color="var(--primary-700)" />
          <h1 style={{ fontSize: '1.875rem', fontWeight: 800 }}>Schedule & Availability Management</h1>
        </div>
        <p style={{ color: 'var(--secondary-500)', fontSize: '0.9375rem' }}>
          Configure your weekly consultation working hours, appointment slot durations, and planned leaves. Patient bookings are dynamically validated against these schedules.
        </p>
      </div>

      {actionMessage && (
        <div
          style={{
            background: '#dcfce7',
            border: '1px solid #bbf7d0',
            color: '#15803d',
            padding: '0.875rem 1.25rem',
            borderRadius: 'var(--radius-md)',
            marginBottom: '1.5rem',
            fontSize: '0.875rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
          }}
        >
          <CheckCircle size={18} />
          <span>{actionMessage}</span>
        </div>
      )}

      {errorMessage && (
        <div
          style={{
            background: '#fff1f2',
            border: '1px solid #fecdd3',
            color: '#9f1239',
            padding: '0.875rem 1.25rem',
            borderRadius: 'var(--radius-md)',
            marginBottom: '1.5rem',
            fontSize: '0.875rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
          }}
        >
          <AlertCircle size={18} />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Two Column Layout: Weekly Schedule & Unavailable Dates */}
      <div className="grid grid-cols-3 gap-6">
        {/* Left 2 Cols: Weekly Working Hours */}
        <div style={{ gridColumn: 'span 2', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          <Card
            title="Weekly Consultation Schedule"
            subtitle="Recurring weekly consultation hours and appointment durations"
            headerAction={
              <Button
                variant="primary"
                icon={Plus}
                style={{ padding: '0.4rem 0.875rem', fontSize: '0.8125rem' }}
                onClick={() => setShowAddModal(true)}
              >
                Add Schedule Window
              </Button>
            }
          >
            {loading ? (
              <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--secondary-500)' }}>
                Loading working hours...
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
                {availabilitiesByDay.map((day) => (
                  <div
                    key={day.id}
                    style={{
                      background: day.schedules.length > 0 ? '#ffffff' : '#f8fafc',
                      border: '1px solid var(--secondary-200)',
                      borderRadius: 'var(--radius-md)',
                      padding: '0.875rem 1rem',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      flexWrap: 'wrap',
                      gap: '0.75rem',
                    }}
                  >
                    <div style={{ minWidth: '120px' }}>
                      <strong style={{ fontSize: '0.9375rem', color: day.schedules.length > 0 ? 'var(--secondary-900)' : 'var(--secondary-500)' }}>
                        {day.name}
                      </strong>
                      <div style={{ fontSize: '0.75rem', color: 'var(--secondary-400)' }}>
                        {day.schedules.length > 0 ? `${day.schedules.length} active window(s)` : 'Off / No consultations'}
                      </div>
                    </div>

                    <div style={{ flex: 1, display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                      {day.schedules.length > 0 ? (
                        day.schedules.map((sched) => (
                          <div
                            key={sched.id}
                            style={{
                              background: 'var(--primary-50)',
                              border: '1px solid var(--primary-200)',
                              color: 'var(--primary-900)',
                              padding: '0.4rem 0.75rem',
                              borderRadius: '8px',
                              fontSize: '0.8125rem',
                              display: 'flex',
                              alignItems: 'center',
                              gap: '0.5rem',
                            }}
                          >
                            <Clock size={14} color="var(--primary-700)" />
                            <span>
                              <strong>{sched.start_time.substring(0, 5)} - {sched.end_time.substring(0, 5)}</strong>
                              <span style={{ fontSize: '0.6875rem', color: 'var(--primary-600)', marginLeft: '4px' }}>
                                ({sched.slot_duration_minutes}m slots)
                              </span>
                            </span>
                            <button
                              type="button"
                              onClick={() => handleDeleteAvailability(sched.id)}
                              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--accent-rose)', padding: 0 }}
                              title="Delete window"
                            >
                              <Trash2 size={13} />
                            </button>
                          </div>
                        ))
                      ) : (
                        <span style={{ fontSize: '0.8125rem', color: 'var(--secondary-400)', fontStyle: 'italic' }}>
                          No hours scheduled
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* 28-Day Calendar Schedule Preview */}
          <Card
            title="Upcoming Consultation Calendar (Next 28 Days)"
            subtitle="Exact calendar dates showing your available timings, blocked leaves, and booked patient slots"
          >
            {calendarDays.length === 0 ? (
              <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--secondary-500)', fontSize: '0.875rem' }}>
                Add weekly consultation hours above to populate your calendar dates.
              </div>
            ) : (
              <>
                <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', marginBottom: '0.875rem', fontSize: '0.75rem' }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', color: '#0f766e', fontWeight: 600 }}>
                    <span style={{ width: '10px', height: '10px', borderRadius: '3px', background: '#ccfbf1', border: '1px solid #14b8a6' }} /> Available
                  </span>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', color: '#1d4ed8', fontWeight: 600 }}>
                    <span style={{ width: '10px', height: '10px', borderRadius: '3px', background: '#dbeafe', border: '1px solid #3b82f6' }} /> Has Bookings
                  </span>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', color: '#9f1239', fontWeight: 600 }}>
                    <span style={{ width: '10px', height: '10px', borderRadius: '3px', background: '#ffe4e6', border: '1px solid #f43f5e' }} /> Blocked / Leave
                  </span>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', color: 'var(--secondary-500)', fontWeight: 600 }}>
                    <span style={{ width: '10px', height: '10px', borderRadius: '3px', background: '#f1f5f9', border: '1px solid #cbd5e1' }} /> Off Day
                  </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(120px, 1fr))', gap: '0.5rem', marginBottom: '1rem' }}>
                  {calendarDays.map((day) => {
                    const isSelected = day.date === selectedCalDate;
                    const dateObj = new Date(`${day.date}T00:00:00`);
                    const dateLabel = dateObj.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
                    const shortDay = day.day_name.slice(0, 3);

                    let bg = '#f8fafc';
                    let borderColor = 'var(--secondary-200)';
                    let textColor = 'var(--secondary-500)';
                    if (day.is_unavailable_date) {
                      bg = '#fff1f2';
                      borderColor = '#fecdd3';
                      textColor = '#9f1239';
                    } else if (day.is_working_day) {
                      bg = day.booked_count > 0 ? '#eff6ff' : '#f0fdfa';
                      borderColor = day.booked_count > 0 ? '#93c5fd' : '#5eead4';
                      textColor = day.booked_count > 0 ? '#1e40af' : '#115e59';
                    }

                    return (
                      <button
                        key={day.date}
                        type="button"
                        onClick={() => setSelectedCalDate(day.date)}
                        style={{
                          textAlign: 'left',
                          padding: '0.55rem 0.65rem',
                          borderRadius: '8px',
                          background: bg,
                          border: isSelected ? '2px solid var(--primary-700)' : `1px solid ${borderColor}`,
                          color: textColor,
                          cursor: 'pointer',
                          boxShadow: isSelected ? '0 0 0 2px rgba(13, 148, 136, 0.15)' : 'none',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontWeight: 700, fontSize: '0.8125rem' }}>
                          <span>{dateLabel}</span>
                          <span style={{ fontSize: '0.7rem', opacity: 0.85 }}>{shortDay}</span>
                        </div>
                        <div style={{ fontSize: '0.6875rem', marginTop: '0.2rem', fontWeight: 600 }}>
                          {day.is_unavailable_date
                            ? 'Leave / Blocked'
                            : day.is_working_day
                              ? `${day.available_count} open${day.booked_count > 0 ? ` • ${day.booked_count} booked` : ''}`
                              : 'Off'}
                        </div>
                        {day.windows?.length > 0 && !day.is_unavailable_date && (
                          <div style={{ fontSize: '0.625rem', opacity: 0.85, marginTop: '2px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                            {day.windows.map((w) => w.replace(/\s*\(\d+m\)/, '')).join(', ')}
                          </div>
                        )}
                      </button>
                    );
                  })}
                </div>

                {activeCalendarDay && (
                  <div style={{ background: '#f8fafc', border: '1px solid var(--secondary-200)', borderRadius: 'var(--radius-md)', padding: '1rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.65rem' }}>
                      <div>
                        <strong style={{ fontSize: '0.9375rem', color: 'var(--secondary-900)' }}>
                          {activeCalendarDay.day_name}, {formatDate(`${activeCalendarDay.date}T00:00:00`)}
                        </strong>
                        <div style={{ fontSize: '0.75rem', color: 'var(--secondary-600)' }}>
                          {activeCalendarDay.is_unavailable_date
                            ? `Blocked: ${activeCalendarDay.unavailable_reason || 'Unavailable'}`
                            : activeCalendarDay.windows?.length > 0
                              ? `Consultation Windows: ${activeCalendarDay.windows.join(' | ')}`
                              : 'No consultation schedule configured for this weekday.'}
                        </div>
                      </div>
                      {activeCalendarDay.is_working_day && !activeCalendarDay.is_unavailable_date && (
                        <Button
                          type="button"
                          variant="outline"
                          style={{ padding: '0.35rem 0.7rem', fontSize: '0.75rem', borderColor: '#fda4af', color: '#be123c' }}
                          onClick={() => handleQuickBlockDate(activeCalendarDay.date)}
                        >
                          Block This Date
                        </Button>
                      )}
                    </div>

                    {activeCalendarDay.slots?.length > 0 && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                        {activeCalendarDay.slots.map((slot) => (
                          <span
                            key={slot.time}
                            style={{
                              padding: '0.3rem 0.55rem',
                              borderRadius: '6px',
                              fontSize: '0.75rem',
                              fontWeight: 600,
                              background: slot.booked ? '#ffe4e6' : '#ffffff',
                              border: `1px solid ${slot.booked ? '#fda4af' : 'var(--primary-300)'}`,
                              color: slot.booked ? '#9f1239' : 'var(--primary-800)',
                            }}
                          >
                            {slot.time}–{slot.end_time} {slot.booked ? '(Booked)' : '(Open)'}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </>
            )}
          </Card>
        </div>

        {/* Right 1 Col: Time-Off & Unavailable Dates */}
        <div>
          <Card
            title="Time-Off & Leaves"
            subtitle="Block dates when you are unavailable"
          >
            {/* Add Unavailable Date Form */}
            <form onSubmit={handleAddUnavailableDate} style={{ marginBottom: '1.25rem' }}>
              <div className="form-group">
                <label className="form-label" style={{ fontSize: '0.75rem' }}>Select Date to Block *</label>
                <input
                  type="date"
                  className="form-input"
                  required
                  min={new Date().toISOString().split('T')[0]}
                  value={newLeaveDate}
                  onChange={(e) => setNewLeaveDate(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label" style={{ fontSize: '0.75rem' }}>Reason (Optional)</label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="e.g. Medical Conference, Annual Leave"
                  value={newLeaveReason}
                  onChange={(e) => setNewLeaveReason(e.target.value)}
                />
              </div>

              <Button
                type="submit"
                variant="secondary"
                icon={CalendarOff}
                disabled={submittingLeave || !newLeaveDate}
                style={{ width: '100%', fontSize: '0.8125rem' }}
              >
                {submittingLeave ? 'Blocking Date...' : 'Block Date from Booking'}
              </Button>
            </form>

            {/* List of Blocked Dates */}
            <div style={{ borderTop: '1px solid var(--secondary-200)', paddingTop: '1rem' }}>
              <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--secondary-500)', textTransform: 'uppercase', marginBottom: '0.5rem' }}>
                Upcoming Blocked Dates ({unavailableDates.length})
              </div>

              {unavailableDates.length === 0 ? (
                <p style={{ fontSize: '0.8125rem', color: 'var(--secondary-400)', fontStyle: 'italic', margin: 0 }}>
                  No planned absences.
                </p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', maxHeight: '280px', overflowY: 'auto' }}>
                  {unavailableDates.map((leave) => (
                    <div
                      key={leave.id}
                      style={{
                        background: '#fff1f2',
                        border: '1px solid #fecdd3',
                        borderRadius: '6px',
                        padding: '0.5rem 0.75rem',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        fontSize: '0.8125rem',
                      }}
                    >
                      <div>
                        <strong style={{ color: '#9f1239' }}>{formatDate(leave.unavailable_date)}</strong>
                        <div style={{ fontSize: '0.6875rem', color: '#881337' }}>{leave.reason || 'Unavailable'}</div>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteUnavailableDate(leave.id)}
                        style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--accent-rose)', padding: '2px' }}
                        title="Unblock date"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>

      {/* Add Availability Modal */}
      {showAddModal && (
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
              maxWidth: '480px',
              width: '100%',
              boxShadow: 'var(--shadow-xl)',
              overflow: 'hidden',
              padding: '1.5rem',
            }}
          >
            <h3 style={{ fontSize: '1.125rem', fontWeight: 800, marginBottom: '0.25rem' }}>
              Add Weekly Availability Window
            </h3>
            <p style={{ fontSize: '0.8125rem', color: 'var(--secondary-500)', marginBottom: '1.25rem' }}>
              Set working hours and appointment slot duration for a day of the week.
            </p>

            <form onSubmit={handleCreateAvailability}>
              <div className="form-group">
                <label className="form-label">Day of Week *</label>
                <select
                  className="form-input"
                  value={dayOfWeek}
                  onChange={(e) => setDayOfWeek(Number(e.target.value))}
                >
                  {DAYS.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3" style={{ marginBottom: '1rem' }}>
                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label className="form-label">Start Time *</label>
                  <input
                    type="time"
                    className="form-input"
                    required
                    value={startTime}
                    onChange={(e) => setStartTime(e.target.value)}
                  />
                </div>

                <div className="form-group" style={{ marginBottom: 0 }}>
                  <label className="form-label">End Time *</label>
                  <input
                    type="time"
                    className="form-input"
                    required
                    value={endTime}
                    onChange={(e) => setEndTime(e.target.value)}
                  />
                </div>
              </div>

              <div className="form-group">
                <label className="form-label">Consultation Slot Duration</label>
                <select
                  className="form-input"
                  value={slotDuration}
                  onChange={(e) => setSlotDuration(Number(e.target.value))}
                >
                  <option value={15}>15 minutes</option>
                  <option value={20}>20 minutes</option>
                  <option value={30}>30 minutes (Standard)</option>
                  <option value={45}>45 minutes</option>
                  <option value={60}>60 minutes (Comprehensive)</option>
                </select>
              </div>

              <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'flex-end', marginTop: '1.5rem' }}>
                <Button variant="secondary" onClick={() => setShowAddModal(false)} disabled={submittingAvail}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" disabled={submittingAvail}>
                  {submittingAvail ? 'Saving Window...' : 'Save Availability'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default DoctorAvailabilityPage;
