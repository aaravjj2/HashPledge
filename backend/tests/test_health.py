"""Test for health check endpoint."""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint_exists():
    """Health endpoint responds with 200."""
    response = client.get("/api/health")
    assert response.status_code == 200


def test_health_endpoint_structure():
    """Health endpoint returns expected fields."""
    response = client.get("/api/health")
    data = response.json()
    
    assert "status" in data
    assert data["status"] == "ok"
    assert "rpc_connected" in data
    assert "db_path" in data
    assert "fixed_now_unix" in data
    assert "demo_mode" in data
    assert "seed" in data
    
    # Verify types
    assert isinstance(data["rpc_connected"], bool)
    assert isinstance(data["demo_mode"], bool)
