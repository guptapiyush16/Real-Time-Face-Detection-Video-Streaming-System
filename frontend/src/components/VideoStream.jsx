import { useState, useRef, useCallback, useEffect } from 'react';
import { api } from '../services/api';

export default function VideoStream({ mode, sessionId, onSessionCreated, onFrameUpdate }) {
  const [streamUrl, setStreamUrl]         = useState(null);
  const [isCameraOn, setIsCameraOn]       = useState(false);
  const [isRecording, setIsRecording]     = useState(false);
  const [wsConnected, setWsConnected]     = useState(false);
  const [frameCount, setFrameCount]       = useState(0);
  const [error, setError]                 = useState(null);
  const [recordedVideoUrl, setRecordedVideoUrl] = useState(null);
  const [showPlayback, setShowPlayback]   = useState(false);
  const [cameras, setCameras]             = useState([]);   // available video inputs
  const [selectedCamera, setSelectedCamera] = useState(''); // chosen deviceId

  const videoRef       = useRef(null);
  const canvasRef      = useRef(null);
  const playbackRef    = useRef(null);
  const wsRef          = useRef(null);
  const streamRef      = useRef(null);
  const loopRef        = useRef(null);
  const sendingRef     = useRef(false);
  const sessionIdRef   = useRef(sessionId);
  const mediaRecRef    = useRef(null);   // MediaRecorder instance
  const chunksRef      = useRef([]);     // recorded chunks
  const mimeTypeRef    = useRef('');     // stored for download filename

  useEffect(() => { sessionIdRef.current = sessionId; }, [sessionId]);

  // ── Upload mode ──────────────────────────────────────────────────────────
  useEffect(() => {
    if (mode === 'upload' && sessionId) {
      setStreamUrl(api.getStreamUrl(sessionId));
      setRecordedVideoUrl(null);
      setShowPlayback(false);
    }
  }, [mode, sessionId]);

  useEffect(() => { setError(null); setFrameCount(0); }, [mode]);

  // ── WebSocket ────────────────────────────────────────────────────────────
  const openWebSocket = useCallback(() => {
    if (wsRef.current) return;
    const ws = new WebSocket('ws://localhost:8080/ws/video/stream');
    wsRef.current = ws;

    ws.onopen = () => { setWsConnected(true); };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.error) return;

        if (data.session_id && !sessionIdRef.current) {
          sessionIdRef.current = data.session_id;
          onSessionCreated?.(data.session_id);
        }

        if (data.frame && canvasRef.current) {
          const img = new Image();
          img.onload = () => {
            const ctx = canvasRef.current?.getContext('2d');
            if (!ctx) return;
            canvasRef.current.width  = img.width;
            canvasRef.current.height = img.height;
            ctx.clearRect(0, 0, img.width, img.height);
            ctx.drawImage(img, 0, 0);
          };
          img.src = `data:image/jpeg;base64,${data.frame}`;
        }

        setFrameCount(data.frame_number ?? 0);
        onFrameUpdate?.(data);
      } catch (e) { /* ignore */ }
    };

    ws.onerror = () => {
      setWsConnected(false); setIsRecording(false); sendingRef.current = false;
      setError('Backend connection error — raw camera feed shown.');
    };
    ws.onclose = () => {
      setWsConnected(false); setIsRecording(false); sendingRef.current = false;
      wsRef.current = null;
    };
  }, [onSessionCreated, onFrameUpdate]);

  // ── Frame capture loop ───────────────────────────────────────────────────
  const startCaptureLoop = useCallback(() => {
    const offscreen = document.createElement('canvas');
    const ctx = offscreen.getContext('2d');
    const video = videoRef.current;
    let lastSent = 0;
    const TARGET_MS = 1000 / 12;

    const loop = (ts) => {
      loopRef.current = requestAnimationFrame(loop);
      if (!video?.videoWidth) return;
      if (!sendingRef.current) return;
      if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
      if (ts - lastSent < TARGET_MS) return;
      lastSent = ts;
      offscreen.width = video.videoWidth;
      offscreen.height = video.videoHeight;
      ctx.drawImage(video, 0, 0);
      const b64 = offscreen.toDataURL('image/jpeg', 0.65).split(',')[1];
      wsRef.current.send(JSON.stringify({ frame: b64 }));
    };
    loopRef.current = requestAnimationFrame(loop);
  }, []);

  // ── Enumerate cameras on mount ───────────────────────────────────────────
  useEffect(() => {
    async function loadCameras() {
      try {
        // Request permission first so labels are populated
        await navigator.mediaDevices.getUserMedia({ video: true }).then(s => s.getTracks().forEach(t => t.stop()));
        const devices = await navigator.mediaDevices.enumerateDevices();
        const videoDevices = devices.filter(d => d.kind === 'videoinput');
        setCameras(videoDevices);

        // Auto-select built-in laptop camera:
        // Prefer devices whose label contains keywords that suggest built-in
        const builtInKeywords = ['integrated', 'built-in', 'built in', 'internal', 'facetime', 'hd camera', 'ir camera'];
        const builtIn = videoDevices.find(d =>
          builtInKeywords.some(kw => d.label.toLowerCase().includes(kw))
        );
        // Fallback: first real device (index 0 is usually the built-in on laptops)
        const preferred = builtIn || videoDevices[0];
        if (preferred) setSelectedCamera(preferred.deviceId);
      } catch (e) {
        console.warn('Could not enumerate cameras:', e);
      }
    }
    loadCameras();
  }, []);

  // ── Start camera ─────────────────────────────────────────────────────────
  const startWebcam = useCallback(async () => {
    setError(null);
    setRecordedVideoUrl(null);
    setShowPlayback(false);
    try {
      // Use selected deviceId if available, otherwise fall back to default
      const videoConstraint = selectedCamera
        ? { deviceId: { exact: selectedCamera }, width: 640, height: 480 }
        : { width: 640, height: 480 };

      const stream = await navigator.mediaDevices.getUserMedia({ video: videoConstraint });
      streamRef.current = stream;
      setIsCameraOn(true);
      setTimeout(() => { if (videoRef.current) videoRef.current.srcObject = stream; }, 50);
      setTimeout(() => startCaptureLoop(), 100);
      openWebSocket();
    } catch (err) {
      setError('Camera access denied or device unavailable. Try selecting a different camera.');
    }
  }, [openWebSocket, startCaptureLoop, selectedCamera]);

  // ── Start recording + MediaRecorder ─────────────────────────────────────
  const startRecording = useCallback(() => {
    if (!wsConnected) {
      setError('Backend not connected. Make sure the server is running on port 8080.');
      return;
    }
    if (!canvasRef.current) return;

    // Clear any previous recording
    setRecordedVideoUrl(null);
    setShowPlayback(false);
    chunksRef.current = [];

    // Capture the canvas as a video stream at 15fps
    const canvasStream = canvasRef.current.captureStream(15);
    // Prefer mp4 (Chrome on Windows supports H.264 mp4), fallback to webm
    const mimeType =
      MediaRecorder.isTypeSupported('video/mp4;codecs=avc1,mp4a.40.2') ? 'video/mp4;codecs=avc1,mp4a.40.2'
      : MediaRecorder.isTypeSupported('video/mp4')                     ? 'video/mp4'
      : MediaRecorder.isTypeSupported('video/webm;codecs=vp9')         ? 'video/webm;codecs=vp9'
      :                                                                   'video/webm';
    mimeTypeRef.current = mimeType;

    const recorder = new MediaRecorder(canvasStream, { mimeType });
    mediaRecRef.current = recorder;

    recorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
    };

    recorder.onstop = () => {
      const type = mimeTypeRef.current;
      const blob = new Blob(chunksRef.current, { type });
      const url  = URL.createObjectURL(blob);
      setRecordedVideoUrl(url);
      setShowPlayback(true);
    };

    recorder.start(200); // collect data every 200ms
    sendingRef.current = true;
    setIsRecording(true);
  }, [wsConnected]);

  // ── Stop recording ───────────────────────────────────────────────────────
  const stopRecording = useCallback(() => {
    sendingRef.current = false;
    setIsRecording(false);

    if (mediaRecRef.current && mediaRecRef.current.state !== 'inactive') {
      mediaRecRef.current.stop(); // triggers onstop → blob URL set
    }
  }, []);

  // ── Close camera ─────────────────────────────────────────────────────────
  const stopWebcam = useCallback(() => {
    sendingRef.current = false;
    if (loopRef.current) { cancelAnimationFrame(loopRef.current); loopRef.current = null; }
    if (mediaRecRef.current && mediaRecRef.current.state !== 'inactive') {
      mediaRecRef.current.stop();
    }
    if (wsRef.current) { wsRef.current.close(); wsRef.current = null; }
    if (streamRef.current) { streamRef.current.getTracks().forEach(t => t.stop()); streamRef.current = null; }
    if (videoRef.current) videoRef.current.srcObject = null;

    setIsCameraOn(false);
    setIsRecording(false);
    setWsConnected(false);
    setStreamUrl(null);
    setFrameCount(0);
    setError(null);
    // keep recordedVideoUrl so user can still watch after closing
  }, []);

  useEffect(() => () => stopWebcam(), [stopWebcam]);

  const showVideo = mode === 'webcam' && isCameraOn && !showPlayback;

  return (
    <div className="card">
      {/* ── Header ── */}
      <div className="card-header">
        <h3>
          <span>📹</span>
          {showPlayback ? 'Recorded Session' : mode === 'webcam' ? 'Live Camera Feed' : 'Processed Video Stream'}
        </h3>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          {isCameraOn && !showPlayback && (
            <span style={{
              fontSize: '0.6875rem', padding: '0.2rem 0.6rem',
              borderRadius: '4px', fontWeight: 600,
              background: isRecording ? 'rgba(239,68,68,0.15)' : wsConnected ? 'rgba(16,185,129,0.15)' : 'rgba(245,158,11,0.15)',
              color: isRecording ? '#ef4444' : wsConnected ? 'var(--success)' : 'var(--warning)',
            }}>
              {isRecording ? '⏺ Recording' : wsConnected ? '● AI Ready' : '● Camera Only'}
            </span>
          )}
          {showPlayback && (
            <span style={{
              fontSize: '0.6875rem', padding: '0.2rem 0.6rem',
              borderRadius: '4px', fontWeight: 600,
              background: 'rgba(99,102,241,0.15)', color: '#6366f1',
            }}>
              🎬 Playback Mode
            </span>
          )}
          {isRecording && (
            <div className="frame-counter">Frame #{frameCount}</div>
          )}
        </div>
      </div>

      {/* ── Body ── */}
      <div className="card-body">
        <div className="video-container">

          {/* Playback of recorded session */}
          {showPlayback && recordedVideoUrl ? (
            <video
              ref={playbackRef}
              src={recordedVideoUrl}
              controls
              autoPlay
              loop
              style={{
                width: '100%', height: '100%',
                objectFit: 'contain',
                borderRadius: 'var(--radius-md)',
              }}
            />
          ) : mode === 'upload' && streamUrl ? (
            <img
              id="video-stream-output"
              src={streamUrl}
              alt="Processed video with face detection"
              onError={() => setError('Failed to load stream. Is the backend running?')}
            />
          ) : showVideo ? (
            <div style={{ position: 'relative', width: '100%', height: '100%' }}>
              {/* Raw feed — hidden via opacity when recording (keeps layout) */}
              <video ref={videoRef} autoPlay playsInline muted
                style={{
                  width: '100%', height: '100%', objectFit: 'contain',
                  borderRadius: 'var(--radius-md)',
                  opacity: isRecording ? 0 : 1,
                  position: isRecording ? 'absolute' : 'relative',
                  top: 0, left: 0,
                }}
              />
              {/*
                Canvas is ALWAYS in the DOM once camera is on.
                Hiding/showing via CSS only — never unmount it.
                This ensures canvasRef.current stays stable so
                captureStream() always captures the right element.
              */}
              <canvas
                ref={canvasRef}
                id="webcam-canvas"
                style={{
                  width: '100%', height: '100%',
                  objectFit: 'contain',
                  borderRadius: 'var(--radius-md)',
                  display: isRecording ? 'block' : 'none',
                }}
              />
            </div>
          ) : (
            <div className="video-placeholder">
              <div className="video-placeholder-icon">{mode === 'webcam' ? '📷' : '🎬'}</div>
              <p>
                {mode === 'webcam'
                  ? 'Click "Start Camera" to begin'
                  : 'Upload a video to see processed output with face detection'}
              </p>
            </div>
          )}
        </div>

        {/* Error banner */}
        {error && (
          <div style={{
            marginTop: '0.75rem', padding: '0.625rem 1rem',
            background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.3)',
            borderRadius: 'var(--radius-sm)', fontSize: '0.8125rem', color: 'var(--warning)',
          }}>
            ⚠️ {error}
          </div>
        )}

        {/* Webcam controls */}
        {mode === 'webcam' && (
          <div style={{ marginTop: '1rem', display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {!isCameraOn && !showPlayback && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', width: '100%' }}>
                {/* Camera selector */}
                {cameras.length > 1 && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
                      📷 Camera:
                    </label>
                    <select
                      value={selectedCamera}
                      onChange={e => setSelectedCamera(e.target.value)}
                      style={{
                        flex: 1,
                        background: 'var(--surface-2)',
                        color: 'var(--text-primary)',
                        border: '1px solid var(--border)',
                        borderRadius: 'var(--radius-sm)',
                        padding: '0.35rem 0.6rem',
                        fontSize: '0.8rem',
                        cursor: 'pointer',
                      }}
                    >
                      {cameras.map((cam, i) => (
                        <option key={cam.deviceId} value={cam.deviceId}>
                          {cam.label || `Camera ${i + 1}`}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <button className="btn btn-primary" onClick={startWebcam}>▶ Start Camera</button>
              </div>
            )}

            {isCameraOn && !showPlayback && (
              <>
                {!isRecording ? (
                  <button className="btn btn-primary" onClick={startRecording} disabled={!wsConnected}
                    title={!wsConnected ? 'Waiting for backend...' : ''}>
                    ⏺ Start Recording
                  </button>
                ) : (
                  <button className="btn btn-danger" onClick={stopRecording}>
                    ⏹ Stop Recording
                  </button>
                )}
                <button className="btn btn-secondary" onClick={stopWebcam}>❌ Close Camera</button>
              </>
            )}

            {/* Playback controls */}
            {showPlayback && (
              <>
                <button className="btn btn-secondary" onClick={() => {
                  setShowPlayback(false);
                  if (!isCameraOn) startWebcam();
                }}>
                  📷 Back to Camera
                </button>
                <a
                  href={recordedVideoUrl}
                  download={`mega-ai-recording.${mimeTypeRef.current.includes('mp4') ? 'mp4' : 'webm'}`}
                  className="btn btn-primary"
                  style={{ textDecoration: 'none', display: 'inline-flex', alignItems: 'center' }}
                >
                  ⬇ Download Recording
                </a>
              </>
            )}
          </div>
        )}

        {isCameraOn && !wsConnected && !error && (
          <p style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.5rem' }}>
            Connecting to backend…
          </p>
        )}
      </div>
    </div>
  );
}
