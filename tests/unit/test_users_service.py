from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from app.modules.auth.models import UserEntity
from app.modules.users.service import UserService
from app.shared.exceptions import UserNotFoundException


@pytest.fixture
def mock_repo():
    return AsyncMock()


@pytest.fixture
def service(mock_repo):
    return UserService(repo=mock_repo)


@pytest.fixture
def user_entity():
    return UserEntity(
        id="user123",
        email="test@example.com",
        first_name="Test",
        last_name="User",
        password_hash="hashed_password",
        is_active=True,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


@pytest.mark.asyncio
async def test_get_profile_success(service, mock_repo, user_entity):
    mock_repo.get_by_id.return_value = user_entity

    result = await service.get_profile("user123")

    assert result.id == "user123"
    assert result.email == "test@example.com"
    mock_repo.get_by_id.assert_called_once_with("user123")


@pytest.mark.asyncio
async def test_get_profile_not_found(service, mock_repo):
    mock_repo.get_by_id.return_value = None

    with pytest.raises(UserNotFoundException):
        await service.get_profile("user123")


@pytest.mark.asyncio
async def test_update_profile_success(service, mock_repo, user_entity):
    updated_user = user_entity
    updated_user.first_name = "Updated"
    mock_repo.update_profile.return_value = updated_user

    result = await service.update_profile("user123", first_name="Updated")

    assert result.first_name == "Updated"
    mock_repo.update_profile.assert_called_once_with(
        user_id="user123", first_name="Updated", last_name=None
    )


@pytest.mark.asyncio
async def test_update_profile_not_found(service, mock_repo):
    mock_repo.update_profile.return_value = None

    with pytest.raises(UserNotFoundException):
        await service.update_profile("user123", first_name="Updated")
