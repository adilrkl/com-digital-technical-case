from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from app.core.constants import CollectionNames
from app.core.logging import get_logger
from app.modules.auth.models import UserEntity
from app.shared.database import MongoDB

logger = get_logger(__name__)


class UserRepository:
    COLLECTION = CollectionNames.USERS

    def __init__(self, db: MongoDB):
        self.db = db

    def _to_entity(self, doc: dict) -> UserEntity:
        doc["_id"] = str(doc["_id"])
        return UserEntity.model_validate(doc)

    async def get_by_id(self, user_id: str) -> Optional[UserEntity]:
        collection = self.db.get_collection(self.COLLECTION)

        try:
            user = await collection.find_one({"_id": ObjectId(user_id)})
            return self._to_entity(user) if user else None
        except Exception:
            return None

    async def update_profile(
        self,
        user_id: str,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
    ) -> Optional[UserEntity]:
        collection = self.db.get_collection(self.COLLECTION)

        update_fields = {"updated_at": datetime.now(timezone.utc)}

        if first_name is not None:
            update_fields["first_name"] = first_name
        if last_name is not None:
            update_fields["last_name"] = last_name

        try:
            result = await collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {"$set": update_fields},
                return_document=True,
            )
            return self._to_entity(result) if result else None
        except Exception as e:
            logger.error("error_updating_user_profile", error=str(e), user_id=user_id)
            return None
