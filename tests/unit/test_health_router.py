import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.modules.health.service import HealthService
from app.shared.dependencies import get_health_service

@pytest.fixture
def mock_health_service():
    return AsyncMock(spec=HealthService)

@pytest.fixture
def client(mock_health_service):
    app.dependency_overrides[get_health_service] = lambda: mock_health_service
    with patch("app.main.init_dependencies", new=AsyncMock()), \
         patch("app.main.shutdown_dependencies", new=AsyncMock()):
        with TestClient(app) as c:
            yield c
    app.dependency_overrides = {}

def test_liveness(client, mock_health_service):
    mock_health_service.check_liveness.return_value = {"status": "ok"}
    
    response = client.get("/health/live")
    
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": None}

def test_readiness_ready(client, mock_health_service):
    mock_health_service.check_readiness.return_value = {
        "status": "ready",
        "checks": {"db": "ok", "redis": "ok"}
    }
    
    response = client.get("/health/ready")
    
    assert response.status_code == 200
    assert response.json()["status"] == "ready"

def test_readiness_not_ready(client, mock_health_service):
    mock_health_service.check_readiness.return_value = {
        "status": "not_ready",
        "checks": {"db": "failed", "redis": "ok"}
    }
    
    response = client.get("/health/ready")
    
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
