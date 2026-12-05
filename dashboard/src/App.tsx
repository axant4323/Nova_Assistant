import { useEffect, useState } from 'react';
import { Activity, Cpu, Play, Pause, Square, SkipBack, SkipForward, Terminal, ShieldAlert } from 'lucide-react';
import { getApiBaseUrl, novaApi } from './services/api';
import type { CommandHistoryItem, CommandResponse, DeviceInfo } from './types/nova';

export function App() {
  const [backendOnline, setBackendOnline] = useState<boolean>(false);
  const [devices, setDevices] = useState<DeviceInfo[]>([]);
  const [history, setHistory] = useState<CommandHistoryItem[]>([]);
  const [commandText, setCommandText] = useState('');
  const [lastResult, setLastResult] = useState<CommandResponse | null>(null);
  const [pendingConfirm, setPendingConfirm] = useState<{ intent: string; message: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refreshData = async () => {
    try {
      await novaApi.health();
      setBackendOnline(true);
      const [devs, hist] = await Promise.all([novaApi.listDevices(), novaApi.listHistory(15)]);
      setDevices(devs);
      setHistory(hist);
      setError(null);
    } catch (err) {
      setBackendOnline(false);
      setError(err instanceof Error ? err.message : 'Backend unreachable');
    }
  };

  useEffect(() => {
    refreshData();
    const wsUrl = getApiBaseUrl().replace(/^http/, 'ws') + '/ws/dashboard';
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = () => {
        refreshData();
      };
    } catch {
      // Fallback to polling if WS fails
    }
    const timer = setInterval(refreshData, 10000);
    return () => {
      clearInterval(timer);
      ws?.close();
    };
  }, []);

  const handleSendText = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!commandText.trim()) return;
    await executeCommand({ raw_text: commandText.trim() });
    setCommandText('');
  };

  const executeCommand = async (payload: {
    raw_text?: string;
    intent?: string;
    confirmed?: boolean;
  }) => {
    try {
      const res = await novaApi.sendCommand(payload);
      setLastResult(res);
      if (res.requires_confirmation && res.intent) {
        setPendingConfirm({ intent: res.intent, message: res.message });
      } else {
        setPendingConfirm(null);
      }
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Command failed');
    }
  };

  return (
    <div className="container">
      <header className="header">
        <div className="brand">
          <Terminal size={20} color="#38bdf8" />
          <span>NOVA // COMMAND CENTRE</span>
        </div>
        <div className="badge">
          <span className={`dot ${backendOnline ? 'online' : 'offline'}`} />
          <span>CORE: {backendOnline ? 'ONLINE' : 'OFFLINE'}</span>
        </div>
      </header>

      <div className="grid">
        {/* Command Input */}
        <section className="panel" style={{ gridColumn: '1 / -1' }}>
          <div className="panel-title">
            <Terminal size={14} /> Command Interface
          </div>
          <form className="command-form" onSubmit={handleSendText}>
            <input
              className="input"
              placeholder='Type command (e.g. "Hey Nova, play lofi music")'
              value={commandText}
              onChange={(e) => setCommandText(e.target.value)}
            />
            <button className="btn btn-primary" type="submit">
              Execute
            </button>
          </form>

          {pendingConfirm && (
            <div className="alert" style={{ borderColor: '#f59e0b' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                <span>
                  <ShieldAlert size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                  {pendingConfirm.message}
                </span>
                <div style={{ display: 'flex', gap: 8 }}>
                  <button
                    className="btn btn-danger"
                    onClick={() => executeCommand({ intent: pendingConfirm.intent, confirmed: true })}
                  >
                    Confirm
                  </button>
                  <button className="btn" onClick={() => setPendingConfirm(null)}>
                    Cancel
                  </button>
                </div>
              </div>
            </div>
          )}

          {lastResult && !pendingConfirm && (
            <div className="alert">
              <strong>[{lastResult.status.toUpperCase()}]</strong> {lastResult.message}
              {lastResult.target_device && <span className="mono"> → {lastResult.target_device}</span>}
            </div>
          )}

          {error && (
            <div className="alert" style={{ borderColor: '#ef4444', color: '#ef4444' }}>
              {error}
            </div>
          )}
        </section>

        {/* Music Controls */}
        <section className="panel">
          <div className="panel-title">
            <Play size={14} /> Redmi Hub Media
          </div>
          <div className="btn-grid">
            <button className="btn" onClick={() => executeCommand({ intent: 'media.previous' })}>
              <SkipBack size={14} /> Prev
            </button>
            <button className="btn" onClick={() => executeCommand({ intent: 'media.play' })}>
              <Play size={14} /> Play
            </button>
            <button className="btn" onClick={() => executeCommand({ intent: 'media.pause' })}>
              <Pause size={14} /> Pause
            </button>
            <button className="btn" onClick={() => executeCommand({ intent: 'media.stop' })}>
              <Square size={14} /> Stop
            </button>
            <button className="btn" onClick={() => executeCommand({ intent: 'media.next' })}>
              <SkipForward size={14} /> Next
            </button>
          </div>
        </section>

        {/* Routines */}
        <section className="panel">
          <div className="panel-title">
            <Activity size={14} /> Routines
          </div>
          <div className="btn-grid">
            <button className="btn" onClick={() => executeCommand({ intent: 'routine.good_morning' })}>
              Good Morning
            </button>
            <button className="btn" onClick={() => executeCommand({ intent: 'routine.good_night' })}>
              Good Night
            </button>
            <button className="btn btn-danger" onClick={() => executeCommand({ intent: 'laptop.shutdown' })}>
              Shutdown Laptop
            </button>
          </div>
        </section>

        {/* Connected Devices */}
        <section className="panel">
          <div className="panel-title">
            <Cpu size={14} /> Connected Devices ({devices.length})
          </div>
          <div className="list">
            {devices.length === 0 ? (
              <div className="mono">No devices registered yet.</div>
            ) : (
              devices.map((d) => (
                <div key={d.device_id} className="list-item">
                  <div>
                    <div>{d.name}</div>
                    <div className="mono">{d.device_id} · {d.device_type}</div>
                  </div>
                  <div className="badge">
                    <span className={`dot ${d.status}`} />
                    <span>{d.status}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </section>

        {/* Recent Activity */}
        <section className="panel">
          <div className="panel-title">
            <Activity size={14} /> Recent Activity
          </div>
          <div className="list">
            {history.length === 0 ? (
              <div className="mono">No commands recorded yet.</div>
            ) : (
              history.map((h) => (
                <div key={h.command_id} className="list-item">
                  <div>
                    <div>{h.message}</div>
                    <div className="mono">
                      {h.source_device} → {h.target_device || 'core'} ({h.intent || 'unknown'})
                    </div>
                  </div>
                  <span className="mono">{h.status}</span>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

export default App;

