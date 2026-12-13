import {
  ClaimPairingResponse,
  DeviceListResponse,
  HealthStatus,
  MessageListResponse,
  MessageResponse,
  NodeStatus,
  OutboxOperation,
  PairingChallengeResponse,
  SessionListResponse,
  SessionResponse,
  SyncDeltaPackage,
  VoiceInteractResponse,
  VoiceSynthesizeResponse,
  VoiceTranscribeResponse,
} from '../types/api';

const DEFAULT_CORE_URL = 'http://127.0.0.1:8000';
const DEFAULT_DEV_TOKEN = 'nav-dev-secret-token';

interface TauriInternals {
  invoke: (cmd: string, args?: Record<string, unknown>) => Promise<unknown>;
}

declare global {
  interface Window {
    __TAURI_INTERNALS__?: TauriInternals;
    __TAURI__?: { core?: { invoke: (cmd: string, args?: Record<string, unknown>) => Promise<unknown> } };
  }
}

async function tauriInvoke<T>(cmd: string, args?: Record<string, unknown>): Promise<T | null> {
  try {
    if (window.__TAURI_INTERNALS__?.invoke) {
      return (await window.__TAURI_INTERNALS__.invoke(cmd, args)) as T;
    }
    if (window.__TAURI__?.core?.invoke) {
      return (await window.__TAURI__.core.invoke(cmd, args)) as T;
    }
  } catch (err) {
    console.warn(`Tauri IPC invoke '${cmd}' failed or not in Tauri environment:`, err);
  }
  return null;
}

export async function getNodeStatus(): Promise<NodeStatus> {
  const native = await tauriInvoke<NodeStatus>('get_node_status');
  if (native) return native;

  const storedToken = localStorage.getItem('nav_device_token');
  const storedId = localStorage.getItem('nav_device_id');
  const storedEndpoint = localStorage.getItem('nav_core_endpoint') || DEFAULT_CORE_URL;
  const storedMode = localStorage.getItem('nav_execution_mode') || 'ADAPTIVE';

  return {
    paired: Boolean(storedToken && storedId),
    device_id: storedId,
    device_name: 'Desktop Workstation (Web)',
    core_endpoint: storedEndpoint,
    execution_mode: storedMode,
    app_version: '0.1.0',
  };
}

export async function setDeviceCredentials(deviceId: string, token: string): Promise<void> {
  const native = await tauriInvoke<void>('set_device_credentials', {
    deviceId,
    deviceToken: token,
  });
  if (native === null) {
    localStorage.setItem('nav_device_id', deviceId);
    localStorage.setItem('nav_device_token', token);
  }
}

export async function clearDeviceCredentials(): Promise<NodeStatus> {
  const native = await tauriInvoke<NodeStatus>('clear_device_credentials');
  localStorage.removeItem('nav_device_id');
  localStorage.removeItem('nav_device_token');
  if (native) return native;
  return getNodeStatus();
}

export async function setExecutionMode(mode: string): Promise<void> {
  const native = await tauriInvoke<void>('set_execution_mode', { mode });
  if (native === null) {
    localStorage.setItem('nav_execution_mode', mode);
  }
}

export async function setCoreEndpoint(endpoint: string): Promise<NodeStatus> {
  const native = await tauriInvoke<NodeStatus>('set_core_endpoint', { endpoint });
  localStorage.setItem('nav_core_endpoint', endpoint);
  if (native) return native;
  return getNodeStatus();
}

async function getAuthHeader(): Promise<string> {
  const nativeToken = await tauriInvoke<string | null>('get_auth_token');
  if (nativeToken) {
    return `Bearer ${nativeToken}`;
  }
  const localToken = localStorage.getItem('nav_device_token');
  if (localToken) {
    return `Bearer ${localToken}`;
  }
  return `Bearer ${DEFAULT_DEV_TOKEN}`;
}

async function getBaseUrl(): Promise<string> {
  const status = await getNodeStatus();
  return status.core_endpoint.replace(/\/+$/, '');
}

export async function fetchHealth(): Promise<HealthStatus> {
  const base = await getBaseUrl();
  const resp = await fetch(`${base}/health`);
  if (!resp.ok) {
    throw new Error(`Health check failed: ${resp.statusText}`);
  }
  return resp.json();
}

export async function fetchSessions(): Promise<SessionResponse[]> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/sessions`, {
    headers: { Authorization: auth },
  });
  if (!resp.ok) {
    throw new Error(`Failed to fetch sessions: ${resp.status} ${resp.statusText}`);
  }
  const data: SessionListResponse = await resp.json();
  return data.sessions;
}

export async function createSession(title?: string): Promise<SessionResponse> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/sessions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: auth,
    },
    body: JSON.stringify({ title: title || 'New Conversation' }),
  });
  if (!resp.ok) {
    throw new Error(`Failed to create session: ${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}

export async function deleteSession(sessionId: string): Promise<void> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/sessions/${sessionId}`, {
    method: 'DELETE',
    headers: { Authorization: auth },
  });
  if (!resp.ok && resp.status !== 204) {
    throw new Error(`Failed to delete session: ${resp.statusText}`);
  }
}

export async function fetchMessages(sessionId: string): Promise<MessageResponse[]> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/sessions/${sessionId}/messages`, {
    headers: { Authorization: auth },
  });
  if (!resp.ok) {
    throw new Error(`Failed to fetch messages: ${resp.status} ${resp.statusText}`);
  }
  const data: MessageListResponse = await resp.json();
  return data.messages;
}

