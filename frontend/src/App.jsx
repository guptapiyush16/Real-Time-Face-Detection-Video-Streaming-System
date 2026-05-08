import { useState, useCallback } from 'react';
import './App.css';
import VideoStream from './components/VideoStream';
import ROIPanel from './components/ROIPanel';
import { api } from './services/api';

/**
 * Mega AI — Real-Time Face Detection Video Streaming
 *
 * Main application component. Provides two modes:
 *   - Upload: Upload a video file for processing
 *   - Webcam: Live camera feed with real-time detection
 */
function App() {
  const [mode, setMode] = useState('upload'); // 'upload' | 'webcam'
  const [sessionId, setSessionId] = useState(null);
  const [latestFrame, setLatestFrame] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState('disconnected');
  const [toasts, setToasts] = useState([]);

  // ─── Toast Notifications ────────────────────────────────────────────

  const showToast = useCallback((message, type = 'info') => {
    const id = Date.now();
    setToasts(prev => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts(prev => prev.filter(t => t.id !== id));
    }, 4000);
  }, []);

  // ─── Video Upload ───────────────────────────────────────────────────

  const handleUpload = useCallback(async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Client-side validation
    const validTypes = ['.mp4', '.avi', '.mov', '.mkv', '.webm'];
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!validTypes.includes(ext)) {
      showToast(`Unsupported file type: ${ext}`, 'error');
      return;
    }

    setUploading(true);
    setConnectionStatus('processing');

    try {
      const data = await api.uploadVideo(file);
      setSessionId(data.session_id);
      setConnectionStatus('connected');
      showToast(`Video uploaded! Session: ${data.session_id}`, 'success');
    } catch (error) {
      setConnectionStatus('error');
      const msg = error.message?.includes('fetch')
        ? 'Cannot connect to backend. Make sure the server is running on port 8000.'
        : (error.message || 'Upload failed');
      showToast(msg, 'error');
    } finally {
      setUploading(false);
    }
  }, [showToast]);

  // ─── Mode Switch ────────────────────────────────────────────────────

  const handleModeChange = useCallback((newMode) => {
    setMode(newMode);
    setSessionId(null);
    setLatestFrame(null);
    setConnectionStatus('disconnected');
  }, []);

  // ─── WebSocket Frame Updates ────────────────────────────────────────

  const handleFrameUpdate = useCallback((data) => {
    setLatestFrame(data);
    setConnectionStatus('connected');
  }, []);

  const handleSessionCreated = useCallback((sid) => {
    setSessionId(sid);
    showToast(`WebSocket session: ${sid}`, 'info');
  }, [showToast]);

  return (
    <div className="app">
      {/* ─── Header ─────────────────────────────────────────────────── */}
      <header className="header">
        <div className="header-content">
          <div className="logo">
            <div className="logo-icon">🧠</div>
            <div>
              <h1>Mega AI</h1>
              <span className="logo-subtitle">Real-Time Face Detection</span>
            </div>
          </div>
          <div className="header-status">
            <div className={`status-dot ${connectionStatus}`} />
            <span>
              {connectionStatus === 'connected' && 'Connected'}
              {connectionStatus === 'processing' && 'Processing...'}
              {connectionStatus === 'disconnected' && 'Ready'}
              {connectionStatus === 'error' && 'Error'}
              {connectionStatus === 'connecting' && 'Connecting...'}
            </span>
          </div>
        </div>
      </header>

      {/* ─── Main Content ──────────────────────────────────────────── */}
      <main className="main-content">
        {/* Controls Bar */}
        <div className="controls-bar">
          {/* Mode Tabs */}
          <div className="mode-tabs">
            <button
              className={`mode-tab ${mode === 'upload' ? 'active' : ''}`}
              onClick={() => handleModeChange('upload')}
            >
              📁 Upload Video
            </button>
            <button
              className={`mode-tab ${mode === 'webcam' ? 'active' : ''}`}
              onClick={() => handleModeChange('webcam')}
            >
              📷 Live Camera
            </button>
          </div>

          {/* Upload Input */}
          {mode === 'upload' && (
            <div className="file-upload-wrapper">
              <input
                id="video-file-input"
                type="file"
                accept="video/*"
                className="file-input"
                onChange={handleUpload}
                disabled={uploading}
              />
            </div>
          )}

          {uploading && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <div className="spinner" />
              <span style={{ fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
                Uploading...
              </span>
            </div>
          )}
        </div>

        {/* Content Grid */}
        <div className="content-grid">
          {/* Video Stream */}
          <VideoStream
            mode={mode}
            sessionId={sessionId}
            onSessionCreated={handleSessionCreated}
            onFrameUpdate={handleFrameUpdate}
          />

          {/* ROI Panel */}
          <ROIPanel
            sessionId={sessionId}
            latestFrame={latestFrame}
          />
        </div>
      </main>

      {/* ─── Toast Notifications ───────────────────────────────────── */}
      <div className="toast-container">
        {toasts.map(toast => (
          <div key={toast.id} className={`toast ${toast.type}`}>
            {toast.type === 'success' && '✅'}
            {toast.type === 'error' && '❌'}
            {toast.type === 'info' && 'ℹ️'}
            {toast.message}
          </div>
        ))}
      </div>
    </div>
  );
}

export default App;
