import uuid
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any, Dict, Optional

import bcrypt
from fastapi.concurrency import run_in_threadpool
from jose import JWTError, jwt

from app.core.config import Settings
from app.core.logging import get_logger
from app.shared.exceptions import (
    TokenExpiredException,
    TokenInvalidException,
    TokenRevokedException,
)

if TYPE_CHECKING:
    from app.shared.redis import RedisClient

logger = get_logger(__name__)


class SecurityService:
    def __init__(self, settings: Settings, redis: "RedisClient"):
        self.settings = settings
        self.redis = redis

    async def hash_password(self, password: str) -> str:
        def _hash() -> str:
            salt = bcrypt.gensalt(rounds=self.settings.BCRYPT_ROUNDS)
            return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

        return await run_in_threadpool(_hash)

    async def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        def _verify() -> bool:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"),
                hashed_password.encode("utf-8"),
            )

        return await run_in_threadpool(_verify)

    def create_access_token(
        self,
        user_id: str,
        additional_claims: Optional[Dict[str, Any]] = None,
    ) -> tuple[str, str, datetime]:
        jti = str(uuid.uuid4())
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

        payload = {
            "sub": user_id,
            "jti": jti,
            "type": "access",
            "exp": expires_at,
            "iat": datetime.now(timezone.utc),
            "nbf": datetime.now(timezone.utc),
        }
        if additional_claims:
            payload.update(additional_claims)

        token = jwt.encode(
            payload,
            self.settings.JWT_SECRET,
            algorithm=self.settings.JWT_ALGORITHM,
        )
        return token, jti, expires_at

    def create_refresh_token(
        self,
        user_id: str,
        family_id: Optional[str] = None,
    ) -> tuple[str, str, str, datetime]:
        jti = str(uuid.uuid4())
        family_id = family_id or str(uuid.uuid4())
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

        payload = {
            "sub": user_id,
            "jti": jti,
            "type": "refresh",
            "family_id": family_id,
            "exp": expires_at,
            "iat": datetime.now(timezone.utc),
            "nbf": datetime.now(timezone.utc),
        }

        token = jwt.encode(
            payload,
            self.settings.JWT_SECRET,
            algorithm=self.settings.JWT_ALGORITHM,
        )
        return token, jti, family_id, expires_at

    def decode_token(self, token: str) -> Dict[str, Any]:
        try:
            return jwt.decode(
                token,
                self.settings.JWT_SECRET,
                algorithms=[self.settings.JWT_ALGORITHM],
            )
        except jwt.ExpiredSignatureError:
            raise TokenExpiredException()
        except JWTError:
            raise TokenInvalidException()

    async def validate_access_token(self, token: str) -> Dict[str, Any]:
        payload = self.decode_token(token)

        if payload.get("type") != "access":
            raise TokenInvalidException()

        jti = payload.get("jti")
        if jti and await self.redis.is_token_blacklisted(jti):
            raise TokenRevokedException()

        return payload

    @staticmethod
    def get_token_remaining_ttl(exp: datetime) -> int:
        if isinstance(exp, (int, float)):
            exp = datetime.fromtimestamp(exp, tz=timezone.utc)
        now = datetime.now(timezone.utc)
        remaining = (exp - now).total_seconds()
        return max(0, int(remaining))
