from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.users.schemas import ProfileResponse
from app.modules.users.service import UserService
from app.shared.auth import get_current_user
from app.shared.dependencies import get_user_service


@pytest.fixture
def mock_user_service():
    return AsyncMock(spec=UserService)


@pytest.fixture
def client(mock_user_service):
    app.dependency_overrides[get_user_service] = lambda: mock_user_service
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "user123"}

    with (
        patch("app.main.init_dependencies", new=AsyncMock()),
        patch("app.main.shutdown_dependencies", new=AsyncMock()),
    ):
        with TestClient(app) as c:
            yield c
    app.dependency_overrides = {}


@pytest.fixture
def profile_response():
    return ProfileResponse(
        id="user123",
        email="test@example.com",
        first_name="Test",
        last_name="User",
        is_active=True,
        created_at="2024-01-01T00:00:00Z",
        updated_at="2024-01-01T00:00:00Z",
        last_login_at=None,
    )


def test_get_profile(client, mock_user_service, profile_response):
    mock_user_service.get_profile.return_value = profile_response

    response = client.get("/api/users/profile")

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"]["id"] == "user123"
    mock_user_service.get_profile.assert_called_once_with(user_id="user123")


def test_update_profile(client, mock_user_service, profile_response):
    profile_response.first_name = "Updated"
    mock_user_service.update_profile.return_value = profile_response

    response = client.put(
        "/api/users/profile", json={"first_name": "Updated", "last_name": "User"}
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["data"]["first_name"] == "Updated"
    mock_user_service.update_profile.assert_called_once_with(
        user_id="user123", first_name="Updated", last_name="User"
    )
