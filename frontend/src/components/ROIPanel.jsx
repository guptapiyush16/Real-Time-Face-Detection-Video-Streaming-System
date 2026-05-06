import { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';

/**
 * ROIPanel Component
 *
 * Displays real-time ROI (Region of Interest) data from face detection.
 * Shows current bounding box coordinates, confidence, and detection history.
 */
export default function ROIPanel({ sessionId, latestFrame }) {
  const [roiData, setRoiData] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  // Current ROI from latest WebSocket frame
  const currentROI = latestFrame?.roi || null;

  // Track history from WebSocket frames
  useEffect(() => {
    if (latestFrame) {
      setHistory(prev => {
        const next = [
          {
            frame: latestFrame.frame_number,
            roi: latestFrame.roi,
            timestamp: latestFrame.timestamp_ms,
          },
          ...prev,
        ];
        return next.slice(0, 50); // Keep last 50
      });
    }
  }, [latestFrame]);

  // Fetch historical ROI data from API
  const fetchROIData = useCallback(async () => {
    if (!sessionId) return;
    setLoading(true);
    try {
      const data = await api.getROIData(sessionId);
      setRoiData(data);
    } catch (error) {
      console.error('Failed to fetch ROI data:', error);
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    if (sessionId) {
      fetchROIData();
      // Poll for updates while processing
      const interval = setInterval(fetchROIData, 3000);
      return () => clearInterval(interval);
    }
  }, [sessionId, fetchROIData]);

  const facesDetected = history.filter(h => h.roi).length;
  const totalFrames = history.length;

  return (
    <div className="roi-panel">
      {/* Current Detection */}
      <div className="card">
        <div className="card-header">
          <h3><span>🎯</span> Current Detection</h3>
          {currentROI && (
            <span style={{ color: 'var(--success)', fontSize: '0.75rem', fontWeight: 600 }}>
              FACE DETECTED
            </span>
          )}
        </div>
        <div className="card-body">
          {currentROI ? (
            <>
              <div className="roi-stat">
                <span className="roi-stat-label">Confidence</span>
                <span className="roi-stat-value">
                  {(currentROI.confidence * 100).toFixed(1)}%
                </span>
              </div>
              <div className="roi-coordinates" style={{ marginTop: '0.75rem' }}>
                <div className="roi-coord">
                  <div className="roi-coord-label">X Min</div>
                  <div className="roi-coord-value">{currentROI.x_min}px</div>
                </div>
                <div className="roi-coord">
                  <div className="roi-coord-label">Y Min</div>
                  <div className="roi-coord-value">{currentROI.y_min}px</div>
                </div>
                <div className="roi-coord">
                  <div className="roi-coord-label">X Max</div>
                  <div className="roi-coord-value">{currentROI.x_max}px</div>
                </div>
                <div className="roi-coord">
                  <div className="roi-coord-label">Y Max</div>
                  <div className="roi-coord-value">{currentROI.y_max}px</div>
                </div>
              </div>
              <div className="roi-coordinates" style={{ marginTop: '0.5rem' }}>
                <div className="roi-coord">
                  <div className="roi-coord-label">Width</div>
                  <div className="roi-coord-value">
                    {currentROI.x_max - currentROI.x_min}px
                  </div>
                </div>
                <div className="roi-coord">
                  <div className="roi-coord-label">Height</div>
                  <div className="roi-coord-value">
                    {currentROI.y_max - currentROI.y_min}px
                  </div>
                </div>
              </div>
            </>
          ) : (
            <div style={{
              textAlign: 'center',
              padding: '2rem',
              color: 'var(--text-muted)',
            }}>
              <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>👤</div>
              <p style={{ fontSize: '0.8125rem' }}>
                {sessionId ? 'No face detected in current frame' : 'Start streaming to detect faces'}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Statistics */}
      <div className="card">
        <div className="card-header">
          <h3><span>📊</span> Statistics</h3>
          {loading && <div className="spinner" />}
        </div>
        <div className="card-body">
          <div className="roi-stat">
            <span className="roi-stat-label">Frames Processed</span>
            <span className="roi-stat-value">
              {roiData?.total_records || totalFrames}
            </span>
          </div>
          <div className="roi-stat" style={{ marginTop: '0.5rem' }}>
            <span className="roi-stat-label">Faces Detected</span>
            <span className="roi-stat-value">{facesDetected}</span>
          </div>
          <div className="roi-stat" style={{ marginTop: '0.5rem' }}>
            <span className="roi-stat-label">Detection Rate</span>
            <span className="roi-stat-value">
              {totalFrames > 0 ? ((facesDetected / totalFrames) * 100).toFixed(1) : 0}%
            </span>
          </div>
          {sessionId && (
            <div className="session-info" style={{ marginTop: '0.75rem' }}>
              Session: {sessionId}
            </div>
          )}
        </div>
      </div>

      {/* Detection History */}
      {history.length > 0 && (
        <div className="card">
          <div className="card-header">
            <h3><span>📜</span> Recent History</h3>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              Last {history.length} frames
            </span>
          </div>
          <div className="card-body" style={{ padding: '0.75rem' }}>
            <div className="roi-history">
              {history.map((item, i) => (
                <div key={i} className="roi-history-item">
                  <span className="roi-history-frame">#{item.frame}</span>
                  {item.roi ? (
                    <span className="roi-history-conf">
                      {(item.roi.confidence * 100).toFixed(0)}%
                    </span>
                  ) : (
                    <span className="roi-history-noface">no face</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Fetch ROI Button */}
      {sessionId && (
        <button
          className="btn btn-secondary"
          onClick={fetchROIData}
          disabled={loading}
          style={{ width: '100%' }}
        >
          {loading ? 'Loading...' : '🔄 Refresh ROI Data'}
        </button>
      )}
    </div>
  );
}
