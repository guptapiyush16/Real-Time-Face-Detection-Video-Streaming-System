# Mega AI — Real-Time Face Detection Video Streaming System

A containerised backend API that accepts a video feed, detects faces using **MediaPipe** (no OpenCV), stores ROI data in a database, draws axis-aligned bounding boxes using **PIL**, and streams the annotated result to a **React.js** frontend over **WebSocket** and REST.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Docker Network                           │
│                                                                 │
│  ┌─────────────┐     REST / WS      ┌──────────────────────┐  │
│  │  React.js   │ ◄────────────────► │   FastAPI Backend    │  │
│  │  Frontend   │                    │   (Python 3.11)      │  │
│  │  Port 3000  │                    │   Port 8000          │  │
│  └─────────────┘                    └──────────┬───────────┘  │
│                                                │               │
│                                       ┌────────▼──────────┐   │
│                                       │    PostgreSQL 15   │   │
│                                       │    Port 5432       │   │
│                                       └───────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

**Key design decisions:**
- **No OpenCV** anywhere — face detection via MediaPipe Tasks API, video I/O via PyAV (FFmpeg), drawing via PIL/Pillow
- **WebSocket** for real-time webcam streaming; **MJPEG** stream for uploaded video playback
- **SQLite** for local development; **PostgreSQL** in Docker (swap `DATABASE_URL` in `.env`)

---

## Features

| Feature | Implementation |
|---------|---------------|
| Accept video feed | `POST /api/v1/video/upload` |
| Detect faces (no OpenCV) | MediaPipe `blaze_face_short_range` TFLite model |
| Store ROI in database | SQLAlchemy ORM → SQLite / PostgreSQL |
| Draw bounding box (axis-aligned min bbox) | PIL `ImageDraw.rectangle()` |
| Return processed feed | MJPEG `StreamingResponse` |
| Return ROI data | `GET /api/v1/roi/{session_id}` |
| Real-time webcam streaming | WebSocket `/ws/video/stream` |
| Record & replay annotated session | Browser `MediaRecorder` on canvas stream |
| Download recorded video | `.mp4` / `.webm` download |

---

## Quick Start

### Option 1 — Docker Compose (Recommended for submission review)

```bash
git clone <repo-url>
cd "Mega Ai"

docker compose up --build
```

| Service  | URL |
|----------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |

---

### Option 2 — Local Development (no Docker required)

**Prerequisites:** Python 3.11+, Node.js 18+

#### Backend

```bash
cd backend

# 1. Create virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux / macOS

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment (SQLite for local dev)
copy .env.example .env
# Edit .env: DATABASE_URL=sqlite:///./megaai.db

# 4. Start server
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

#### Frontend

```bash
cd frontend
npm install
npm run dev
# Open http://localhost:5173
```

> **Note:** The frontend dev server defaults to port 8080 for the backend.  
> Docker uses port 8000. Edit `frontend/src/services/api.js` to switch.

---

## API Reference

### REST Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/video/upload` | Upload a video file for face detection |
| `GET` | `/api/v1/video/stream/{session_id}` | Stream processed MJPEG feed with ROI drawn |
| `GET` | `/api/v1/roi/{session_id}` | Get per-frame bounding box data |
| `GET` | `/api/v1/sessions` | List all sessions |
| `GET` | `/api/v1/health` | Health check |
| `GET` | `/docs` | Swagger UI |

### WebSocket

```
WS /ws/video/stream
```

**Client → Server:**
```json
{ "frame": "<base64_jpeg>" }
```

**Server → Client:**
```json
{
  "frame": "<base64_annotated_jpeg>",
  "roi": { "x_min": 154, "y_min": 217, "x_max": 484, "y_max": 547, "confidence": 0.94 },
  "frame_number": 42,
  "session_id": "ws_abc123",
  "timestamp_ms": 1715000000000
}
```

---

## Database Schema

