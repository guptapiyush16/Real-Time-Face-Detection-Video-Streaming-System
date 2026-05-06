import { useState, useRef, useCallback, useEffect } from 'react';
import { api } from '../services/api';

/**
 * VideoStream Component
 *
 * Displays the processed video feed with face detection ROI.
 * Supports two modes:
 *   - Upload: Upload a video file and stream the processed output
 *   - Webcam: Stream live webcam feed via WebSocket (real-time)
 */
export default function VideoStream({ mode, sessionId, onSessionCreated, onFrameUpdate }) {
  const [streamUrl, setStreamUrl] = useState(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [frameCount, setFrameCount] = useState(0);
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const wsRef = useRef(null);
  const webcamRef = useRef(null);
  const animFrameRef = useRef(null);

  // ─── Upload Mode: Show MJPEG stream ─────────────────────────────────

  useEffect(() => {
    if (mode === 'upload' && sessionId) {
      const url = api.getStreamUrl(sessionId);
      setStreamUrl(url);
      setIsStreaming(true);
    }
  }, [mode, sessionId]);

  // ─── Webcam Mode: Capture & send frames via WebSocket ───────────────

  const startWebcam = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 640, height: 480, facingMode: 'user' },
      });

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        webcamRef.current = stream;
      }

      // Connect WebSocket
      const ws = new WebSocket('ws://localhost:8000/ws/video/stream');
      wsRef.current = ws;

      ws.onopen = () => {
        setIsStreaming(true);
        captureLoop();
      };

      ws.onmessage = (event) => {
        const data = JSON.parse(event.data);

        if (data.session_id && !sessionId) {
          onSessionCreated?.(data.session_id);
        }

        // Draw processed frame on canvas
        if (data.frame && canvasRef.current) {
          const img = new Image();
          img.onload = () => {
            const ctx = canvasRef.current?.getContext('2d');
            if (ctx) {
              canvasRef.current.width = img.width;
              canvasRef.current.height = img.height;
              ctx.drawImage(img, 0, 0);
            }
          };
          img.src = `data:image/jpeg;base64,${data.frame}`;
        }

        setFrameCount(data.frame_number || 0);
        onFrameUpdate?.(data);
      };

      ws.onerror = () => setIsStreaming(false);
      ws.onclose = () => setIsStreaming(false);

    } catch (error) {
      console.error('Webcam access denied:', error);
      alert('Camera access denied. Please allow camera permissions.');
    }
  }, [sessionId, onSessionCreated, onFrameUpdate]);

  const captureLoop = useCallback(() => {
    if (!videoRef.current || !wsRef.current) return;

    const canvas = document.createElement('canvas');
    const video = videoRef.current;
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;

    const ctx = canvas.getContext('2d');

    const loop = () => {
      if (wsRef.current?.readyState !== WebSocket.OPEN) return;

      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL('image/jpeg', 0.7);
      const base64 = dataUrl.split(',')[1];

      wsRef.current.send(JSON.stringify({ frame: base64 }));
      animFrameRef.current = requestAnimationFrame(loop);
    };

    // Wait for video to load
    video.onloadeddata = () => loop();
    if (video.readyState >= 2) loop();
  }, []);

  const stopWebcam = useCallback(() => {
    // Stop animation loop
    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
    }

    // Close WebSocket
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    // Stop camera
    if (webcamRef.current) {
      webcamRef.current.getTracks().forEach(t => t.stop());
      webcamRef.current = null;
    }

    setIsStreaming(false);
    setStreamUrl(null);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => stopWebcam();
  }, [stopWebcam]);

  return (
    <div className="card">
      <div className="card-header">
        <h3>
          <span>📹</span>
          {mode === 'webcam' ? 'Live Camera Feed' : 'Processed Video Stream'}
        </h3>
        {isStreaming && (
          <div className="frame-counter">Frame #{frameCount}</div>
        )}
      </div>
      <div className="card-body">
        <div className="video-container">
          {mode === 'upload' && streamUrl ? (
            <img
              id="video-stream-output"
              src={streamUrl}
              alt="Processed video stream with face detection"
              onError={() => setIsStreaming(false)}
            />
          ) : mode === 'webcam' && isStreaming ? (
            <>
              {/* Hidden video element for capture */}
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                style={{ display: 'none' }}
              />
              {/* Canvas shows processed frames */}
              <canvas ref={canvasRef} id="webcam-canvas" />
            </>
          ) : (
            <div className="video-placeholder">
              <div className="video-placeholder-icon">
                {mode === 'webcam' ? '📷' : '🎬'}
              </div>
              <p>
                {mode === 'webcam'
                  ? 'Click "Start Camera" to begin live face detection'
                  : 'Upload a video to see processed output with face detection'}
              </p>
            </div>
          )}
        </div>

        {mode === 'webcam' && (
          <div style={{ marginTop: '1rem', display: 'flex', gap: '0.5rem' }}>
            {!isStreaming ? (
              <button className="btn btn-primary" onClick={startWebcam}>
                ▶ Start Camera
              </button>
            ) : (
              <button className="btn btn-danger" onClick={stopWebcam}>
                ⏹ Stop Camera
              </button>
            )}
          </div>
        )}

        {/* Hidden video for upload mode webcam init */}
        {mode === 'webcam' && !isStreaming && (
          <video ref={videoRef} style={{ display: 'none' }} />
        )}
      </div>
    </div>
  );
}
