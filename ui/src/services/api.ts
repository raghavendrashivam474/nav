import { HealthStatus, MessageListResponse, MessageTurn, SessionListResponse, SessionSummary } from '../types/api';

const DEV_AUTH_HEADER = 'Bearer nav-dev-insecure-token-change-in-prod';

export async function fetchHealth(): Promise<HealthStatus> {
  const resp = await fetch('/health');
  if (!resp.ok) {
    throw new Error(`Health check failed: ${resp.statusText}`);
  }
  return resp.json();
}

export async function fetchSessions(): Promise<SessionSummary[]> {
  const resp = await fetch('/api/v1/sessions', {
    headers: { Authorization: DEV_AUTH_HEADER },
  });
  if (!resp.ok) {
    throw new Error(`Failed to fetch sessions: ${resp.statusText}`);
  }
  const data: SessionListResponse = await resp.json();
  return data.sessions;
}

export async function createSession(title?: string): Promise<SessionSummary> {
  const resp = await fetch('/api/v1/sessions', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: DEV_AUTH_HEADER,
    },
    body: JSON.stringify({ title: title || 'New Conversation' }),
  });
  if (!resp.ok) {
    throw new Error(`Failed to create session: ${resp.statusText}`);
  }
  return resp.json();
}

export async function fetchMessages(sessionId: string): Promise<MessageTurn[]> {
  const resp = await fetch(`/api/v1/sessions/${sessionId}/messages`, {
    headers: { Authorization: DEV_AUTH_HEADER },
  });
  if (!resp.ok) {
    throw new Error(`Failed to fetch messages: ${resp.statusText}`);
  }
  const data: MessageListResponse = await resp.json();
  return data.messages;
}

export async function streamMessage(
  sessionId: string,
  text: string,
  onToken: (token: string) => void,
  onDone: (fullContent: string) => void,
  onError: (error: string) => void
): Promise<void> {
  try {
    const resp = await fetch(`/api/v1/sessions/${sessionId}/messages`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: DEV_AUTH_HEADER,
      },
      body: JSON.stringify({ text, stream: true }),
    });

    if (!resp.ok) {
      throw new Error(`Stream request failed: ${resp.statusText}`);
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

        if (eventType === 'token' && dataPayload) {
          try {
            const parsed = JSON.parse(dataPayload);
            if (parsed.token) {
              accumulatedContent += parsed.token;
              onToken(parsed.token);
            }
          } catch {
            // Ignore parse errors on raw tokens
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
