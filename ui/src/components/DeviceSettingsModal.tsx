import React, { useState } from 'react';
import { NodeStatus } from '../types/api';
import {
  claimPairing,
  clearDeviceCredentials,
  createPairingChallenge,
  reconcileSyncBatch,
  setCoreEndpoint,
  setExecutionMode,
} from '../services/api';

interface DeviceSettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  nodeStatus: NodeStatus | null;
  onStatusUpdated: () => void;
}

export const DeviceSettingsModal: React.FC<DeviceSettingsModalProps> = ({
  isOpen,
  onClose,
  nodeStatus,
  onStatusUpdated,
}) => {
  const [activeTab, setActiveTab] = useState<'node' | 'pairing' | 'sync'>('node');
  const [challengeCode, setChallengeCode] = useState('');
  const [deviceName, setDeviceName] = useState('Desktop Workstation');
  const [generatedCode, setGeneratedCode] = useState<string | null>(null);
  const [generatedExpiry, setGeneratedExpiry] = useState<string | null>(null);
  const [endpointInput, setEndpointInput] = useState(nodeStatus?.core_endpoint || 'http://127.0.0.1:8000');
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  if (!isOpen) return null;

  const handleClaim = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!challengeCode.trim()) return;
    setIsProcessing(true);
    setStatusMessage(null);
    setErrorMessage(null);
    try {
      const resp = await claimPairing(challengeCode.trim(), deviceName.trim(), 'desktop');
      setStatusMessage(`Successfully paired as ${resp.device_name} (ID: ${resp.device_id})`);
      setChallengeCode('');
      onStatusUpdated();
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setIsProcessing(false);
    }
  };

  const handleGenerateChallenge = async () => {
    setIsProcessing(true);
    setStatusMessage(null);
    setErrorMessage(null);
    try {
      const resp = await createPairingChallenge(300);
      setGeneratedCode(resp.challenge_code);
      setGeneratedExpiry(new Date(resp.expires_at).toLocaleTimeString());
      setStatusMessage(`Pairing challenge created! Code: ${resp.challenge_code}`);
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setIsProcessing(false);
    }
  };

  const handleUnpair = async () => {
    if (!confirm('Are you sure you want to unpair this desktop node? Stored credentials will be cleared.')) return;
    setIsProcessing(true);
    try {
      await clearDeviceCredentials();
      setStatusMessage('Device credentials cleared.');
      onStatusUpdated();
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setIsProcessing(false);
    }
  };

  const handleModeChange = async (mode: string) => {
    setIsProcessing(true);
    try {
      await setExecutionMode(mode);
      onStatusUpdated();
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setIsProcessing(false);
    }
  };

  const handleSaveEndpoint = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsProcessing(true);
    try {
      await setCoreEndpoint(endpointInput);
      setStatusMessage('Core endpoint updated.');
      onStatusUpdated();
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setIsProcessing(false);
    }
  };

  const handleManualSync = async () => {
    if (!nodeStatus?.device_id) {
      setErrorMessage('Device is not paired. Pair first to synchronize.');
      return;
    }
    setIsProcessing(true);
    setStatusMessage(null);
    setErrorMessage(null);
    try {
      const pkg = await reconcileSyncBatch(nodeStatus.device_id, []);
      setStatusMessage(`Sync reconciled at ${new Date(pkg.server_timestamp).toLocaleTimeString()}. Inbound deltas: ${pkg.inbound_deltas.length}.`);
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-lg shadow-2xl flex flex-col overflow-hidden text-slate-200">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-slate-900/80">
          <h2 className="font-semibold text-base text-slate-100 flex items-center gap-2">
            <span>Desktop NAV Node Settings</span>
          </h2>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white px-2 py-1 rounded text-sm transition"
          >
            ✕
          </button>
        </div>

        {/* Tab Navigation */}
        <div className="flex border-b border-slate-800 bg-slate-950/60 px-6 pt-2">
          <button
            onClick={() => setActiveTab('node')}
            className={`pb-2.5 px-3 text-xs font-medium border-b-2 transition ${
              activeTab === 'node'
                ? 'border-indigo-500 text-indigo-400'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            Node Status & Policy
          </button>
          <button
            onClick={() => setActiveTab('pairing')}
            className={`pb-2.5 px-3 text-xs font-medium border-b-2 transition ${
              activeTab === 'pairing'
                ? 'border-indigo-500 text-indigo-400'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            Device Pairing
          </button>
          <button
            onClick={() => setActiveTab('sync')}
            className={`pb-2.5 px-3 text-xs font-medium border-b-2 transition ${
              activeTab === 'sync'
                ? 'border-indigo-500 text-indigo-400'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            Synchronization
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 space-y-4 max-h-[70vh] overflow-y-auto text-xs leading-relaxed">
          {statusMessage && (
            <div className="p-3 rounded-lg bg-emerald-950/40 border border-emerald-800/80 text-emerald-300">
              {statusMessage}
            </div>
          )}
          {errorMessage && (
            <div className="p-3 rounded-lg bg-rose-950/40 border border-rose-800/80 text-rose-300">
              {errorMessage}
            </div>
          )}

          {activeTab === 'node' && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3 bg-slate-950 p-3.5 rounded-xl border border-slate-800">
                <div>
                  <span className="text-slate-500 block text-[10px] uppercase font-semibold">Pairing State</span>
                  <span className={`font-medium ${nodeStatus?.paired ? 'text-emerald-400' : 'text-amber-400'}`}>
                    {nodeStatus?.paired ? 'Paired & Authenticated' : 'Unpaired (Fallback dev token)'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[10px] uppercase font-semibold">Device ID</span>
                  <span className="font-mono text-slate-300 truncate block">
                    {nodeStatus?.device_id || 'dev_web_dev_root'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[10px] uppercase font-semibold">Node Name</span>
                  <span className="text-slate-300">{nodeStatus?.device_name || 'Desktop Workstation'}</span>
                </div>
                <div>
                  <span className="text-slate-500 block text-[10px] uppercase font-semibold">App Version</span>
                  <span className="text-slate-300">v{nodeStatus?.app_version || '0.1.0'}</span>
                </div>
              </div>

              {/* Execution Mode Policy Selector */}
              <div>
                <label className="block text-slate-400 font-medium mb-1.5">Adaptive Execution Mode</label>
                <div className="grid grid-cols-3 gap-2">
                  {(['ADAPTIVE', 'LOCAL_ONLY', 'PRIVATE_CORE'] as const).map((m) => (
                    <button
                      key={m}
                      onClick={() => handleModeChange(m)}
                      disabled={isProcessing}
                      className={`p-2 rounded-lg border text-center transition ${
                        nodeStatus?.execution_mode === m
                          ? 'border-indigo-500 bg-indigo-600/20 text-indigo-300 font-semibold'
                          : 'border-slate-800 bg-slate-950 text-slate-400 hover:border-slate-700'
                      }`}
                    >
                      <div className="text-[11px]">{m}</div>
                      <div className="text-[9px] text-slate-500">
                        {m === 'ADAPTIVE' ? 'Automatic offload' : m === 'LOCAL_ONLY' ? 'Strict privacy' : 'Core compute'}
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              {/* NAV Core Endpoint Config */}
              <form onSubmit={handleSaveEndpoint} className="space-y-2">
                <label className="block text-slate-400 font-medium">NAV Core URL Endpoint</label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={endpointInput}
                    onChange={(e) => setEndpointInput(e.target.value)}
                    className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-200 focus:outline-none focus:border-indigo-500 font-mono text-xs"
                    placeholder="http://127.0.0.1:8000"
                  />
                  <button
                    type="submit"
                    disabled={isProcessing}
                    className="px-3 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition"
                  >
                    Save
                  </button>
                </div>
              </form>

              {nodeStatus?.paired && (
                <div className="pt-2 border-t border-slate-800">
                  <button
                    onClick={handleUnpair}
                    disabled={isProcessing}
                    className="w-full py-2 bg-rose-950/40 hover:bg-rose-900/50 text-rose-300 border border-rose-800/80 rounded-lg transition font-medium"
                  >
                    Unpair Node (Clear Credentials)
                  </button>
                </div>
              )}
            </div>
          )}

          {activeTab === 'pairing' && (
            <div className="space-y-5">
              {/* Claim challenge issued by Core/another device */}
              <form onSubmit={handleClaim} className="space-y-3 bg-slate-950 p-4 rounded-xl border border-slate-800">
                <span className="font-semibold text-slate-200 block text-xs">Pair this Desktop with NAV Core</span>
                <p className="text-[11px] text-slate-400">
                  Enter the 8-character single-use challenge code generated on your Private Core or mobile device.
                </p>
                <div className="space-y-2">
                  <input
                    type="text"
                    value={challengeCode}
                    onChange={(e) => setChallengeCode(e.target.value.toUpperCase())}
                    maxLength={16}
                    placeholder="e.g. 9B4F1A2C"
                    className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 font-mono text-sm tracking-wider uppercase text-slate-100 placeholder-slate-600 focus:outline-none focus:border-indigo-500"
                  />
                  <input
                    type="text"
                    value={deviceName}
                    onChange={(e) => setDeviceName(e.target.value)}
                    placeholder="Device Name (e.g. Workstation PC)"
                    className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 placeholder-slate-600 focus:outline-none focus:border-indigo-500"
                  />
                </div>
                <button
                  type="submit"
                  disabled={!challengeCode.trim() || isProcessing}
                  className="w-full py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-lg font-medium transition"
                >
                  Claim Challenge & Pair
                </button>
              </form>

              {/* Generate challenge for enrolling Android */}
              <div className="space-y-3 bg-slate-950 p-4 rounded-xl border border-slate-800">
                <span className="font-semibold text-slate-200 block text-xs">Enroll a New Device (Android Phone)</span>
                <p className="text-[11px] text-slate-400">
                  Generate a single-use pairing challenge code to enter on your Android NAV Node.
                </p>
                {generatedCode ? (
                  <div className="p-3 bg-indigo-950/40 border border-indigo-700/60 rounded-lg text-center space-y-1">
                    <span className="text-[10px] text-indigo-300 uppercase block font-semibold">Single-Use Code</span>
                    <span className="font-mono text-2xl font-bold tracking-widest text-indigo-200">
                      {generatedCode}
                    </span>
                    <span className="text-[10px] text-slate-500 block">Expires at {generatedExpiry} (5 min)</span>
                  </div>
                ) : (
                  <button
                    onClick={handleGenerateChallenge}
                    disabled={isProcessing}
                    className="w-full py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg font-medium transition"
                  >
                    Generate Pairing Code
                  </button>
                )}
              </div>
            </div>
          )}

          {activeTab === 'sync' && (
            <div className="space-y-4">
              <p className="text-slate-400">
                NAV synchronizes outbox mutations and conversation history idempotently using server-side timestamps.
              </p>
              <div className="bg-slate-950 p-4 rounded-xl border border-slate-800 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-300">Outbox Reconciler</span>
                  <span className="text-[10px] text-emerald-400 font-mono">IDEMPOTENT</span>
                </div>
                <p className="text-[11px] text-slate-500">
                  Trigger manual reconciliation with Private Core. Server deltas and ledger turns will be fetched.
                </p>
                <button
                  onClick={handleManualSync}
                  disabled={isProcessing}
                  className="w-full py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white rounded-lg font-medium transition"
                >
                  Sync Now with Core
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
