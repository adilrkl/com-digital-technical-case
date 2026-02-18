import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.modules.analytics.service import AnalyticsService
from app.shared.dependencies import get_analytics_service
from app.shared.rate_limit import get_rate_limiter

@pytest.fixture
def mock_analytics_service():
    return AsyncMock(spec=AnalyticsService)

@pytest.fixture
def client(mock_analytics_service):
    app.dependency_overrides[get_analytics_service] = lambda: mock_analytics_service
    
    mock_limiter = AsyncMock()
    mock_limiter.check = AsyncMock()
    app.dependency_overrides[get_rate_limiter] = lambda: mock_limiter
    
    with patch("app.main.init_dependencies", new=AsyncMock()), \
         patch("app.main.shutdown_dependencies", new=AsyncMock()):
        with TestClient(app) as c:
            yield c
    app.dependency_overrides = {}

def test_get_category_density(client, mock_analytics_service):
    expected_data = {
        "total_items": 100,
        "categories": [{"category": "A", "count": 50, "percentage": 50.0}]
    }
    mock_analytics_service.get_category_density.return_value = expected_data
    
    response = client.get("/api/items/analytics/category-density")
    
    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"] == expected_data
