// 类型定义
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

export interface Product {
  id: string;
  name: string;
  price: number;
  stock: number;
  status: string;
  category?: string;
}

export interface Customer {
  id: string;
  name: string;
  level: string;
  message_count: number;
  total_spent: number;
  tags: string[];
}
