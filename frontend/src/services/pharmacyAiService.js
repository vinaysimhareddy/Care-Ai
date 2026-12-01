import api from './api';

/**
 * Dedicated API client for Pharmacy Inventory & AI/RAG Assistant.
 */
export const pharmacyAiService = {
  async getInventory(params = {}) {
    const query = new URLSearchParams();
    if (params.search) query.append('search', params.search);
    if (params.low_stock_only) query.append('low_stock_only', 'true');
    if (params.skip !== undefined) query.append('skip', params.skip);
    if (params.limit !== undefined) query.append('limit', params.limit);
    const qs = query.toString();
    return await api.get(`/pharmacy/inventory${qs ? `?${qs}` : ''}`);
  },

  async getContextSummary() {
    return await api.get('/pharmacy/ai/context-summary');
  },

  async sendMessage(message, conversationId = null, prescriptionId = null) {
    const payload = {
      message: message.trim(),
    };
    if (conversationId) {
      payload.conversation_id = conversationId;
    }
    if (prescriptionId) {
      payload.prescription_id = prescriptionId;
    }
    return await api.post('/pharmacy/ai/chat', payload);
  },

  async getConversations(skip = 0, limit = 50) {
    return await api.get(`/pharmacy/ai/conversations?skip=${skip}&limit=${limit}`);
  },

  async getConversation(conversationId) {
    return await api.get(`/pharmacy/ai/conversations/${conversationId}`);
  },

  async deleteConversation(conversationId) {
    return await api.delete(`/pharmacy/ai/conversations/${conversationId}`);
  },
};

export default pharmacyAiService;
