export interface HealthStatus {
  status: string;
  version: string;
  timestamp: string;
  checks: Record<string, string>;
}

export interface SessionSummary {
  session_id: string;
  user_id: string;
  title: string;
  state: 'active' | 'paused' | 'terminated';
  turn_count: number;
  created_at: string;
  last_active_at: string;
}

export interface SessionListResponse {
  sessions: SessionSummary[];
  total: number;
}

export interface MessageTurn {
  message_id: string;
  session_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  created_at: string;
}

export interface MessageListResponse {
  session_id: string;
  messages: MessageTurn[];
  total: number;
}