export interface ConversationNotificationEvent {
  chat_id: string;
  conversation?: {
    id: string;
    customer_name: string;
    customer_level: string;
    unread_count: number;
  };
  message?: {
    id: string;
    content: string;
    sender_type: string;
    timestamp: string;
  };
  automation?: {
    status?: string;
    wait_remaining_seconds?: number | null;
    ai_paused_until?: string | null;
  };
}

type ConversationNotificationListener = (event: ConversationNotificationEvent) => void;

const conversationListeners = new Set<ConversationNotificationListener>();

export function emitConversationNotification(event: ConversationNotificationEvent) {
  conversationListeners.forEach((listener) => listener(event));
}

export function subscribeConversationNotification(listener: ConversationNotificationListener) {
  conversationListeners.add(listener);
  return () => {
    conversationListeners.delete(listener);
  };
}
