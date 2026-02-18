import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock

from app.core.config import Settings
from app.modules.auth.service import AuthService
from app.modules.auth.models import UserEntity, RefreshTokenEntity
from app.modules.auth.schemas import TokenResponse, UserResponse
from app.shared.exceptions import (
    InvalidCredentialsException,
    AccountDisabledException,
    TokenInvalidException,
    DuplicateEmailException,
)


@pytest.fixture
def mock_settings():
    return Settings(
        APP_NAME="Test API",
        APP_ENV="testing",
        MONGO_URI="mongodb://localhost:27017",
        MONGO_DB_NAME="test_db",
        REDIS_URL="redis://localhost:6379",
        JWT_SECRET="test-secret-key",
        JWT_ALGORITHM="HS256",
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
        REFRESH_TOKEN_EXPIRE_DAYS=7,
        BCRYPT_ROUNDS=4,
        RATE_LIMIT_LOGIN_PER_MINUTE=5,
        LOG_LEVEL="DEBUG",
    )


@pytest.fixture
def mock_repo():
    return AsyncMock()


@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    redis.blacklist_token = AsyncMock(return_value=True)
    redis.is_token_blacklisted = AsyncMock(return_value=False)
    return redis


@pytest.fixture
def mock_security():
    security = MagicMock()
    security.hash_password = AsyncMock(return_value="hashed_password")
    security.verify_password = AsyncMock(return_value=True)
    security.create_access_token = MagicMock(
        return_value=("access_token", "access_jti", datetime.now(timezone.utc) + timedelta(minutes=15))
    )
    security.create_refresh_token = MagicMock(
        return_value=("refresh_token", "refresh_jti", "family_id", datetime.now(timezone.utc) + timedelta(days=7))
    )
    security.decode_token = MagicMock(return_value={
        "sub": "user_id",
        "jti": "token_jti",
        "type": "refresh",
        "family_id": "family_id",
    })
    security.get_token_remaining_ttl = MagicMock(return_value=900)
    return security


@pytest.fixture
def auth_service(mock_repo, mock_redis, mock_security, mock_settings):
    return AuthService(
        repo=mock_repo,
        redis=mock_redis,
        security=mock_security,
        settings=mock_settings,
    )


def make_user_entity(
    user_id: str = "user_id_123",
    email: str = "test@example.com",
    is_active: bool = True,
) -> UserEntity:
    now = datetime.now(timezone.utc)
    return UserEntity(
        _id=user_id,
        email=email,
        password_hash="hashed_password",
        first_name="Test",
        last_name="User",
        is_active=is_active,
        created_at=now,
        updated_at=now,
    )


def make_token_entity(
    jti: str = "token_jti",
    revoked: bool = False,
) -> RefreshTokenEntity:
    now = datetime.now(timezone.utc)
    return RefreshTokenEntity(
        _id="token_id",
        user_id="user_id",
        jti=jti,
        family_id="family_id",
        issued_at=now,
        expires_at=now + timedelta(days=7),
        revoked_at=now if revoked else None,
    )


class TestRegister:
    @pytest.mark.asyncio
    async def test_register_success(self, auth_service, mock_repo, mock_security):
        mock_repo.create_user.return_value = make_user_entity()

        result = await auth_service.register(
            email="test@example.com",
            password="SecurePass123",
            first_name="Test",
            last_name="User",
        )

        assert isinstance(result, UserResponse)
        assert result.email == "test@example.com"
        mock_security.hash_password.assert_called_once_with("SecurePass123")
        mock_repo.create_user.assert_called_once()

    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, auth_service, mock_repo):
        mock_repo.create_user.side_effect = DuplicateEmailException()

        with pytest.raises(DuplicateEmailException):
            await auth_service.register(
                email="existing@example.com",
                password="SecurePass123",
                first_name="Test",
                last_name="User",
            )


class TestLogin:
    @pytest.mark.asyncio
    async def test_login_success(self, auth_service, mock_repo, mock_redis, mock_security):
        mock_repo.get_user_by_email.return_value = make_user_entity()

        result = await auth_service.login(
            email="test@example.com",
            password="SecurePass123",
            client_ip="127.0.0.1",
        )

        assert isinstance(result, TokenResponse)
        assert result.access_token == "access_token"
        assert result.refresh_token == "refresh_token"
        mock_repo.save_refresh_token.assert_called_once()
        mock_repo.update_last_login.assert_called_once()

    @pytest.mark.asyncio
    async def test_login_invalid_email(self, auth_service, mock_repo):
        mock_repo.get_user_by_email.return_value = None

        with pytest.raises(InvalidCredentialsException):
            await auth_service.login(
                email="nonexistent@example.com",
                password="SecurePass123",
            )

    @pytest.mark.asyncio
    async def test_login_invalid_password(self, auth_service, mock_repo, mock_security):
        mock_repo.get_user_by_email.return_value = make_user_entity()
        mock_security.verify_password.return_value = False

        with pytest.raises(InvalidCredentialsException):
            await auth_service.login(
                email="test@example.com",
                password="WrongPassword",
            )

    @pytest.mark.asyncio
    async def test_login_inactive_user(self, auth_service, mock_repo, mock_security):
        mock_repo.get_user_by_email.return_value = make_user_entity(is_active=False)

        with pytest.raises(AccountDisabledException):
            await auth_service.login(
                email="test@example.com",
                password="SecurePass123",
            )


class TestRefreshTokens:
    @pytest.mark.asyncio
    async def test_refresh_success(self, auth_service, mock_repo, mock_security):
        mock_repo.get_refresh_token_by_jti.return_value = make_token_entity()
        mock_repo.get_user_by_id.return_value = make_user_entity(user_id="user_id")

        result = await auth_service.refresh_tokens("valid_refresh_token")

        assert isinstance(result, TokenResponse)
        mock_repo.rotate_refresh_token.assert_called_once()

    @pytest.mark.asyncio
    async def test_refresh_invalid_token(self, auth_service, mock_security):
        mock_security.decode_token.side_effect = TokenInvalidException()

        with pytest.raises(TokenInvalidException):
            await auth_service.refresh_tokens("invalid_token")

    @pytest.mark.asyncio
    async def test_refresh_token_not_found(self, auth_service, mock_repo):
        mock_repo.get_refresh_token_by_jti.return_value = None

        with pytest.raises(TokenInvalidException):
            await auth_service.refresh_tokens("unknown_token")

    @pytest.mark.asyncio
    async def test_refresh_reuse_detection(self, auth_service, mock_repo):
        mock_repo.get_refresh_token_by_jti.return_value = make_token_entity(revoked=True)

        with pytest.raises(TokenInvalidException):
            await auth_service.refresh_tokens("reused_token")

        mock_repo.revoke_token_family.assert_called_once_with("family_id")


class TestLogout:
    @pytest.mark.asyncio
    async def test_logout_success(self, auth_service, mock_repo, mock_redis, mock_security):
        current_user = {
            "user_id": "user_id_123",
            "jti": "access_jti",
            "exp": (datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp(),
        }

        await auth_service.logout(current_user)

        mock_redis.blacklist_token.assert_called_once()
        mock_repo.revoke_user_tokens.assert_called_once_with("user_id_123")

    @pytest.mark.asyncio
    async def test_logout_without_jti(self, auth_service, mock_repo, mock_redis):
        current_user = {
            "user_id": "user_id_123",
            "jti": None,
            "exp": None,
        }

        await auth_service.logout(current_user)

        mock_redis.blacklist_token.assert_not_called()
        mock_repo.revoke_user_tokens.assert_called_once()
