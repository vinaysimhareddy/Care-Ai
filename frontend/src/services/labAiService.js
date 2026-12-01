import api from './api';

/**
 * Dedicated API client for Laboratory Dashboard AI & RAG Assistant.
 */
export const labAiService = {
  async getContextSummary() {
    return await api.get('/lab/ai/context-summary');
  },

  async sendMessage(message, conversationId = null, orderId = null) {
    const payload = {
      message: message.trim(),
    };
    if (conversationId) {
      payload.conversation_id = conversationId;
    }
    if (orderId) {
      payload.order_id = orderId;
    }
    return await api.post('/lab/ai/chat', payload);
  },

  async getConversations(skip = 0, limit = 50) {
    return await api.get(`/lab/ai/conversations?skip=${skip}&limit=${limit}`);
  },

  async getConversation(conversationId) {
    return await api.get(`/lab/ai/conversations/${conversationId}`);
  },

  async deleteConversation(conversationId) {
    return await api.delete(`/lab/ai/conversations/${conversationId}`);
  },
};

export default labAiService;
