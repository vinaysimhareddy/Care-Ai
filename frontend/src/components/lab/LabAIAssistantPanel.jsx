import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Sparkles,
  FlaskConical,
  Send,
  Plus,
  Trash2,
  AlertTriangle,
  RefreshCw,
  BookOpen,
  MessageSquare,
  ShieldAlert,
  Loader2,
} from 'lucide-react';
import Card from '../common/Card';
import Badge from '../common/Badge';
import Button from '../common/Button';
import labAiService from '../../services/labAiService';

const LAB_SUGGESTED_QUESTIONS = [
  'Summarize my assigned lab orders and pending specimen collections',
  'Explain preparation instructions and specimen requirements for Lipid Panel and Hemoglobin A1c',
  'Explain specimen rejection criteria for hemolyzed, clotted, or insufficient samples',
  'Which assigned orders are awaiting verification or have critical panic alerts?',
];

function formatLabAiError(err) {
  if (!err) return 'Laboratory AI assistant encountered an error. Please try again.';
  if (typeof err === 'string') return err;
  if (err.status === 429) {
    return err.message || 'Laboratory AI quota limit reached. Please wait a moment and try again.';
  }
  if (err.status === 504) {
    return err.message || 'Laboratory AI request timed out. Please retry your inquiry.';
  }
  if (err.status === 503) {
    return err.message || 'CareAI Laboratory AI service is temporarily unavailable.';
  }
  if (err.status === 403) {
    return err.message || 'Access denied: Verified Laboratory Technician authorization is required.';
  }
  return err.message || 'Unable to process your laboratory AI inquiry.';
}

