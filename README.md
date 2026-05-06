# Mega AI — Real-Time Face Detection Video Streaming System

A containerized backend API that accepts video feeds, detects faces using MediaPipe (no OpenCV), stores ROI data in PostgreSQL, draws bounding boxes using PIL, and streams results to a React frontend.

## Quick Start (5 Minutes)

### Prerequisites
- **Docker & Docker Compose** (recommended), OR
- Python 3.11+, Node.js 18+, PostgreSQL 15

### Option 1: Docker Compose (Recommended)

```bash
git clone <repo-url> && cd "Mega Ai"

# Start all services (backend + frontend + database)
docker-compose up --build

# Access:
#   Frontend:  http://localhost:3000
#   Backend:   http://localhost:8000
#   API Docs:  http://localhost:8000/docs
#   Database:  postgresql://megaai:megaai_secure@localhost:5432/megaai
```

### Option 2: Local Development

**Database (PostgreSQL via Docker):**
```bash
docker run -d --name megaai-db \
  -e POSTGRES_USER=megaai \
  -e POSTGRES_PASSWORD=megaai_secure \
  -e POSTGRES_DB=megaai \
  -p 5432:5432 \
  postgres:15-alpine
```

**Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
cp .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  React Frontend (:3000)                      │
│  ┌──────────┐  ┌────────────┐  ┌──────────────┐            │
│  │VideoStream│  │  ROIPanel   │  │   Controls   │            │
│  └─────┬─────┘  └──────┬─────┘  └──────┬───────┘            │
│        │ WebSocket/HTTP │ REST API      │ Events             │
└────────┼────────────────┼───────────────┼────────────────────┘
         │                │               │
┌────────┼────────────────┼───────────────┼────────────────────┐
│        ▼                ▼               ▼                    │
│              FastAPI Backend (:8000)                          │
│  ┌──────────────────────────────────────────────────────┐    │
│  │ API Layer                                             │    │
│  │  POST /api/v1/video/upload    ← Receive video feed    │    │
│  │  GET  /api/v1/video/stream/id ← Serve processed feed │    │
│  │  GET  /api/v1/roi/id          ← Serve ROI data       │    │
│  │  WS   /ws/video/stream        ← Real-time streaming  │    │
│  └───────────────┬──────────────────────────────────────┘    │
│                  │                                            │
│  ┌───────────────┴──────────────────────────────────────┐    │
│  │ Services Layer                                        │    │
│  │  FaceDetectionService  → MediaPipe (NO OpenCV)        │    │
│  │  ImageProcessingService → PIL/Pillow (NO OpenCV)      │    │
│  │  VideoProcessor        → PyAV/FFmpeg (NO OpenCV)      │    │
│  │  ROIService            → SQLAlchemy ORM               │    │
│  └───────────────┬──────────────────────────────────────┘    │
│                  │                                            │
└──────────────────┼────────────────────────────────────────────┘
                   │ SQL
┌──────────────────┼────────────────────────────────────────────┐
│                  ▼                                            │
│           PostgreSQL 15 (:5432)                               │
│  ┌────────────────┐  ┌─────────────────┐                     │
│  │ video_sessions  │  │  roi_records     │                    │
│  │  session_id PK  │  │  session_id FK   │                    │
│  │  filename       │  │  frame_number    │                    │
│  │  status         │  │  x_min,y_min     │                    │
│  │  total_frames   │  │  x_max,y_max     │                    │
│  │  created_at     │  │  confidence      │                    │
│  └────────────────┘  └─────────────────┘                     │
└───────────────────────────────────────────────────────────────┘
```

---

## API Endpoints

### 1. Upload Video (Receive Feed)
```
POST /api/v1/video/upload
Content-Type: multipart/form-data

Body: file=<video_file>

Response 201:
{
  "video_id": 1,
  "session_id": "sess_abc123def456",
  "message": "Video uploaded successfully",
  "filename": "my_video.mp4"
}
```

### 2. Stream Processed Video (Serve Feed)
```
GET /api/v1/video/stream/{session_id}

Response: multipart/x-mixed-replace (MJPEG stream)
Each frame has face ROI rectangles drawn using PIL.
```

### 3. Get ROI Data
```
GET /api/v1/roi/{session_id}?limit=1000&offset=0

Response 200:
{
  "session_id": "sess_abc123def456",
  "total_records": 150,
  "roi_records": [
    {
      "id": 1,
      "frame_number": 0,
      "timestamp_ms": 0.0,
      "x_min": 120, "y_min": 80,
      "x_max": 320, "y_max": 340,
      "width": 200, "height": 260,
      "confidence": 0.95,
      "face_detected": true
    }
  ]
}
```

### 4. WebSocket (Real-Time)
```
WS /ws/video/stream

