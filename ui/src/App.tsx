import React, { useState, useEffect, useCallback } from 'react';
import { HealthStatus, MessageTurn, SessionSummary } from './types/api';
import { createSession, fetchHealth, fetchMessages, fetchSessions, streamMessage } from './services/api';
import { SessionSidebar } from './components/SessionSidebar';
import { ChatArea } from './components/ChatArea';
import { StatusIndicator } from './components/StatusIndicator';

export const App: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MessageTurn[]>([]);
  const [streamingToken, setStreamingToken] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    const check = async () => {
      try {
        const h = await fetchHealth();
        setHealth(h);
        setHealthError(null);
      } catch (err: unknown) {
        setHealthError(err instanceof Error ? err.message : String(err));
      }
    };
    check();
    const interval = setInterval(check, 10000);
    return () => clearInterval(interval);
  }, []);

  const loadSessions = useCallback(async () => {
    try {
      setIsLoading(true);
      const list = await fetchSessions();
      setSessions(list);
      if (list.length > 0 && !activeSessionId) {
        setActiveSessionId(list[0].session_id);
      }
    } catch (err) {
      console.error('Failed to load sessions:', err);
    } finally {
      setIsLoading(false);
    }
  }, [activeSessionId]);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  useEffect(() => {
    if (!activeSessionId) {
      setMessages([]);
      return;
    }
    const loadMsgs = async () => {
      try {
        const msgs = await fetchMessages(activeSessionId);
        setMessages(msgs);
      } catch (err) {
        console.error('Failed to load messages for session:', err);
      }
    };
    loadMsgs();
  }, [activeSessionId]);

  const handleCreateSession = async () => {
    try {
      const newSess = await createSession();
      setSessions((prev) => [newSess, ...prev]);
      setActiveSessionId(newSess.session_id);
    } catch (err) {
      console.error('Failed to create session:', err);
    }
  };

  const handleSendMessage = async (text: string) => {
    if (!activeSessionId || isStreaming) return;

    const userTurn: MessageTurn = {
      message_id: `temp_usr_${Date.now()}`,
      session_id: activeSessionId,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userTurn]);
    setIsStreaming(true);
    setStreamingToken('');

    let accumulatedContent = '';

    await streamMessage(
      activeSessionId,
      text,
      (token) => {
        accumulatedContent += token;
        setStreamingToken(accumulatedContent);
      },
      (finalContent) => {
        const assistantTurn: MessageTurn = {
          message_id: `msg_${Date.now()}`,
          session_id: activeSessionId,
          role: 'assistant',
          content: finalContent,
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, assistantTurn]);
        setStreamingToken(null);
        setIsStreaming(false);
        loadSessions();
      },
      (error) => {
        console.error('Stream error:', error);
        setStreamingToken(null);
        setIsStreaming(false);
      }
    );
  };

  return (
    <div className="flex flex-col h-screen w-screen bg-slate-950 font-sans">
      <header className="h-14 border-b border-slate-800 bg-slate-900/80 px-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-7 h-7 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white text-xs shadow">
            NAV
          </div>
          <span className="font-semibold text-sm tracking-wide text-slate-100">
            Neural Autonomous Verification
          </span>
        </div>
        <StatusIndicator health={health} error={healthError} />
      </header>

      <div className="flex flex-1 overflow-hidden">
        <SessionSidebar
          sessions={sessions}
          activeSessionId={activeSessionId}
          onSelectSession={setActiveSessionId}
          onCreateSession={handleCreateSession}
          isLoading={isLoading}
        />
        <ChatArea
          messages={messages}
          streamingToken={streamingToken}
          isStreaming={isStreaming}
          onSendMessage={handleSendMessage}
          activeSessionId={activeSessionId}
        />
      </div>
    </div>
  );
};

export default App;