export function LabAIAssistantPanel({ orders = [] }) {
  const [summary, setSummary] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [selectedOrderId, setSelectedOrderId] = useState('');
  const [inputText, setInputText] = useState('');

  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [isLoadingThread, setIsLoadingThread] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState(null);
  const [lastFailedPrompt, setLastFailedPrompt] = useState('');

  const messagesEndRef = useRef(null);

  const loadMetadata = useCallback(async () => {
    try {
      setIsLoadingHistory(true);
      const [summaryRes, convsRes] = await Promise.all([
        labAiService.getContextSummary().catch(() => null),
        labAiService.getConversations().catch(() => []),
      ]);
      if (summaryRes) setSummary(summaryRes);
      setConversations(Array.isArray(convsRes) ? convsRes : []);
    } finally {
      setIsLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    loadMetadata();
  }, [loadMetadata]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  const handleSelectConversation = async (convId) => {
    if (convId === activeConversationId) return;
    try {
      setIsLoadingThread(true);
      setError(null);
      setActiveConversationId(convId);
      const thread = await labAiService.getConversation(convId);
      setMessages(
        (thread.messages || []).map((m) => ({
          id: m.id,
          sender: m.sender,
          content: m.content,
          model_name: m.model_name,
          created_at: m.created_at,
          sources: [],
          evidence_sufficient: true,
          catalog_tests_referenced: [],
        }))
      );
    } catch (err) {
      setError(formatLabAiError(err));
    } finally {
      setIsLoadingThread(false);
    }
  };

  const handleNewConversation = () => {
    setActiveConversationId(null);
    setMessages([]);
    setError(null);
    setLastFailedPrompt('');
  };

  const handleDeleteConversation = async (e, convId) => {
    e.stopPropagation();
    try {
      await labAiService.deleteConversation(convId);
      setConversations((prev) => prev.filter((c) => c.id !== convId));
      if (activeConversationId === convId) {
        handleNewConversation();
      }
    } catch (err) {
      setError(formatLabAiError(err));
    }
  };

  const sendInquiry = async (promptText) => {
    const trimmed = (promptText || '').trim();
    if (!trimmed || isSending) return;

    setError(null);
    setLastFailedPrompt(trimmed);
    setInputText('');

    const optimisticUserMsg = {
      id: `tmp-user-${Date.now()}`,
      sender: 'USER',
      content: trimmed,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);
    setIsSending(true);

    try {
      const parsedOrderId = selectedOrderId ? Number(selectedOrderId) : null;
      const res = await labAiService.sendMessage(
        trimmed,
        activeConversationId,
        parsedOrderId
      );

      const assistantMsg = {
        id: `tmp-ai-${Date.now()}`,
        sender: 'ASSISTANT',
        content: res.assistant_response,
        model_name: res.model_name,
        created_at: res.created_at,
        sources: res.sources || [],
        evidence_sufficient: res.evidence_sufficient !== false,
        assigned_orders_count: res.assigned_orders_count,
        catalog_tests_referenced: res.catalog_tests_referenced || [],
      };
      setMessages((prev) => [...prev, assistantMsg]);
      setLastFailedPrompt('');

      if (!activeConversationId && res.conversation_id) {
        setActiveConversationId(res.conversation_id);
        loadMetadata();
      }
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUserMsg.id));
      setError(formatLabAiError(err));
    } finally {
      setIsSending(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendInquiry(inputText);
  };

  return (
    <Card
      className="glass-panel"
      style={{
        padding: '1.5rem',
        border: '1px solid rgba(124, 58, 237, 0.2)',
      }}
    >
      {/* Section Header */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          flexWrap: 'wrap',
          gap: '1rem',
          marginBottom: '1rem',
          paddingBottom: '1rem',
          borderBottom: '1px solid var(--secondary-200)',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <div
              style={{
                background: 'linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%)',
                color: '#ffffff',
                padding: '0.45rem',
                borderRadius: '10px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Sparkles size={18} />
            </div>
            <h3 style={{ fontSize: '1.125rem', fontWeight: 800, margin: 0, color: 'var(--secondary-900)' }}>
              CareAI Laboratory AI & RAG Assistant
            </h3>
            <Badge variant="purple">Gemini + Role-Scoped RAG</Badge>
          </div>
          <p style={{ margin: '0.35rem 0 0', fontSize: '0.8125rem', color: 'var(--secondary-600)' }}>
            Ask about diagnostic test preparation, specimen requirements, workflow protocols, or your assigned lab orders.
          </p>
        </div>

        {/* Live Context Badges & Order Focus Selector */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          {summary && (
            <>
              <Badge variant="blue">{summary.assigned_orders_count} Assigned Orders</Badge>
              <Badge variant="teal">{summary.active_catalog_tests_count} Catalog Tests</Badge>
              <Badge variant="purple">{summary.approved_rag_sources_count} Lab RAG Docs</Badge>
            </>
          )}
          <select
            aria-label="Focus on assigned lab order"
            value={
              Array.isArray(summary?.assigned_order_ids) &&
              summary.assigned_order_ids.includes(Number(selectedOrderId))
                ? selectedOrderId
                : ''
            }
            onChange={(e) => setSelectedOrderId(e.target.value)}
            style={{
              padding: '0.4rem 0.65rem',
              fontSize: '0.8125rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--secondary-200)',
              background: '#ffffff',
              color: 'var(--secondary-800)',
            }}
          >
            <option value="">
              {(summary?.assigned_order_ids?.length || 0) === 0
                ? 'Lab Catalog & SOPs (0 Assigned Orders)'
                : 'All Assigned Orders & Catalog'}
            </option>
            {orders
              .filter(
                (order) =>
                  Array.isArray(summary?.assigned_order_ids) &&
                  summary.assigned_order_ids.includes(order.id)
              )
              .map((order) => (
                <option key={order.id} value={order.id}>
                  Order #{order.id} ({order.status}) — {order.test_names?.slice(0, 2).join(', ')}
                </option>
              ))}
          </select>
        </div>
      </div>

      {/* Main Split Workspace: History Sidebar + Chat Panel */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: '1rem',
          alignItems: 'stretch',
        }}
      >
        {/* Conversation History Sidebar */}
        <div
          style={{
            background: 'var(--bg-main)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--secondary-200)',
            padding: '0.75rem',
            display: 'flex',
            flexDirection: 'column',
            gap: '0.625rem',
            flex: '1 1 220px',
            maxWidth: '260px',
            minWidth: '200px',
            maxHeight: '460px',
          }}
        >
          <Button
            type="button"
            variant="primary"
            size="sm"
            onClick={handleNewConversation}
            style={{
              background: '#7c3aed',
              borderColor: '#7c3aed',
              width: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '0.375rem',
            }}
          >
            <Plus size={14} /> New Lab Inquiry
          </Button>

          <div style={{ fontSize: '0.7rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--secondary-500)', letterSpacing: '0.04em' }}>
            Recent Threads
          </div>

          <div style={{ overflowY: 'auto', flex: 1, display: 'flex', flexDirection: 'column', gap: '0.375rem' }}>
            {isLoadingHistory ? (
              <div style={{ fontSize: '0.75rem', color: 'var(--secondary-500)', padding: '0.5rem' }}>
                Loading threads...
              </div>
            ) : conversations.length === 0 ? (
              <div style={{ fontSize: '0.75rem', color: 'var(--secondary-500)', padding: '0.5rem' }}>
                No saved laboratory inquiries yet.
              </div>
            ) : (
              conversations.map((conv) => {
                const isActive = conv.id === activeConversationId;
                return (
                  <div
                    key={conv.id}
                    role="button"
                    tabIndex={0}
                    onClick={() => handleSelectConversation(conv.id)}
                    onKeyDown={(e) => e.key === 'Enter' && handleSelectConversation(conv.id)}
                    style={{
                      padding: '0.5rem 0.625rem',
                      borderRadius: 'var(--radius-sm)',
                      background: isActive ? '#f3e8ff' : '#ffffff',
                      border: `1px solid ${isActive ? '#c084fc' : 'var(--secondary-200)'}`,
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: '0.375rem',
                    }}
                  >
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div
                        style={{
                          fontSize: '0.75rem',
                          fontWeight: 600,
                          color: isActive ? '#6b21a8' : 'var(--secondary-800)',
                          whiteSpace: 'nowrap',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.25rem',
                        }}
                      >
                        <MessageSquare size={11} /> {conv.title}
                      </div>
                    </div>
                    <button
                      type="button"
                      aria-label={`Delete thread ${conv.title}`}
                      onClick={(e) => handleDeleteConversation(e, conv.id)}
                      style={{
                        background: 'none',
                        border: 'none',
                        color: 'var(--secondary-400)',
                        cursor: 'pointer',
                        padding: '2px',
                        flexShrink: 0,
                      }}
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Chat Area */}
        <div
          style={{
            flex: '999 1 360px',
            minWidth: 0,
            display: 'flex',
            flexDirection: 'column',
            border: '1px solid var(--secondary-200)',
            borderRadius: 'var(--radius-md)',
            background: '#ffffff',
            height: '460px',
            overflow: 'hidden',
          }}
        >
          {/* Messages Viewport */}
          <div style={{ flex: 1, overflowY: 'auto', padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {isLoadingThread ? (
              <div style={{ margin: 'auto', textAlign: 'center', color: 'var(--secondary-500)' }}>
                <Loader2 size={24} className="animate-spin" style={{ margin: '0 auto 0.5rem', color: '#7c3aed' }} />
                <div style={{ fontSize: '0.8125rem' }}>Loading conversation history...</div>
              </div>
            ) : messages.length === 0 && !isSending ? (
              <div style={{ margin: 'auto', maxWidth: '560px', textAlign: 'center', padding: '0.75rem' }}>
                <div
                  style={{
                    width: '48px',
                    height: '48px',
                    borderRadius: '14px',
                    background: 'linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%)',
                    color: '#ffffff',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    marginBottom: '0.75rem',
                  }}
                >
                  <FlaskConical size={24} />
                </div>
                <h4 style={{ margin: '0 0 0.25rem', fontSize: '1rem', fontWeight: 700, color: 'var(--secondary-900)' }}>
                  Laboratory Knowledge & Bench Support
                </h4>
                <p style={{ margin: '0 0 1rem', fontSize: '0.8125rem', color: 'var(--secondary-600)' }}>
                  Select a suggested prompt or ask about test purposes, sample preparation, rejection criteria, or assigned orders.
                </p>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.5rem', textAlign: 'left' }}>
                  {LAB_SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => sendInquiry(q)}
                      style={{
                        padding: '0.625rem 0.75rem',
                        borderRadius: 'var(--radius-md)',
                        border: '1px solid var(--secondary-200)',
                        background: 'var(--bg-main)',
                        color: 'var(--secondary-800)',
                        fontSize: '0.78rem',
                        fontWeight: 500,
                        textAlign: 'left',
                        cursor: 'pointer',
                        lineHeight: 1.4,
                      }}
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => {
                const isUser = msg.sender === 'USER';
                return (
                  <div
                    key={msg.id}
                    style={{
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: isUser ? 'flex-end' : 'flex-start',
                      gap: '0.35rem',
                    }}
                  >
                    <div
                      style={{
                        maxWidth: '86%',
                        padding: '0.75rem 1rem',
                        borderRadius: isUser ? '14px 14px 2px 14px' : '14px 14px 14px 2px',
                        background: isUser ? '#7c3aed' : 'var(--bg-main)',
                        color: isUser ? '#ffffff' : 'var(--secondary-900)',
                        border: isUser ? 'none' : '1px solid var(--secondary-200)',
                        fontSize: '0.84rem',
                        lineHeight: 1.55,
                        whiteSpace: 'pre-wrap',
                      }}
                    >
                      {msg.content}
                    </div>

                    {!isUser && msg.evidence_sufficient === false && (
                      <div
                        style={{
                          maxWidth: '86%',
                          background: '#fffbeb',
                          border: '1px solid #fde68a',
                          color: '#92400e',
                          padding: '0.45rem 0.75rem',
                          borderRadius: 'var(--radius-sm)',
                          fontSize: '0.75rem',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.375rem',
                        }}
                      >
                        <AlertTriangle size={13} /> Insufficient retrieved laboratory evidence for a complete answer.
                      </div>
                    )}

                    {!isUser && ((msg.sources && msg.sources.length > 0) || (msg.catalog_tests_referenced && msg.catalog_tests_referenced.length > 0)) && (
                      <div
                        style={{
                          maxWidth: '86%',
                          background: '#f5f3ff',
                          border: '1px solid #ddd6fe',
                          borderRadius: 'var(--radius-sm)',
                          padding: '0.5rem 0.75rem',
                          fontSize: '0.75rem',
                          color: '#4c1d95',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '0.25rem',
                        }}
                      >
                        <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                          <BookOpen size={12} /> Evidence & Catalog References
                        </div>
                        {msg.catalog_tests_referenced?.length > 0 && (
                          <div style={{ display: 'flex', gap: '0.25rem', flexWrap: 'wrap', alignItems: 'center' }}>
                            <span>Catalog:</span>
                            {msg.catalog_tests_referenced.map((code) => (
                              <Badge key={code} variant="purple">{code}</Badge>
                            ))}
                          </div>
                        )}
                        {msg.sources?.map((src) => (
                          <div key={`${src.source_token}-${src.source_key}`}>
                            <strong>[{src.source_token}]</strong> {src.title}
                            {src.section ? ` — ${src.section}` : ''} ({src.citation})
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })
            )}

            {isSending && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.8125rem', color: '#7c3aed', padding: '0.25rem 0.5rem' }}>
                <Loader2 size={16} className="animate-spin" />
                <span>Retrieving authorized laboratory evidence and generating guidance...</span>
              </div>
            )}

            {error && (
              <div
                role="alert"
                style={{
                  background: '#fff1f2',
                  border: '1px solid #fecdd3',
                  color: '#9f1239',
                  padding: '0.65rem 0.85rem',
                  borderRadius: 'var(--radius-md)',
                  fontSize: '0.8125rem',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '0.75rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                  <AlertTriangle size={15} />
                  <span>{error}</span>
                </div>
                {lastFailedPrompt && (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => sendInquiry(lastFailedPrompt)}
                    style={{ borderColor: '#fda4af', color: '#be123c', background: '#ffffff' }}
                  >
                    <RefreshCw size={12} style={{ marginRight: '0.25rem' }} /> Retry
                  </Button>
                )}
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input Bar */}
          <form
            onSubmit={handleSubmit}
            style={{
              borderTop: '1px solid var(--secondary-200)',
              padding: '0.75rem',
              display: 'flex',
              gap: '0.5rem',
              background: 'var(--bg-main)',
            }}
          >
            <input
              type="text"
              aria-label="Ask Laboratory AI Assistant"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              disabled={isSending}
              placeholder="Ask about test prep, specimen requirements, reference ranges, or assigned orders..."
              maxLength={4000}
              style={{
                flex: 1,
                padding: '0.55rem 0.85rem',
                fontSize: '0.84rem',
                border: '1px solid var(--secondary-300)',
                borderRadius: 'var(--radius-md)',
                background: '#ffffff',
                outline: 'none',
              }}
            />
            <Button
              type="submit"
              variant="primary"
              disabled={isSending || !inputText.trim()}
              style={{
                background: '#7c3aed',
                borderColor: '#7c3aed',
                display: 'flex',
                alignItems: 'center',
                gap: '0.375rem',
              }}
            >
              <Send size={14} /> Send
            </Button>
          </form>
        </div>
      </div>

      {/* Safety Boundary Footer */}
      <div
        style={{
          marginTop: '0.75rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.45rem',
          fontSize: '0.75rem',
          color: 'var(--secondary-500)',
        }}
      >
        <ShieldAlert size={14} color="#7c3aed" />
        <span>
          Workflow & educational support only. AI cannot diagnose patients, fabricate test results, or approve/modify/release laboratory reports.
        </span>
      </div>
    </Card>
  );
}

export default LabAIAssistantPanel;
