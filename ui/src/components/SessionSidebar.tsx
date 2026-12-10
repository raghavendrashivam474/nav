import React from 'react';
import { SessionResponse } from '../types/api';

interface SessionSidebarProps {
  sessions: SessionResponse[];
  activeSessionId: string | null;
  onSelectSession: (sessionId: string) => void;
  onCreateSession: () => void;
  isLoading: boolean;
}

export const SessionSidebar: React.FC<SessionSidebarProps> = ({
  sessions,
  activeSessionId,
  onSelectSession,
  onCreateSession,
  isLoading,
}) => {
  return (
    <aside className="w-64 bg-slate-900/70 border-r border-slate-800 flex flex-col h-full">
      <div className="p-4 border-b border-slate-800 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-200 tracking-wide uppercase">Conversations</h2>
        <button
          onClick={onCreateSession}
          disabled={isLoading}
          className="px-2.5 py-1 text-xs font-medium bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded transition shadow-sm cursor-pointer"
        >
          + New
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {sessions.length === 0 ? (
          <div className="text-center p-4 text-xs text-slate-500">
            No active sessions. Click "+ New" to begin.
          </div>
        ) : (
          sessions.map((sess) => {
            const isActive = sess.session_id === activeSessionId;
            return (
              <button
                key={sess.session_id}
                onClick={() => onSelectSession(sess.session_id)}
                className={`w-full text-left px-3 py-2 rounded text-xs transition flex flex-col gap-1 cursor-pointer ${
                  isActive
                    ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30'
                    : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200'
                }`}
              >
                <span className="font-medium truncate">{sess.title || sess.session_id}</span>
                <div className="flex items-center justify-between text-[10px] text-slate-500">
                  <span>{sess.turns_count ?? 0} turns</span>
                  <span className="capitalize">{sess.status}</span>
                </div>
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
};
