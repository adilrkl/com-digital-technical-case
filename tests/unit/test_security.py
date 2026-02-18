"""
Unit tests for security utilities.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.shared.security import SecurityService


@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    redis.is_token_blacklisted = AsyncMock(return_value=False)
    return redis


@pytest.fixture
def mock_settings():
    return Settings(
        APP_NAME="Test API",
        APP_ENV="testing",
        MONGO_URI="mongodb://localhost:27017",
        MONGO_DB_NAME="test_db",
        REDIS_URL="redis://localhost:6379",
        JWT_SECRET="test-secret-key-for-testing-only",
        JWT_ALGORITHM="HS256",
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
        REFRESH_TOKEN_EXPIRE_DAYS=7,
        BCRYPT_ROUNDS=4,
        RATE_LIMIT_LOGIN_PER_MINUTE=100,
        LOG_LEVEL="DEBUG",
    )


@pytest.fixture
def security_service(mock_settings, mock_redis):
    return SecurityService(settings=mock_settings, redis=mock_redis)


class TestPasswordHashing:
    @pytest.mark.asyncio
    async def test_hash_password(self, security_service):
        password = "TestPassword123"
        hashed = await security_service.hash_password(password)

        assert hashed != password
        assert hashed.startswith("$2b$")

    @pytest.mark.asyncio
    async def test_verify_password_success(self, security_service):
        password = "TestPassword123"
        hashed = await security_service.hash_password(password)

        is_valid = await security_service.verify_password(password, hashed)
        assert is_valid is True

    @pytest.mark.asyncio
    async def test_verify_password_failure(self, security_service):
        password = "TestPassword123"
        wrong_password = "WrongPassword456"
        hashed = await security_service.hash_password(password)

        is_valid = await security_service.verify_password(wrong_password, hashed)
        assert is_valid is False


class TestJWTTokens:
    def test_create_access_token(self, security_service):
        user_id = "test_user_123"
        token, jti, expires_at = security_service.create_access_token(user_id)

        assert token is not None
        assert jti is not None
        assert expires_at > datetime.now(timezone.utc)

    def test_create_refresh_token(self, security_service):
        user_id = "test_user_123"
        token, jti, family_id, expires_at = security_service.create_refresh_token(
            user_id
        )

        assert token is not None
        assert jti is not None
        assert family_id is not None
        assert expires_at > datetime.now(timezone.utc)

    def test_create_refresh_token_with_family(self, security_service):
        user_id = "test_user_123"
        existing_family = "family_123"
        token, jti, family_id, expires_at = security_service.create_refresh_token(
            user_id,
            family_id=existing_family,
        )

        assert family_id == existing_family

    def test_decode_access_token(self, security_service):
        user_id = "test_user_123"
        token, jti, expires_at = security_service.create_access_token(user_id)

        payload = security_service.decode_token(token)

        assert payload["sub"] == user_id
        assert payload["jti"] == jti
        assert payload["type"] == "access"

    def test_decode_refresh_token(self, security_service):
        user_id = "test_user_123"
        token, jti, family_id, expires_at = security_service.create_refresh_token(
            user_id
        )

        payload = security_service.decode_token(token)

        assert payload["sub"] == user_id
        assert payload["jti"] == jti
        assert payload["family_id"] == family_id
        assert payload["type"] == "refresh"

    def test_decode_invalid_token(self, security_service):
        from app.shared.exceptions import TokenInvalidException

        with pytest.raises(TokenInvalidException):
            security_service.decode_token("invalid_token")

    @pytest.mark.asyncio
    async def test_validate_access_token(self, security_service, mock_redis):
        user_id = "test_user_123"
        token, jti, expires_at = security_service.create_access_token(user_id)

        payload = await security_service.validate_access_token(token)

        assert payload["sub"] == user_id
        mock_redis.is_token_blacklisted.assert_called_once_with(jti)

    @pytest.mark.asyncio
    async def test_validate_blacklisted_token(self, security_service, mock_redis):
        from app.shared.exceptions import TokenRevokedException

        user_id = "test_user_123"
        token, jti, expires_at = security_service.create_access_token(user_id)

        mock_redis.is_token_blacklisted.return_value = True

        with pytest.raises(TokenRevokedException):
            await security_service.validate_access_token(token)

    @pytest.mark.asyncio
    async def test_validate_refresh_token_type_fails(self, security_service):
        from app.shared.exceptions import TokenInvalidException

        user_id = "test_user_123"
        token, jti, family_id, expires_at = security_service.create_refresh_token(
            user_id
        )

        with pytest.raises(TokenInvalidException):
            await security_service.validate_access_token(token)

    def test_get_token_remaining_ttl(self):
        future_exp = datetime.now(timezone.utc) + timedelta(minutes=10)
        ttl = SecurityService.get_token_remaining_ttl(future_exp)

        assert 590 <= ttl <= 600  # Allow small variance

    def test_get_token_remaining_ttl_expired(self):
        past_exp = datetime.now(timezone.utc) - timedelta(minutes=10)
        ttl = SecurityService.get_token_remaining_ttl(past_exp)

        assert ttl == 0

    def test_get_token_remaining_ttl_timestamp(self):
        future_exp = (datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()
        ttl = SecurityService.get_token_remaining_ttl(future_exp)

        assert 290 <= ttl <= 300
