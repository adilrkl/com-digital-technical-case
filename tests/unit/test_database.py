from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pymongo.errors import ConnectionFailure

from app.shared.database import MongoDB


@pytest.fixture
def mock_motor_client():
    with patch("app.shared.database.AsyncIOMotorClient") as mock:
        client_instance = AsyncMock()
        mock.return_value = client_instance
        yield client_instance


@pytest.fixture
def mongodb():
    return MongoDB("mongodb://localhost:27017", "test_db")


@pytest.mark.asyncio
async def test_connect_success(mongodb, mock_motor_client):
    mock_motor_client.admin.command.return_value = {"ok": 1}
    mock_motor_client.admin.command.side_effect = [
        {"ok": 1},
        {"setName": "rs0"},
    ]

    await mongodb.connect()

    assert mongodb.client is not None
    assert mongodb.database is not None
    assert mongodb.supports_transactions is True


@pytest.mark.asyncio
async def test_connect_failure(mongodb, mock_motor_client):
    mock_motor_client.admin.command.side_effect = ConnectionFailure(
        "Connection refused"
    )

    with pytest.raises(ConnectionFailure):
        await mongodb.connect()


@pytest.mark.asyncio
async def test_disconnect(mongodb, mock_motor_client):
    await mongodb.connect()

    await mongodb.disconnect()

    assert mongodb.client is None
    assert mongodb.database is None
    mock_motor_client.close.assert_called_once()


@pytest.mark.asyncio
async def test_is_healthy(mongodb, mock_motor_client):
    assert await mongodb.is_healthy() is False

    await mongodb.connect()
    mock_motor_client.admin.command.return_value = {"ok": 1}
    assert await mongodb.is_healthy() is True

    mock_motor_client.admin.command.side_effect = Exception("Error")
    assert await mongodb.is_healthy() is False


def test_get_collection(mongodb, mock_motor_client):
    with pytest.raises(RuntimeError):
        mongodb.get_collection("items")

    mongodb.client = mock_motor_client
    mongodb.database = MagicMock()

    collection = mongodb.get_collection("items")
    assert collection is not None
    mongodb.database.__getitem__.assert_called_with("items")
