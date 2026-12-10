export interface HealthStatus {
  status: string;
  version: string;
  capabilities?: string[];
  security_service?: string;
  active_sessions?: number;
  registered_devices?: number;
}

export interface NodeStatus {
  paired: boolean;
  device_id: string | null;
  device_name: string;
  core_endpoint: string;
  execution_mode: 'ADAPTIVE' | 'LOCAL_ONLY' | 'PRIVATE_CORE' | string;
  app_version: string;
}

export interface SessionResponse {
  session_id: string;
  user_id: string;
  title: string;
  status: string;
  created_at: string;
  last_activity_at: string;
  turns_count: number;
}

// Backward-compat aliases
export type SessionSummary = SessionResponse;

export interface SessionListResponse {
  sessions: SessionResponse[];
}

export interface MessageResponse {
  message_id: string;
  session_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  created_at: string;
  device_id?: string | null;
}

// Backward-compat aliases
export type MessageTurn = MessageResponse;

export interface MessageListResponse {
  session_id: string;
  messages: MessageResponse[];
  total: number;
}

export interface PairingChallengeResponse {
  challenge_code: string;
  user_id: string;
  expires_at: string;
  created_at: string;
}

export interface ClaimPairingRequest {
  challenge_code: string;
  device_name: string;
  device_type?: 'desktop' | 'android' | 'web_dev';
  public_key?: string;
  metadata?: Record<string, unknown>;
}

export interface ClaimPairingResponse {
  device_id: string;
  user_id: string;
  device_name: string;
  device_type: string;
  status: string;
  token: string;
  created_at: string;
}

export interface DeviceResponse {
  device_id: string;
  user_id: string;
  device_name: string;
  device_type: string;
  status: string;
  created_at: string;
  last_seen_at: string;
  metadata: Record<string, unknown>;
}

export interface DeviceListResponse {
  devices: DeviceResponse[];
  total: number;
}

export interface OutboxOperation {
  operation_id: string;
  device_id: string;
  entity_type: 'turn' | 'session' | 'memory' | 'context_focus' | 'context_project';
  entity_id: string;
  operation_type: 'append_turn' | 'upsert_session' | 'delete_session' | 'upsert_memory' | 'delete_memory' | 'set_focus' | 'upsert_project' | 'delete_project';
  payload: Record<string, unknown>;
  created_at: string;
  base_revision?: number;
}

export interface OperationResult {
  operation_id: string;
  status: 'applied' | 'duplicate' | 'conflict_resolved' | 'rejected';
  message: string;
  error?: string | null;
}

export interface SyncDeltaItem {
  entity_type: string;
  entity_id: string;
  operation_type: string;
  payload: Record<string, unknown>;
  server_timestamp: string;
  origin_device_id: string;
}

export interface SyncDeltaPackage {
  server_timestamp: string;
  acknowledged_ids: string[];
  results: OperationResult[];
  inbound_deltas: SyncDeltaItem[];
}
export interface VoiceTranscribeResponse {
  text: string;
  transcript: string;
  provider: string;
  duration_seconds?: number;
}

export interface VoiceSynthesizeResponse {
  audio_base64?: string;
  sample_rate: number;
  channels: number;
  provider: string;
  metadata?: Record<string, unknown>;
}

export interface VoiceInteractResponse {
  session_id: string;
  transcript: string;
  user_transcript: string;
  response_text: string;
  assistant_reply: string;
  assistant_turn_id: string;
  audio_base64?: string;
  synthesized_audio?: VoiceSynthesizeResponse;
}
