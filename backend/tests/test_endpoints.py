"""
API Endpoint Tests

Tests for the three core endpoints plus supporting routes.
"""

import io
import pytest
from unittest.mock import patch, MagicMock


class TestRootEndpoint:
    """Test the root endpoint."""

    def test_root_returns_service_info(self, client):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "Mega AI"
        assert "endpoints" in data
        assert "upload_video" in data["endpoints"]

    def test_root_contains_all_endpoints(self, client):
        response = client.get("/")
        endpoints = response.json()["endpoints"]
        assert "upload_video" in endpoints
        assert "stream_video" in endpoints
        assert "roi_data" in endpoints
        assert "websocket" in endpoints


class TestHealthEndpoint:
    """Test the health check endpoint."""

    def test_health_check(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ("healthy", "degraded")
        assert "database" in data
        assert "version" in data


class TestVideoUpload:
    """Test the video upload endpoint."""

    def test_upload_no_file(self, client):
        response = client.post("/api/v1/video/upload")
        assert response.status_code == 422  # Validation error

    def test_upload_invalid_extension(self, client):
        file_content = b"fake video content"
        response = client.post(
            "/api/v1/video/upload",
            files={"file": ("test.txt", io.BytesIO(file_content), "text/plain")},
        )
        assert response.status_code == 400
        assert "Unsupported file type" in response.json()["detail"]

    def test_upload_empty_file(self, client):
        response = client.post(
            "/api/v1/video/upload",
            files={"file": ("test.mp4", io.BytesIO(b""), "video/mp4")},
        )
        assert response.status_code == 400
        assert "Empty file" in response.json()["detail"]

    def test_upload_valid_video(self, client):
        # Minimal valid file (won't actually play, but tests the upload flow)
        file_content = b"fake but non-empty video content for testing"
        response = client.post(
            "/api/v1/video/upload",
            files={"file": ("test.mp4", io.BytesIO(file_content), "video/mp4")},
        )
        assert response.status_code == 201
        data = response.json()
        assert "video_id" in data
        assert "session_id" in data
        assert data["filename"] == "test.mp4"
        assert data["session_id"].startswith("sess_")


class TestROIEndpoint:
    """Test the ROI data endpoint."""

    def test_roi_session_not_found(self, client):
        response = client.get("/api/v1/roi/nonexistent_session")
        assert response.status_code == 404

    def test_roi_after_upload(self, client):
        # Upload a video first
        file_content = b"fake video content for roi test"
        upload_resp = client.post(
            "/api/v1/video/upload",
            files={"file": ("test.mp4", io.BytesIO(file_content), "video/mp4")},
        )
        session_id = upload_resp.json()["session_id"]

        # Get ROI data (should be empty since no processing happened)
        roi_resp = client.get(f"/api/v1/roi/{session_id}")
        assert roi_resp.status_code == 200
        data = roi_resp.json()
        assert data["session_id"] == session_id
        assert data["total_records"] == 0
        assert data["roi_records"] == []


class TestStreamEndpoint:
    """Test the video stream endpoint."""

    def test_stream_session_not_found(self, client):
        response = client.get("/api/v1/video/stream/nonexistent_session")
        assert response.status_code == 404

    def test_stream_file_missing(self, client):
        # Upload a video, then delete the file, then try to stream
        file_content = b"temporary video content"
        upload_resp = client.post(
            "/api/v1/video/upload",
            files={"file": ("test.mp4", io.BytesIO(file_content), "video/mp4")},
        )
        session_id = upload_resp.json()["session_id"]

        # Delete the uploaded file to simulate missing file
        import os
        from pathlib import Path
        uploads = Path("uploads")
        for f in uploads.glob(f"{session_id}*"):
            os.unlink(f)

        response = client.get(f"/api/v1/video/stream/{session_id}")
        assert response.status_code == 404


class TestSessionsEndpoint:
    """Test the sessions list endpoint."""

    def test_list_sessions_empty(self, client):
        response = client.get("/api/v1/sessions")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["sessions"] == []

    def test_list_sessions_after_upload(self, client):
        # Upload a video
        file_content = b"video content for sessions test"
        client.post(
            "/api/v1/video/upload",
            files={"file": ("test.mp4", io.BytesIO(file_content), "video/mp4")},
        )

        response = client.get("/api/v1/sessions")
        data = response.json()
        assert data["total"] == 1
        assert len(data["sessions"]) == 1
        assert data["sessions"][0]["filename"] == "test.mp4"

    def test_list_sessions_pagination(self, client):
        response = client.get("/api/v1/sessions?limit=5&offset=0")
        assert response.status_code == 200