export async function streamMessage(
  sessionId: string,
  text: string,
  onToken: (token: string) => void,
  onDone: (fullContent: string) => void,
  onError: (error: string) => void,
  onProgress?: (progress: string) => void
): Promise<void> {
  try {
    const base = await getBaseUrl();
    const auth = await getAuthHeader();
    const resp = await fetch(`${base}/api/v1/sessions/${sessionId}/messages`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: auth,
      },
      body: JSON.stringify({ text, stream: true }),
    });

    if (!resp.ok) {
      if (resp.status === 401 || resp.status === 403) {
        throw new Error('Authentication expired or device revoked. Please re-pair your node.');
      }
      throw new Error(`Message request failed: ${resp.status} ${resp.statusText}`);
    }

    const reader = resp.body?.getReader();
    if (!reader) {
      throw new Error('ReadableStream not supported by browser/runtime');
    }

    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let accumulatedContent = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split('\n\n');
      buffer = events.pop() || '';

      for (const eventStr of events) {
        if (!eventStr.trim()) continue;
        const lines = eventStr.split('\n');
        let eventType = '';
        let dataPayload = '';

        for (const line of lines) {
          if (line.startsWith('event: ')) {
            eventType = line.slice(7).trim();
          } else if (line.startsWith('data: ')) {
            dataPayload = line.slice(6).trim();
          }
        }

        if (eventType === 'progress' && dataPayload) {
          try {
            const parsed = JSON.parse(dataPayload);
            if (parsed.message && onProgress) {
              onProgress(parsed.message);
            }
          } catch {
            // pass
          }
        } else if (eventType === 'token' && dataPayload) {
          try {
            const parsed = JSON.parse(dataPayload);
            if (parsed.token) {
              accumulatedContent += parsed.token;
              onToken(parsed.token);
            }
          } catch {
            // pass
          }
        } else if (eventType === 'done' && dataPayload) {
          try {
            const parsed = JSON.parse(dataPayload);
            onDone(parsed.content || accumulatedContent);
          } catch {
            onDone(accumulatedContent);
          }
        } else if (eventType === 'error') {
          onError(dataPayload || 'Streaming error occurred');
        }
      }
    }
  } catch (err: unknown) {
    onError(err instanceof Error ? err.message : String(err));
  }
}

export async function createPairingChallenge(expirySeconds: number = 300): Promise<PairingChallengeResponse> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/devices/pairing/challenge`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: auth,
    },
    body: JSON.stringify({ expiry_seconds: expirySeconds }),
  });
  if (!resp.ok) {
    throw new Error(`Failed to create pairing challenge: ${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}

export async function claimPairing(
  challengeCode: string,
  deviceName: string,
  deviceType: 'desktop' | 'android' | 'web_dev' = 'desktop'
): Promise<ClaimPairingResponse> {
  const base = await getBaseUrl();
  const resp = await fetch(`${base}/api/v1/devices/pairing/claim`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      challenge_code: challengeCode,
      device_name: deviceName,
      device_type: deviceType,
      metadata: { client: 'nav-desktop' },
    }),
  });
  if (!resp.ok) {
    const errBody = await resp.json().catch(() => ({}));
    throw new Error(errBody.detail || `Pairing claim failed: ${resp.status} ${resp.statusText}`);
  }
  const result: ClaimPairingResponse = await resp.json();
  await setDeviceCredentials(result.device_id, result.token);
  return result;
}

export async function fetchDevices(): Promise<DeviceListResponse> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/devices`, {
    headers: { Authorization: auth },
  });
  if (!resp.ok) {
    throw new Error(`Failed to list devices: ${resp.statusText}`);
  }
  return resp.json();
}

export async function revokeDevice(deviceId: string): Promise<void> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/devices/${deviceId}/revoke`, {
    method: 'POST',
    headers: { Authorization: auth },
  });
  if (!resp.ok) {
    throw new Error(`Failed to revoke device: ${resp.statusText}`);
  }
}

export async function reconcileSyncBatch(
  deviceId: string,
  operations: OutboxOperation[],
  lastSyncTimestamp?: string
): Promise<SyncDeltaPackage> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/sync/batch`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: auth,
    },
    body: JSON.stringify({
      device_id: deviceId,
      operations,
      last_sync_timestamp: lastSyncTimestamp || null,
    }),
  });
  if (!resp.ok) {
    throw new Error(`Sync reconciliation failed: ${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}

export async function voiceTranscribe(audioBase64: string, sampleRate: number = 16000): Promise<VoiceTranscribeResponse> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/voice/transcribe`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: auth,
    },
    body: JSON.stringify({ audio_base64: audioBase64, sample_rate: sampleRate, channels: 1 }),
  });
  if (!resp.ok) {
    throw new Error(`Voice transcription failed: ${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}

export async function voiceSynthesize(text: string): Promise<VoiceSynthesizeResponse> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/voice/synthesize`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: auth,
    },
    body: JSON.stringify({ text, sample_rate: 16000 }),
  });
  if (!resp.ok) {
    throw new Error(`Voice synthesis failed: ${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}

export async function voiceInteract(
  sessionId: string,
  audioBase64: string,
  synthesizeResponse: boolean = true
): Promise<VoiceInteractResponse> {
  const base = await getBaseUrl();
  const auth = await getAuthHeader();
  const resp = await fetch(`${base}/api/v1/voice/interact`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: auth,
    },
    body: JSON.stringify({
      session_id: sessionId,
      audio_base64: audioBase64,
      sample_rate: 16000,
      channels: 1,
      synthesize_response: synthesizeResponse,
    }),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    throw new Error(err.detail || `Voice interaction failed: ${resp.status} ${resp.statusText}`);
  }
  return resp.json();
}
