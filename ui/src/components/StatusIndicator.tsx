import React from 'react';
import { HealthStatus, NodeStatus } from '../types/api';

interface StatusIndicatorProps {
  health: HealthStatus | null;
  error: string | null;
  nodeStatus: NodeStatus | null;
  onOpenSettings: () => void;
}

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({
  health,
  error,
  nodeStatus,
  onOpenSettings,
}) => {
  const isHealthy = health?.status === 'healthy';
  const isPaired = nodeStatus?.paired ?? false;

  return (
    <div className="flex items-center gap-3">
      {/* Node pairing badge */}
      <button
        onClick={onOpenSettings}
        className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border transition cursor-pointer ${
          isPaired
            ? 'bg-emerald-950/40 border-emerald-800/60 text-emerald-300 hover:bg-emerald-900/40'
            : 'bg-amber-950/40 border-amber-800/60 text-amber-300 hover:bg-amber-900/40'
        }`}
        title="Click to open Node & Device Settings"
      >
        <span className={`w-1.5 h-1.5 rounded-full ${isPaired ? 'bg-emerald-400' : 'bg-amber-400'}`} />
        <span>{isPaired ? (nodeStatus?.device_name || 'Paired Node') : 'Unpaired (Dev Mode)'}</span>
        <span className="text-[10px] opacity-75 font-mono">[{nodeStatus?.execution_mode || 'ADAPTIVE'}]</span>
      </button>

      {/* Backend Core Health indicator */}
      <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-slate-900 border border-slate-800 text-xs">
        <span
          className={`w-2 h-2 rounded-full ${
            isHealthy ? 'bg-emerald-400 animate-pulse' : error ? 'bg-rose-500' : 'bg-amber-400'
          }`}
        />
        <span className="font-medium text-slate-300">
          {isHealthy ? `Core v${health?.version || '0.1.0'}` : error ? 'Core Offline' : 'Connecting...'}
        </span>
      </div>
    </div>
  );
};
