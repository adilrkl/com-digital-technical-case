from typing import Any, Dict

from app.core.config import Settings
from app.core.logging import get_logger
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import TokenResponse, UserResponse
from app.shared.exceptions import (
    AccountDisabledException,
    InvalidCredentialsException,
    TokenExpiredException,
    TokenInvalidException,
)
from app.shared.redis import RedisClient
from app.shared.security import SecurityService

logger = get_logger(__name__)


class AuthService:
    """Application service for registration, login, token rotation, and logout."""

    def __init__(
        self,
        repo: AuthRepository,
        redis: RedisClient,
        security: SecurityService,
        settings: Settings,
    ):
        self.repo = repo
        self.redis = redis
        self.security = security
        self.settings = settings

    async def register(
        self,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
    ) -> UserResponse:
        """Register a new user with hashed password."""
        password_hash = await self.security.hash_password(password)

        user = await self.repo.create_user(
            email=email,
            password_hash=password_hash,
            first_name=first_name,
            last_name=last_name,
        )

        logger.info("user_registered", user_id=user.id, email=email)

        return UserResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )

    async def login(
        self,
        email: str,
        password: str,
        client_ip: str = None,
    ) -> TokenResponse:
        """Authenticate credentials and issue access/refresh tokens."""
        user = await self.repo.get_user_by_email(email)
        if not user:
            raise InvalidCredentialsException()

        is_valid = await self.security.verify_password(password, user.password_hash)
        if not is_valid:
            raise InvalidCredentialsException()

        if not user.is_active:
            raise AccountDisabledException()

        access_token, _, _ = self.security.create_access_token(
            user_id=user.id,
            additional_claims={"role": user.role},
        )
        refresh_token, refresh_jti, family_id, refresh_exp = (
            self.security.create_refresh_token(user_id=user.id)
        )

        await self.repo.save_refresh_token(
            user_id=user.id,
            jti=refresh_jti,
            family_id=family_id,
            expires_at=refresh_exp,
        )

        await self.repo.update_last_login(user.id)

        logger.info(
            "user_logged_in",
            user_id=user.id,
            email=email,
            client_ip=client_ip,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def refresh_tokens(self, refresh_token: str) -> TokenResponse:
        """Rotate refresh token and issue a new access token pair."""
        try:
            payload = self.security.decode_token(refresh_token)
        except (TokenInvalidException, TokenExpiredException):
            raise TokenInvalidException()

        if payload.get("type") != "refresh":
            raise TokenInvalidException()

        jti = payload.get("jti")
        family_id = payload.get("family_id")
        user_id = payload.get("sub")

        stored_token = await self.repo.get_refresh_token_by_jti(jti)
        if not stored_token:
            raise TokenInvalidException()

        if stored_token.is_revoked:
            await self.repo.revoke_token_family(family_id)
            logger.warning(
                "refresh_token_reuse_detected",
                user_id=user_id,
                family_id=family_id,
                jti=jti,
            )
            raise TokenInvalidException()

        user = await self.repo.get_user_by_id(user_id)
        if not user:
            raise TokenInvalidException()

        if not user.is_active:
            raise AccountDisabledException()

        access_token, _, _ = self.security.create_access_token(
            user_id=user_id,
            additional_claims={"role": user.role},
        )
        new_refresh_token, new_refresh_jti, _, refresh_exp = (
            self.security.create_refresh_token(
                user_id=user_id,
                family_id=family_id,
            )
        )

        await self.repo.rotate_refresh_token(
            old_jti=jti,
            new_jti=new_refresh_jti,
            user_id=user_id,
            family_id=family_id,
            expires_at=refresh_exp,
        )

        logger.info(
            "tokens_refreshed",
            user_id=user_id,
            old_jti=jti,
            new_jti=new_refresh_jti,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh_token,
            token_type="bearer",
            expires_in=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def logout(self, current_user: Dict[str, Any]) -> None:
        """Blacklist current access token and revoke outstanding refresh tokens."""
        user_id = current_user["user_id"]
        jti = current_user.get("jti")
        exp = current_user.get("exp")

        if jti and exp:
            ttl = self.security.get_token_remaining_ttl(exp)
            if ttl > 0:
                await self.redis.blacklist_token(jti, ttl)

        await self.repo.revoke_user_tokens(user_id)

        logger.info("user_logged_out", user_id=user_id)
