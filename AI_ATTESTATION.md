# AI Tool Usage Attestation

## Overview

This project was developed with assistance from AI coding tools. Below is a transparent account of where and how AI was used throughout the development process.

## Tools Used

| Tool | Version | Usage |
|------|---------|-------|
| Antigravity (Google DeepMind) | Claude Opus 4.6 | Primary AI assistant for code generation and architecture |

## AI-Assisted Areas

### 1. Architecture & Design (Heavy AI Assistance)
- **System architecture**: AI helped design the layered architecture (API → Services → Database)
- **Database schema**: AI suggested the two-table schema (video_sessions + roi_records) with proper indexes and constraints
- **API contract design**: AI helped design the REST endpoint schemas and WebSocket protocol

### 2. Backend Code (Moderate AI Assistance)
- **FastAPI scaffolding**: App setup, middleware, router configuration
- **MediaPipe integration**: Initial face detection pattern (adapted with custom error handling)
- **PIL drawing**: ROI rectangle rendering approach
- **PyAV video I/O**: Frame extraction pattern (replacing OpenCV)
- **SQLAlchemy models**: ORM model definitions with relationships
- **Error handling**: Exception hierarchy and global handlers

### 3. Frontend Code (Moderate AI Assistance)
- **React component structure**: Component decomposition (VideoStream, ROIPanel)
- **WebSocket client**: Connection management and frame protocol
- **CSS design system**: Custom properties, glassmorphism theme

### 4. Infrastructure (Light AI Assistance)
- **Docker configuration**: Multi-stage builds, compose orchestration
- **Nginx config**: Reverse proxy and WebSocket proxy setup

### 5. Testing (Moderate AI Assistance)
- **Test structure**: Fixture setup, test database isolation
- **Test cases**: Edge case identification and test implementations

## Human-Driven Decisions

The following decisions were made by the developer, not AI:
- Choice to use **MediaPipe** over dlib/MTCNN for face detection
- Choice of **PyAV** over imageio for video I/O (to avoid OpenCV dependency)
- **PostgreSQL** as the production database
- **Vite + React** for the frontend (over Create React App)
- **MJPEG + WebSocket** dual streaming approach
- Project structure and file organization
- Git commit strategy and branching

## Verification

All AI-generated code was:
1. **Reviewed** for correctness and security
2. **Modified** to match project requirements (especially the no-OpenCV constraint)
3. **Tested** via the pytest test suite
4. **Validated** by running the full Docker Compose stack

## Inline Annotations

AI-assisted sections in the code are marked with comments:
```python
# AI-assisted: [description of what AI helped with]
```

These annotations appear in:
- `backend/app/services/face_detection.py` — MediaPipe integration pattern
- `backend/app/services/image_processing.py` — PIL drawing patterns
- `backend/app/services/video_processing.py` — PyAV frame iteration
- `backend/app/api/websocket.py` — WebSocket protocol design