Send:    { "frame": "<base64_jpeg>" }
Receive: { "frame": "<base64_processed_jpeg>", "roi": {...}, "frame_number": 42 }
```

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Backend Framework | FastAPI 0.104 | Async REST + WebSocket |
| Face Detection | MediaPipe 0.10 | Face detection (NO OpenCV) |
| Image Processing | Pillow 10.1 | ROI drawing (NO OpenCV) |
| Video I/O | PyAV 11.0 | Frame extraction (NO OpenCV) |
| Database | PostgreSQL 15 | ROI data persistence |
| ORM | SQLAlchemy 2.0 | Database abstraction |
| Frontend | React 18 + Vite | UI rendering |
| Containerization | Docker Compose | Multi-service orchestration |
| Testing | pytest + httpx | API and unit tests |

---

## Database Schema

```sql
-- Video processing sessions
CREATE TABLE video_sessions (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(255) UNIQUE NOT NULL,
    filename VARCHAR(255),
    file_path VARCHAR(500),
    file_size INTEGER,
    status VARCHAR(50) DEFAULT 'created',  -- created|processing|completed|failed
    total_frames INTEGER,
    width INTEGER,
    height INTEGER,
    fps FLOAT,
    duration_seconds FLOAT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Per-frame face detection ROI records
CREATE TABLE roi_records (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(255) REFERENCES video_sessions(session_id) ON DELETE CASCADE,
    frame_number INTEGER NOT NULL,
    timestamp_ms FLOAT NOT NULL,
    x_min INTEGER NOT NULL,  -- Left edge of bounding box
    y_min INTEGER NOT NULL,  -- Top edge of bounding box
    x_max INTEGER NOT NULL,  -- Right edge of bounding box
    y_max INTEGER NOT NULL,  -- Bottom edge of bounding box
    confidence FLOAT NOT NULL,
    face_detected INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(session_id, frame_number)
);

CREATE INDEX ix_roi_session_frame ON roi_records(session_id, frame_number);
CREATE INDEX ix_roi_timestamp ON roi_records(timestamp_ms);
```

---

## Testing

```bash
cd backend
pytest -v                          # Run all tests
pytest --cov=app --cov-report=html # With coverage report
pytest tests/test_endpoints.py     # Specific test file
```

### Test Coverage
- ✅ API endpoints (upload, ROI, sessions, health)
- ✅ Input validation (file type, empty file, missing session)
- ✅ Face detection service (edge cases, invalid frames)
- ✅ ROI service (CRUD, pagination)
- ✅ Image processing (encode/decode, ROI drawing)
- ✅ Error handling (404, 400, 500)

---

## Error Handling

| Scenario | Status | Response |
|----------|--------|----------|
| Invalid file type | 400 | `{"error": "Unsupported file type '.txt'"}` |
| Empty file | 400 | `{"error": "Empty file uploaded"}` |
| File too large | 413 | `{"error": "File exceeds maximum size of 100MB"}` |
| Session not found | 404 | `{"error": "Session 'xyz' not found"}` |
| No face detected | 200 | ROI with `face_detected: false` |
| DB error | 500 | `{"error": "Internal server error"}` (no internals leaked) |
| WebSocket invalid JSON | — | `{"error": "Invalid JSON format"}` |

---

## Security

- ✅ Input validation via Pydantic schemas
- ✅ SQL injection prevention (SQLAlchemy ORM)
- ✅ CORS whitelisting
- ✅ File type + size validation
- ✅ Filename sanitization
- ✅ Non-root Docker user
- ✅ Security headers (nginx)
- ✅ Error messages don't leak internals
- ✅ Environment variables for secrets

---

## Project Structure

```
Mega Ai/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entry point
│   │   ├── config.py               # Pydantic settings
│   │   ├── database.py             # SQLAlchemy setup
│   │   ├── models.py               # ORM models
│   │   ├── schemas.py              # Pydantic schemas
│   │   ├── api/
│   │   │   ├── endpoints.py        # REST endpoints
│   │   │   └── websocket.py        # WebSocket handler
│   │   ├── services/
│   │   │   ├── face_detection.py   # MediaPipe integration
│   │   │   ├── image_processing.py # PIL drawing
│   │   │   ├── video_processing.py # PyAV frame extraction
│   │   │   └── roi_service.py      # DB operations
│   │   └── utils/
│   │       ├── errors.py           # Custom exceptions
│   │       └── validators.py       # Input validation
│   ├── tests/
│   │   ├── conftest.py             # Test fixtures
│   │   ├── test_endpoints.py       # API tests
│   │   ├── test_face_detection.py  # Detection tests
│   │   └── test_roi_service.py     # Service tests
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.jsx                 # Main React app
│   │   ├── App.css                 # Component styles
│   │   ├── index.css               # Design system
│   │   ├── components/
│   │   │   ├── VideoStream.jsx     # Video display
│   │   │   └── ROIPanel.jsx        # ROI data panel
│   │   └── services/
│   │       └── api.js              # API + WebSocket client
│   ├── package.json
│   ├── Dockerfile
│   └── nginx.conf
├── docker-compose.yml
├── README.md
├── ARCHITECTURE.md
└── AI_ATTESTATION.md
```

---

## AI Tool Usage Attestation

See [AI_ATTESTATION.md](./AI_ATTESTATION.md) for detailed documentation of AI-assisted development.

---

## License

MIT
