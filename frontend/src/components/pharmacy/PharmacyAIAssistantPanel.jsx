import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Sparkles,
  Pill,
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
import pharmacyAiService from '../../services/pharmacyAiService';

const PHARMACY_SUGGESTED_QUESTIONS = [
  'Summarize my assigned prescriptions and highlight any safety alerts',
  'Check current medicine inventory stock levels and low-stock items',
  'Explain storage instructions, precautions, and prescription requirements for Lisinopril',
  'Explain common drug interactions and dispensing checks for Warfarin',
];

function formatPharmacyAiError(err) {
  if (!err) return 'Pharmacy AI assistant encountered an error. Please try again.';
  if (typeof err === 'string') return err;
  if (err.status === 429) {
    return err.message || 'Pharmacy AI quota limit reached. Please wait a moment and try again.';
  }
  if (err.status === 504) {
    return err.message || 'Pharmacy AI request timed out. Please retry your inquiry.';
  }
  if (err.status === 503) {
    return err.message || 'CareAI Pharmacy AI service is temporarily unavailable.';
  }
  if (err.status === 403) {
    return err.message || 'Access denied: Verified Pharmacy Staff authorization is required.';
  }
  return err.message || 'Unable to process your pharmacy AI inquiry.';
}

export function PharmacyAIAssistantPanel({ prescriptions = [] }) {
  const [summary, setSummary] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [selectedPrescriptionId, setSelectedPrescriptionId] = useState('');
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
        pharmacyAiService.getContextSummary().catch(() => null),
        pharmacyAiService.getConversations().catch(() => []),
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
      const thread = await pharmacyAiService.getConversation(convId);
      setMessages(
        (thread.messages || []).map((m) => ({
          id: m.id,
          sender: m.sender,
          content: m.content,
          model_name: m.model_name,
          created_at: m.created_at,
          sources: [],
          evidence_sufficient: true,
          inventory_items_referenced: [],
        }))
      );
    } catch (err) {
      setError(formatPharmacyAiError(err));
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
      await pharmacyAiService.deleteConversation(convId);
      setConversations((prev) => prev.filter((c) => c.id !== convId));
      if (activeConversationId === convId) {
        handleNewConversation();
      }
    } catch (err) {
      setError(formatPharmacyAiError(err));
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
      const parsedRxId = selectedPrescriptionId ? Number(selectedPrescriptionId) : null;
      const res = await pharmacyAiService.sendMessage(
        trimmed,
        activeConversationId,
        parsedRxId
      );

      const assistantMsg = {
        id: `tmp-ai-${Date.now()}`,
        sender: 'ASSISTANT',
        content: res.assistant_response,
        model_name: res.model_name,
        created_at: res.created_at,
        sources: res.sources || [],
        evidence_sufficient: res.evidence_sufficient !== false,
        assigned_prescriptions_count: res.assigned_prescriptions_count,
        inventory_items_referenced: res.inventory_items_referenced || [],
      };
      setMessages((prev) => [...prev, assistantMsg]);
      setLastFailedPrompt('');

      if (!activeConversationId && res.conversation_id) {
        setActiveConversationId(res.conversation_id);
        loadMetadata();
      }
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUserMsg.id));
      setError(formatPharmacyAiError(err));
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
        border: '1px solid rgba(13, 148, 136, 0.25)',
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
                background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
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
              CareAI Pharmacy AI & RAG Assistant
            </h3>
            <Badge variant="teal">Gemini + Role-Scoped RAG</Badge>
          </div>
          <p style={{ margin: '0.35rem 0 0', fontSize: '0.8125rem', color: 'var(--secondary-600)' }}>
            Verify medication instructions, inspect live stock quantities, and review pharmacotherapy references from authorized records.
          </p>
        </div>

        {/* Context Summary Badges & Focused Prescription Selector */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          {summary && (
            <>
              <Badge variant="blue">{summary.assigned_prescriptions_count} Assigned Rx</Badge>
              <Badge variant="teal">{summary.inventory_items_count} Stock Items</Badge>
              {summary.low_stock_count > 0 && (
                <Badge variant="rose">{summary.low_stock_count} Low Stock</Badge>
              )}
              <Badge variant="purple">{summary.approved_rag_sources_count} Pharmacy RAG Docs</Badge>
            </>
          )}
          <select
            aria-label="Focus on assigned prescription"
            value={
              Array.isArray(summary?.assigned_prescription_ids) &&
              summary.assigned_prescription_ids.includes(Number(selectedPrescriptionId))
                ? selectedPrescriptionId
                : ''
            }
            onChange={(e) => setSelectedPrescriptionId(e.target.value)}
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
              {(summary?.assigned_prescription_ids?.length || 0) === 0
                ? 'Inventory & Pharmacy SOPs (0 Assigned Rx)'
                : 'All Assigned Prescriptions & Stock'}
            </option>
            {prescriptions
              .filter(
                (rx) =>
                  Array.isArray(summary?.assigned_prescription_ids) &&
                  summary.assigned_prescription_ids.includes(rx.id)
              )
              .map((rx) => (
                <option key={rx.id} value={rx.id}>
                  Rx #{rx.id} ({rx.status}) — {rx.medication_names?.join(', ') || rx.medication}
                </option>
              ))}
          </select>
        </div>
      </div>

      {/* Main Split Workspace */}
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
              background: '#0d9488',
              borderColor: '#0d9488',
              width: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '0.375rem',
            }}
          >
            <Plus size={14} /> New Pharmacy Inquiry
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
                No saved pharmacy inquiries yet.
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
                      background: isActive ? '#ccfbf1' : '#ffffff',
                      border: `1px solid ${isActive ? '#14b8a6' : 'var(--secondary-200)'}`,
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
                          color: isActive ? '#0f766e' : 'var(--secondary-800)',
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
                <Loader2 size={24} className="animate-spin" style={{ margin: '0 auto 0.5rem', color: '#0d9488' }} />
                <div style={{ fontSize: '0.8125rem' }}>Loading conversation history...</div>
              </div>
            ) : messages.length === 0 && !isSending ? (
              <div style={{ margin: 'auto', maxWidth: '560px', textAlign: 'center', padding: '0.75rem' }}>
                <div
                  style={{
                    width: '48px',
                    height: '48px',
                    borderRadius: '14px',
                    background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
                    color: '#ffffff',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    marginBottom: '0.75rem',
                  }}
                >
                  <Pill size={24} />
                </div>
                <h4 style={{ margin: '0 0 0.25rem', fontSize: '1rem', fontWeight: 700, color: 'var(--secondary-900)' }}>
                  Dispensary Pharmacotherapy & Inventory Support
                </h4>
                <p style={{ margin: '0 0 1rem', fontSize: '0.8125rem', color: 'var(--secondary-600)' }}>
                  Ask about medicine categories, precautions, interactions, storage rules, live stock availability, or assigned prescriptions.
                </p>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.5rem', textAlign: 'left' }}>
                  {PHARMACY_SUGGESTED_QUESTIONS.map((q) => (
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
                        background: isUser ? '#0d9488' : 'var(--bg-main)',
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
                        <AlertTriangle size={13} /> Insufficient retrieved pharmacy evidence or stock records for a complete answer.
                      </div>
                    )}

                    {!isUser && ((msg.sources && msg.sources.length > 0) || (msg.inventory_items_referenced && msg.inventory_items_referenced.length > 0)) && (
                      <div
                        style={{
                          maxWidth: '86%',
                          background: '#f0fdfa',
                          border: '1px solid #99f6e4',
                          borderRadius: 'var(--radius-sm)',
                          padding: '0.5rem 0.75rem',
                          fontSize: '0.75rem',
                          color: '#115e59',
                          display: 'flex',
                          flexDirection: 'column',
                          gap: '0.25rem',
                        }}
                      >
                        <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                          <BookOpen size={12} /> Evidence & Stock References
                        </div>
                        {msg.inventory_items_referenced?.length > 0 && (
                          <div style={{ display: 'flex', gap: '0.25rem', flexWrap: 'wrap', alignItems: 'center' }}>
                            <span>Inventory Checked:</span>
                            {msg.inventory_items_referenced.map((med) => (
                              <Badge key={med} variant="teal">{med}</Badge>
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
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.8125rem', color: '#0d9488', padding: '0.25rem 0.5rem' }}>
                <Loader2 size={16} className="animate-spin" />
                <span>Checking authorized pharmacy references, prescription details, and live inventory...</span>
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
              aria-label="Ask Pharmacy AI Assistant"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              disabled={isSending}
              placeholder="Ask about medicine info, storage, stock availability, or assigned prescriptions..."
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
                background: '#0d9488',
                borderColor: '#0d9488',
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
        <ShieldAlert size={14} color="#0d9488" />
        <span>
          Dispensary support only. AI cannot prescribe, alter dosages, substitute medicines, or approve prescription-only medications. Refer ambiguous prescriptions to the prescribing doctor.
        </span>
      </div>
    </Card>
  );
}

export default PharmacyAIAssistantPanel;
