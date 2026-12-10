import React, { useState, useRef, useEffect } from 'react';
import { MessageTurn } from '../types/api';

interface ChatAreaProps {
  messages: MessageTurn[];
  streamingToken: string | null;
  isStreaming: boolean;
  onSendMessage: (text: string) => void;
  onSendVoice?: (audioBase64: string) => Promise<void>;
  activeSessionId: string | null;
}

export const ChatArea: React.FC<ChatAreaProps> = ({
  messages,
  streamingToken,
  isStreaming,
  onSendMessage,
  onSendVoice,
  activeSessionId,
}) => {
  const [inputText, setInputText] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [recordingTime, setRecordingTime] = useState(0);
  const bottomRef = useRef<HTMLDivElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingToken]);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = inputText.trim();
    if (!trimmed || isStreaming || !activeSessionId) return;
    onSendMessage(trimmed);
    setInputText('');
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const startRecording = async () => {
    if (isRecording || isStreaming || !activeSessionId) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/wav' });
        const reader = new FileReader();
        reader.readAsDataURL(audioBlob);
        reader.onloadend = async () => {
          const base64Data = (reader.result as string).split(',')[1];
          if (base64Data && onSendVoice) {
            await onSendVoice(base64Data);
          }
        };
      };

      mediaRecorder.start();
      setIsRecording(true);
      setRecordingTime(0);
      timerRef.current = window.setInterval(() => {
        setRecordingTime((t) => t + 1);
      }, 1000);
    } catch (err) {
      console.error('Microphone access denied or error:', err);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    }
  };

  if (!activeSessionId) {
    return (
      <main className="flex-1 flex items-center justify-center bg-slate-950 text-slate-500 text-sm">
        Select or create a conversation to start.
      </main>
    );
  }

  return (
    <main className="flex-1 flex flex-col bg-slate-950 h-full overflow-hidden">
      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {messages.map((turn) => {
          const isUser = turn.role === 'user';
          return (
            <div
              key={turn.message_id}
              className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}
            >
              <div
                className={`max-w-2xl px-4 py-2.5 rounded-xl text-sm leading-relaxed whitespace-pre-wrap ${
                  isUser
                    ? 'bg-indigo-600 text-white rounded-br-none'
                    : 'bg-slate-900 text-slate-200 border border-slate-800 rounded-bl-none shadow-sm'
                }`}
              >
                {turn.content}
              </div>
              <div className="flex items-center gap-2 mt-1 px-1">
                {turn.device_id && (
                  <span className="text-[10px] text-slate-500 font-mono">
                    [{turn.device_id}]
                  </span>
                )}
                <span className="text-[10px] text-slate-500">
                  {new Date(turn.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
              </div>
            </div>
          );
        })}

        {isStreaming && streamingToken !== null && (
          <div className="flex flex-col items-start">
            <div className="max-w-2xl px-4 py-2.5 rounded-xl bg-slate-900 text-slate-200 border border-slate-800 rounded-bl-none text-sm leading-relaxed whitespace-pre-wrap shadow-sm">
              {streamingToken}
              <span className="inline-block w-1.5 h-3.5 bg-indigo-400 ml-1 animate-pulse align-middle" />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="p-4 bg-slate-900/60 border-t border-slate-800">
        <form onSubmit={handleSubmit} className="flex gap-2 max-w-4xl mx-auto items-end">
          <textarea
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              isRecording
                ? `Recording voice input (${recordingTime}s)... Click stop when done.`
                : 'Type a message or use voice push-to-talk... (Press Enter to send)'
            }
            rows={2}
            disabled={isRecording}
            className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 resize-none transition disabled:opacity-50"
          />

          {/* Voice Push-to-Talk Button */}
          <button
            type="button"
            onClick={isRecording ? stopRecording : startRecording}
            disabled={isStreaming}
            title={isRecording ? 'Stop recording and send voice' : 'Start voice recording'}
            className={`px-3 py-2 h-10 rounded-lg text-xs font-medium flex items-center gap-1.5 transition shadow-sm ${
              isRecording
                ? 'bg-rose-600 hover:bg-rose-500 text-white animate-pulse'
                : 'bg-slate-800 hover:bg-slate-700 text-slate-300'
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${isRecording ? 'bg-white' : 'bg-rose-500'}`} />
            {isRecording ? `${recordingTime}s` : 'Voice'}
          </button>

          {/* Text Send Button */}
          <button
            type="submit"
            disabled={!inputText.trim() || isStreaming || isRecording}
            className="px-5 font-medium text-xs bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-lg transition shadow-sm h-10"
          >
            Send
          </button>
        </form>
      </div>
    </main>
  );
};
