# AI Tool Usage Attestation

**Project:** Mega AI — Real-Time Face Detection Video Streaming System  
**Developer:** [Your Name]  
**Date:** May 2026

---

## Overview

This project was developed with assistance from AI coding tools as permitted by the task brief. This document provides full, transparent disclosure of where and how AI was used throughout development.

---

## Tools Used

| Tool | Usage Area |
|------|-----------|
| **Antigravity (Google DeepMind)** | Primary development assistant — architecture, code generation, debugging |

---

## Detailed AI Contributions

### 1. Initial Architecture Design
- **What AI did:** Proposed the three-container Docker architecture (PostgreSQL + FastAPI + React/nginx), the two-table database schema, and the service-layer pattern separating concerns (face detection, image processing, ROI persistence, video processing).
- **Human decision:** Confirmed the no-OpenCV constraint was enforced throughout; decided on SQLite fallback for local development.

### 2. MediaPipe Integration (face_detection.py)
- **What AI did:** Identified that `mediapipe.solutions` API is not available on Python 3.13, and switched to the newer `mediapipe.tasks` API with the `blaze_face_short_range.tflite` model. Generated the initial detector setup and bounding box coordinate extraction code.
- **Human review:** Verified the model was correctly loaded, tested detection on real images, and confirmed axis-aligned bounding box output matched requirements.
- **Key fix:** AI diagnosed a non-contiguous numpy array bug (`np.ascontiguousarray`) that was silently failing detection.

### 3. PIL Drawing (image_processing.py)
- **What AI did:** Generated the `draw_roi()` method using `ImageDraw.rectangle()` and `draw.textbbox()` for the confidence label. Ensured zero OpenCV dependency.
- **Human review:** Verified output visually; confirmed label placement and box styling.

### 4. PyAV Video I/O (video_processing.py)
- **What AI did:** Generated the frame iteration pattern using `av.open()`, `container.demux()`, and `frame.to_ndarray(format='rgb24')` as a replacement for `cv2.VideoCapture`.
- **Human review:** Tested with MP4, confirmed RGB output matched PIL expectations.

### 5. FastAPI REST Endpoints (endpoints.py)
- **What AI did:** Scaffolded the three core endpoints (upload, stream, ROI), MJPEG `StreamingResponse`, file validation, session management, and error handling.
- **Human contribution:** Added frame-skip logic and 15fps cap to fix upload video lag; added last-known-ROI carry-forward for smooth bounding box display.

### 6. WebSocket Handler (websocket.py)
- **What AI did:** Generated the base64 frame receive/process/respond loop and session lifecycle management.
- **Human contribution:** Diagnosed and fixed the stale-closure bug where `isRecordingRef` was `false` during the animation loop, causing zero frames to be transmitted.

### 7. React Frontend (VideoStream.jsx, ROIPanel.jsx, App.jsx)
- **What AI did:** Generated all React component scaffolding, the WebSocket client class, the camera permission flow, and the UI styling system.
- **Human contribution:** 
  - Identified and fixed the `facingMode: 'user'` issue causing wrong camera selection on Windows laptops; implemented device enumeration with built-in camera auto-detection.
  - Fixed the canvas mount/unmount bug where `captureStream()` grabbed the wrong element; restructured to keep canvas always in DOM with CSS toggling.
  - Chose to add `MediaRecorder` for recording playback and MP4 download.

### 8. Debugging & Troubleshooting
- **What AI did:** Analysed backend logs, identified `session=None, frames=0` as the stale-closure root cause, suggested test scripts for validating face detection independently.
- **Human contribution:** Executed tests, confirmed real-image detection at 94% confidence, approved fixes.

---

## What AI Did NOT Do

- **Hardware setup:** Camera device selection debugging was driven by the user noticing wrong camera was selected.
- **Product decisions:** The record-and-playback feature, camera picker dropdown, and MP4 download were user-specified requirements.
- **Final validation:** All features were confirmed working by the user running the application.

---

## Summary

AI assistance significantly accelerated development — particularly in generating boilerplate, identifying Python 3.13 API compatibility issues, and debugging complex async/ref bugs. All AI-generated code was reviewed, tested, and modified by the developer. The core architectural constraints (no OpenCV, axis-aligned bounding box, proper containerisation) were human-enforced throughout.
