/**
 * WebSocket Client Service
 *
 * Manages WebSocket connections for real-time video streaming.
 * Handles connection lifecycle, reconnection, and message protocol.
 */

const WS_URL = 'ws://localhost:8000/ws/video/stream';

export class WebSocketClient {
  constructor(onMessage, onStatusChange) {
    this.ws = null;
    this.onMessage = onMessage;
    this.onStatusChange = onStatusChange;
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 5;
    this.sessionId = null;
  }

  connect(sessionId = null) {
    this.sessionId = sessionId;
    this.onStatusChange?.('connecting');

    try {
      this.ws = new WebSocket(WS_URL);

      this.ws.onopen = () => {
        this.reconnectAttempts = 0;
        this.onStatusChange?.('connected');
      };

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          this.onMessage?.(data);
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e);
        }
      };

      this.ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        this.onStatusChange?.('error');
      };

      this.ws.onclose = () => {
        this.onStatusChange?.('disconnected');
      };
    } catch (error) {
      console.error('WebSocket connection failed:', error);
      this.onStatusChange?.('error');
    }
  }

  sendFrame(frameBase64) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({
        frame: frameBase64,
        session_id: this.sessionId,
        timestamp: Date.now(),
      }));
    }
  }

  disconnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.onStatusChange?.('disconnected');
  }

  get isConnected() {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}


/**
 * REST API Client
 */

const API_BASE = 'http://localhost:8000/api/v1';

export const api = {
  async uploadVideo(file) {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${API_BASE}/video/upload`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(error.detail || `Upload failed: ${response.status}`);
    }

    return response.json();
  },

  getStreamUrl(sessionId) {
    return `${API_BASE}/video/stream/${sessionId}`;
  },

  async getROIData(sessionId) {
    const response = await fetch(`${API_BASE}/roi/${sessionId}`);
    if (!response.ok) {
      throw new Error(`Failed to fetch ROI data: ${response.status}`);
    }
    return response.json();
  },

  async getSessions() {
    const response = await fetch(`${API_BASE}/sessions`);
    if (!response.ok) {
      throw new Error(`Failed to fetch sessions: ${response.status}`);
    }
    return response.json();
  },

  async healthCheck() {
    const response = await fetch(`${API_BASE}/health`);
    return response.json();
  },
};
