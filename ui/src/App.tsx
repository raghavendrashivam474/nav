import React, { useState, useEffect, useCallback } from 'react';
import { HealthStatus, MessageResponse, NodeStatus, SessionResponse } from './types/api';
import {
  createSession,
  fetchHealth,
  fetchMessages,
  fetchSessions,
  getNodeStatus,
  streamMessage,
  voiceInteract,
} from './services/api';
import { SessionSidebar } from './components/SessionSidebar';
import { ChatArea } from './components/ChatArea';
import { StatusIndicator } from './components/StatusIndicator';
import { DeviceSettingsModal } from './components/DeviceSettingsModal';

export const App: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [nodeStatus, setNodeStatus] = useState<NodeStatus | null>(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [sessions, setSessions] = useState<SessionResponse[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MessageResponse[]>([]);
  const [streamingToken, setStreamingToken] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const refreshNodeStatus = useCallback(async () => {
    try {
      const status = await getNodeStatus();
      setNodeStatus(status);
    } catch (err) {
      console.warn('Could not read node status:', err);
    }
  }, []);

  useEffect(() => {
    refreshNodeStatus();
  }, [refreshNodeStatus]);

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

    const userTurn: MessageResponse = {
      message_id: `temp_usr_${Date.now()}`,
      session_id: activeSessionId,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
      device_id: nodeStatus?.device_id,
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
        const assistantTurn: MessageResponse = {
          message_id: `msg_${Date.now()}`,
          session_id: activeSessionId,
          role: 'assistant',
          content: finalContent,
          created_at: new Date().toISOString(),
          device_id: 'nav_core',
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
      },
      (progressMsg) => {
        if (!accumulatedContent) {
          setStreamingToken(`[Researching: ${progressMsg}]`);
        }
      }
    );
  };

  const handleSendVoice = async (audioBase64: string) => {
    if (!activeSessionId || isStreaming) return;
    try {
      setIsStreaming(true);
      setStreamingToken('Transcribing and processing speech...');
      const response = await voiceInteract(activeSessionId, audioBase64, true);

      const userTurn: MessageResponse = {
        message_id: `turn_voice_${Date.now()}`,
        session_id: activeSessionId,
        role: 'user',
        content: response.transcript || response.user_transcript,
        created_at: new Date().toISOString(),
        device_id: nodeStatus?.device_id,
      };

      const assistantTurn: MessageResponse = {
        message_id: response.assistant_turn_id,
        session_id: activeSessionId,
        role: 'assistant',
        content: response.response_text || response.assistant_reply,
        created_at: new Date().toISOString(),
        device_id: 'nav_core',
      };

      setMessages((prev) => [...prev, userTurn, assistantTurn]);
      setStreamingToken(null);
      setIsStreaming(false);
      loadSessions();

      // Play synthesized audio playback if returned
      const audioData = response.audio_base64 || response.synthesized_audio?.audio_base64;
      if (audioData) {
        try {
          const snd = new Audio(`data:audio/wav;base64,${audioData}`);
          snd.play().catch((playErr) => console.warn('Audio playback prevented:', playErr));
        } catch (e) {
          console.warn('Could not construct audio player:', e);
        }
      }
    } catch (err) {
      console.error('Voice interaction failed:', err);
      setStreamingToken(null);
      setIsStreaming(false);
    }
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
        <StatusIndicator
          health={health}
          error={healthError}
          nodeStatus={nodeStatus}
          onOpenSettings={() => setIsSettingsOpen(true)}
        />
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
          onSendVoice={handleSendVoice}
          activeSessionId={activeSessionId}
        />
      </div>

      <DeviceSettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        nodeStatus={nodeStatus}
        onStatusUpdated={refreshNodeStatus}
      />
    </div>
  );
};

export default App;
