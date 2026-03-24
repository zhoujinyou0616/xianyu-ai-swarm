// 消息 API
import client from './client';
import { API_ENDPOINTS } from '../constants/api';

export interface Conversation {
  id: string;
  customer_id: string;
  customer_name: string;
  customer_level: string;
  last_message: string;
  unread_count: number;
  last_time: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  sender_type: 'user' | 'ai' | 'customer';
  content: string;
  create_time: string;
  is_read: boolean;
}

export interface AssistantSuggestion {
  customer_type: string;
  negotiation_space: string;
  suggested_reply: string;
  confidence: number;
  source: string;
  template_id?: string | null;
  manual_review_reason?: string | null;
  manual_review_label?: string | null;
  workflow_run_id?: string | null;
  workflow_status?: string | null;
  workflow_trace?: Array<{
    step: string;
    status: string;
    summary: string;
    timestamp: string;
    payload?: Record<string, unknown> | null;
  }>;
  customer?: {
    name?: string;
    level?: string;
    tags?: string[];
    clv_score?: number;
    region?: string;
    spending_power?: string;
  };
  conversation_control?: ConversationControl | null;
}

export interface ConversationControl {
  status: 'idle' | 'waiting_human' | 'manual_control' | 'ai_reenabled' | 'ai_replied';
  window_minutes: number;
  latest_customer_message_id?: string | null;
  latest_customer_message_at?: string | null;
  ai_paused_until?: string | null;
  wait_remaining_seconds?: number | null;
  human_takeover_message_id?: string | null;
  human_takeover_at?: string | null;
  ai_reply_message_id?: string | null;
  ai_reply_at?: string | null;
}

export interface AutoReplyResult {
  status: 'sent' | 'disabled' | 'already_sent' | 'manual_review' | 'waiting_human' | 'manual_control';
  message: string;
  auto_reply_enabled: boolean;
  manual_review_reason?: string | null;
  manual_review_label?: string | null;
  assistant?: AssistantSuggestion;
  reply?: Message;
  workflow_run_id?: string;
  conversation_control?: ConversationControl | null;
}

export interface LiveStatus {
  enabled: boolean;
  connected: boolean;
  live_active: boolean;
  live_mode: string;
  last_error?: string | null;
  last_sync_at?: string | null;
  last_signal_at?: string | null;
}

export interface SendMessageResult {
  message_id: string;
  status: string;
  delivery?: string;
  content: string;
  create_time: string;
}

export const messageApi = {
  // 获取会话列表
  getConversations: (page = 1, pageSize = 20) =>
    client.get<{ conversations: Conversation[]; total: number }>(
      `${API_ENDPOINTS.MESSAGES}/conversations?page=${page}&page_size=${pageSize}`
    ),
  
  // 获取会话消息
  getMessages: (conversationId: string, page = 1) =>
    client.get<{ messages: Message[]; has_more: boolean }>(
      `${API_ENDPOINTS.MESSAGES}/conversations/${conversationId}/messages?page=${page}`
    ),
  
  // 发送消息
  sendMessage: (conversationId: string, content: string) =>
    client.post<SendMessageResult>(`${API_ENDPOINTS.MESSAGES}/send`, { conversation_id: conversationId, content }),
  
  // 获取 AI 建议
  getAIAssistant: (messageId: string) =>
    client.get<AssistantSuggestion>(`${API_ENDPOINTS.MESSAGES}/${messageId}/ai-assistant`),

  // 执行 AI 自动回复
  autoReply: (messageId: string, force = false) =>
    client.post<AutoReplyResult>(`${API_ENDPOINTS.MESSAGES}/${messageId}/auto-reply`, { force }),

  getLiveStatus: () => client.get<LiveStatus>(`${API_ENDPOINTS.MESSAGES}/live/status`),

  startLive: () => client.post<{ message: string; status: LiveStatus }>(`${API_ENDPOINTS.MESSAGES}/live/start`),

  stopLive: () => client.post<{ message: string; status: LiveStatus }>(`${API_ENDPOINTS.MESSAGES}/live/stop`),
};
