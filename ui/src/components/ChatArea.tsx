import React, { useState, useRef, useEffect } from 'react';
import { MessageTurn } from '../types/api';

interface ChatAreaProps {
  messages: MessageTurn[];
  streamingToken: string | null;
  isStreaming: boolean;
  onSendMessage: (text: string) => void;
  activeSessionId: string | null;
}

export const ChatArea: React.FC<ChatAreaProps> = ({
  messages,
  streamingToken,
  isStreaming,
  onSendMessage,
  activeSessionId,
}) => {
  const [inputText, setInputText] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingToken]);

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
              <span className="text-[10px] text-slate-500 mt-1 px-1">
                {new Date(turn.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </span>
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
        <form onSubmit={handleSubmit} className="flex gap-2 max-w-4xl mx-auto">
          <textarea
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type a message... (Press Enter to send, Shift+Enter for newline)"
            rows={2}
            className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 resize-none transition"
          />
          <button
            type="submit"
            disabled={!inputText.trim() || isStreaming}
            className="px-5 font-medium text-xs bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-lg transition shadow-sm self-end h-10"
          >
            Send
          </button>
        </form>
      </div>
    </main>
  );
};