```sql
-- video_sessions
CREATE TABLE video_sessions (
    id              INTEGER PRIMARY KEY,
    session_id      TEXT UNIQUE NOT NULL,   -- e.g. "sess_abc123"
    filename        TEXT,
    file_path       TEXT,
    file_size       INTEGER,
    status          TEXT,                   -- pending / processing / completed / failed
    total_frames    INTEGER,
    width           INTEGER,
    height          INTEGER,
    fps             REAL,
    duration_seconds REAL,
    created_at      DATETIME,
    updated_at      DATETIME
);

-- roi_records  (one row per frame)
CREATE TABLE roi_records (
    id              INTEGER PRIMARY KEY,
    session_id      TEXT REFERENCES video_sessions(session_id) ON DELETE CASCADE,
    frame_number    INTEGER,
    timestamp_ms    REAL,
    x_min           INTEGER,   -- axis-aligned bounding box (pixels)
    y_min           INTEGER,
    x_max           INTEGER,
    y_max           INTEGER,
    confidence      REAL,
    face_detected   INTEGER,   -- 0 or 1
    created_at      DATETIME
);
```

---

## Running Tests

```bash
cd backend
venv\Scripts\activate
pytest tests/ -v
```

Test coverage:
- `test_endpoints.py` — all REST endpoints (upload, stream, ROI, sessions, health)
- `test_face_detection.py` — FaceDetectionService edge cases
- `test_roi_service.py` — ROI database CRUD and image processing

---

## Project Structure

```
Mega Ai/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── endpoints.py      # REST: upload, stream, ROI
│   │   │   └── websocket.py      # WebSocket real-time streaming
│   │   ├── services/
│   │   │   ├── face_detection.py # MediaPipe — NO OpenCV
│   │   │   ├── image_processing.py # PIL drawing — NO OpenCV
│   │   │   ├── video_processing.py # PyAV — NO OpenCV
│   │   │   ├── roi_service.py    # DB persistence
│   │   │   └── blaze_face_short_range.tflite
│   │   ├── utils/
│   │   │   ├── errors.py         # Custom exception hierarchy
│   │   │   └── validators.py
│   │   ├── config.py             # pydantic-settings
│   │   ├── database.py           # SQLAlchemy engine + sessions
│   │   ├── models.py             # ORM models
│   │   ├── schemas.py            # Pydantic request/response schemas
│   │   └── main.py               # FastAPI app entry point
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_endpoints.py
│   │   ├── test_face_detection.py
│   │   └── test_roi_service.py
│   ├── uploads/                  # Uploaded videos (git-ignored)
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env.example
│   └── .env                      # (git-ignored)
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── VideoStream.jsx   # Live camera + upload + recording
│   │   │   └── ROIPanel.jsx      # Real-time ROI data display
│   │   ├── services/api.js       # WebSocket + REST client
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── index.css
│   ├── Dockerfile                # Multi-stage: Node build → nginx
│   ├── nginx.conf
│   └── package.json
├── docker-compose.yml
├── architecture_diagram.png
├── AI_ATTESTATION.md
└── README.md
```

---

## Technology Choices & Constraints

| Requirement | Solution | Why |
|-------------|----------|-----|
| No OpenCV for detection | MediaPipe Tasks API | Official Google face detection, TFLite model |
| No OpenCV for drawing | PIL `ImageDraw.rectangle()` | Pure Python, no native deps |
| No OpenCV for video I/O | PyAV (FFmpeg bindings) | Handles all video formats reliably |
| Containerised | Docker + docker-compose | Single command startup |
| Real-time streaming | WebSocket + canvas | Low-latency browser rendering |
| ROI storage | SQLAlchemy ORM | Swap SQLite ↔ PostgreSQL via env var |

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./megaai.db` | DB connection string |
| `API_VERSION` | `1.0.0` | Reported in API responses |
| `DEBUG` | `true` | SQLAlchemy query logging |
| `CORS_ORIGINS` | `http://localhost:3000,...` | Allowed frontend origins |
| `CONFIDENCE_THRESHOLD` | `0.2` | Min face detection confidence |
| `MAX_UPLOAD_SIZE_MB` | `100` | Upload size limit |
| `UPLOAD_DIR` | `uploads` | Where uploaded videos are stored |

---

## AI Tool Usage

See [`AI_ATTESTATION.md`](./AI_ATTESTATION.md) for full disclosure of where and how AI assistance was used.
