import api from './api';

export const doctorService = {
  /**
   * Public discovery of approved doctors.
   */
  async getDirectory(specialization) {
    const params = specialization ? `?specialization=${encodeURIComponent(specialization)}` : '';
    return await api.get(`/doctors/directory${params}`);
  },

  /** Search approved doctor specialty and profile expertise text. */
  async searchApprovedDoctors(query) {
    return await api.get(`/doctors/directory?q=${encodeURIComponent(query)}`);
  },

  /**
   * Dynamically calculate available appointment slots for a doctor on a specific date.
   */
  async getAvailableSlots(doctorId, dateStr) {
    return await api.get(`/doctors/${doctorId}/available-slots?date=${dateStr}`);
  },

  /**
   * Fetch multi-day calendar availability, leaves, and open/booked slots for a doctor.
   */
  async getAvailabilityCalendar(doctorId, startDate = null, days = 28) {
    const params = new URLSearchParams({ days: String(days) });
    if (startDate) params.set('start_date', startDate);
    return await api.get(`/doctors/${doctorId}/availability-calendar?${params.toString()}`);
  },

  /**
   * Retrieve authenticated doctor's multi-day calendar schedule.
   */
  async getMyAvailabilityCalendar(startDate = null, days = 28) {
    const params = new URLSearchParams({ days: String(days) });
    if (startDate) params.set('start_date', startDate);
    return await api.get(`/doctors/availability/my-calendar?${params.toString()}`);
  },

  /**
   * Retrieve authenticated doctor's profile.
   */
  async getMyProfile() {
    return await api.get('/doctors/me/profile');
  },

  /**
   * Update doctor's profile.
   */
  async updateMyProfile(data) {
    return await api.put('/doctors/me/profile', data);
  },

  /**
   * Retrieve doctor's weekly availability schedule rules.
   */
  async getMyAvailability() {
    return await api.get('/doctors/availability/my');
  },

  /**
   * Create a new weekly availability schedule window.
   */
  async createAvailability(data) {
    return await api.post('/doctors/availability', data);
  },

  /**
   * Update an existing availability schedule rule.
   */
  async updateAvailability(availabilityId, data) {
    return await api.put(`/doctors/availability/${availabilityId}`, data);
  },

  /**
   * Delete an availability schedule rule.
   */
  async deleteAvailability(availabilityId) {
    return await api.delete(`/doctors/availability/${availabilityId}`);
  },

  /**
   * Retrieve doctor's recorded unavailable / leave dates.
   */
  async getMyUnavailableDates() {
    return await api.get('/doctors/unavailable-dates/my');
  },

  /**
   * Add a new unavailable / absence date.
   */
  async addUnavailableDate(data) {
    return await api.post('/doctors/unavailable-dates', data);
  },

  /**
   * Remove an unavailable / absence date entry.
   */
  async deleteUnavailableDate(unavailableId) {
    return await api.delete(`/doctors/unavailable-dates/${unavailableId}`);
  },

  /**
   * Retrieve list of doctor applications pending administrative review (Admin).
   */
  async getPendingDoctors(skip = 0, limit = 50) {
    return await api.get(`/admin/pending-doctors?skip=${skip}&limit=${limit}`);
  },

  /**
   * Update doctor application approval status (Admin).
   */
  async reviewDoctor(doctorId, approvalData) {
    return await api.put(`/admin/doctors/${doctorId}/approval`, approvalData);
  },
};

export default doctorService;

