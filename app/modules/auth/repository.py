from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClientSession
from pymongo.errors import DuplicateKeyError

from app.core.logging import get_logger
from app.modules.auth.models import RefreshTokenEntity, UserEntity
from app.shared.database import MongoDB
from app.shared.exceptions import DuplicateEmailException

logger = get_logger(__name__)


class AuthRepository:
    USERS_COLLECTION = "users"
    TOKENS_COLLECTION = "refresh_tokens"

    def __init__(self, db: MongoDB):
        self.db = db

    async def create_user(
        self,
        email: str,
        password_hash: str,
        first_name: str,
        last_name: str,
    ) -> UserEntity:
        collection = self.db.get_collection(self.USERS_COLLECTION)
        normalized_email = email.lower()

        existing_user = await collection.find_one(
            {"email": normalized_email}, {"_id": 1}
        )
        if existing_user:
            raise DuplicateEmailException()

        now = datetime.now(timezone.utc)
        user_doc = {
            "email": normalized_email,
            "password_hash": password_hash,
            "first_name": first_name,
            "last_name": last_name,
            "role": "user",
            "is_active": True,
            "created_at": now,
            "updated_at": now,
            "last_login_at": None,
        }

        try:
            result = await collection.insert_one(user_doc)
            user_doc["_id"] = str(result.inserted_id)
            return UserEntity.model_validate(user_doc)
        except DuplicateKeyError:
            raise DuplicateEmailException()

    async def get_user_by_email(self, email: str) -> Optional[UserEntity]:
        """Fetch one user by normalized email."""
        collection = self.db.get_collection(self.USERS_COLLECTION)
        user = await collection.find_one({"email": email.lower()})
        if user:
            user["_id"] = str(user["_id"])
            return UserEntity.model_validate(user)
        return None

    async def get_user_by_id(self, user_id: str) -> Optional[UserEntity]:
        collection = self.db.get_collection(self.USERS_COLLECTION)
        try:
            user = await collection.find_one({"_id": ObjectId(user_id)})
            if user:
                user["_id"] = str(user["_id"])
                return UserEntity.model_validate(user)
            return None
        except Exception:
            return None

    async def update_last_login(self, user_id: str) -> None:
        collection = self.db.get_collection(self.USERS_COLLECTION)
        await collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"last_login_at": datetime.now(timezone.utc)}},
        )

    async def save_refresh_token(
        self,
        user_id: str,
        jti: str,
        family_id: str,
        expires_at: datetime,
        session: Optional[AsyncIOMotorClientSession] = None,
    ) -> RefreshTokenEntity:
        """Persist refresh token metadata."""
        collection = self.db.get_collection(self.TOKENS_COLLECTION)

        token_doc = {
            "user_id": user_id,
            "jti": jti,
            "family_id": family_id,
            "issued_at": datetime.now(timezone.utc),
            "expires_at": expires_at,
            "revoked_at": None,
            "replaced_by": None,
        }

        result = await collection.insert_one(token_doc, session=session)
        token_doc["_id"] = str(result.inserted_id)
        return RefreshTokenEntity.model_validate(token_doc)

    async def get_refresh_token_by_jti(self, jti: str) -> Optional[RefreshTokenEntity]:
        collection = self.db.get_collection(self.TOKENS_COLLECTION)
        token = await collection.find_one({"jti": jti})
        if token:
            token["_id"] = str(token["_id"])
            return RefreshTokenEntity.model_validate(token)
        return None

    async def revoke_refresh_token(
        self,
        jti: str,
        replaced_by: Optional[str] = None,
        session: Optional[AsyncIOMotorClientSession] = None,
    ) -> None:
        """Revoke one refresh token and optionally link replacement JTI."""
        collection = self.db.get_collection(self.TOKENS_COLLECTION)

        update_data = {"revoked_at": datetime.now(timezone.utc)}
        if replaced_by:
            update_data["replaced_by"] = replaced_by

        await collection.update_one(
            {"jti": jti}, {"$set": update_data}, session=session
        )

    async def rotate_refresh_token(
        self,
        old_jti: str,
        new_jti: str,
        user_id: str,
        family_id: str,
        expires_at: datetime,
    ) -> RefreshTokenEntity:
        """Atomically revoke old refresh token and store the new one."""
        async with self.db.transaction() as session:
            await self.revoke_refresh_token(
                old_jti, replaced_by=new_jti, session=session
            )
            return await self.save_refresh_token(
                user_id=user_id,
                jti=new_jti,
                family_id=family_id,
                expires_at=expires_at,
                session=session,
            )

    async def revoke_token_family(self, family_id: str) -> int:
        """Revoke all active tokens in a token family (reuse-detection flow)."""
        collection = self.db.get_collection(self.TOKENS_COLLECTION)

        result = await collection.update_many(
            {"family_id": family_id, "revoked_at": None},
            {"$set": {"revoked_at": datetime.now(timezone.utc)}},
        )

        if result.modified_count > 0:
            logger.warning(
                "token_family_revoked_due_to_reuse_detection",
                family_id=family_id,
                revoked_count=result.modified_count,
            )

        return result.modified_count

    async def revoke_user_tokens(self, user_id: str) -> int:
        """Revoke all active refresh tokens belonging to a user."""
        collection = self.db.get_collection(self.TOKENS_COLLECTION)

        result = await collection.update_many(
            {"user_id": user_id, "revoked_at": None},
            {"$set": {"revoked_at": datetime.now(timezone.utc)}},
        )

        return result.modified_count
