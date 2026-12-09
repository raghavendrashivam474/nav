import React from 'react';
import { HealthStatus } from '../types/api';

interface StatusIndicatorProps {
  health: HealthStatus | null;
  error: string | null;
}

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({ health, error }) => {
  const isHealthy = health?.status === 'healthy';

  return (
    <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-900 border border-slate-800 text-xs">
      <span
        className={`w-2 h-2 rounded-full ${
          isHealthy ? 'bg-emerald-400 animate-pulse' : error ? 'bg-rose-500' : 'bg-amber-400'
        }`}
      />
      <span className="font-medium text-slate-300">
        {isHealthy ? `NAV Core v${health?.version || '0.1.0'}` : error ? 'Offline' : 'Connecting...'}
      </span>
    </div>
  );
};
