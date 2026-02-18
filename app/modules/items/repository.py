from datetime import datetime, timezone
from typing import List, Optional, Tuple

from bson import ObjectId

from app.core.constants import CollectionNames
from app.core.logging import get_logger
from app.modules.items.models import ItemEntity
from app.shared.database import MongoDB

logger = get_logger(__name__)


class ItemRepository:
    COLLECTION = CollectionNames.ITEMS

    def __init__(self, db: MongoDB):
        self.db = db

    def _to_entity(self, doc: dict) -> ItemEntity:
        doc["_id"] = str(doc["_id"])
        return ItemEntity.model_validate(doc)

    async def create(
        self,
        owner_id: str,
        name: str,
        category: str,
        status: str,
        description: Optional[str] = None,
        price: Optional[float] = None,
        quantity: Optional[int] = None,
    ) -> ItemEntity:
        """Insert a new item owned by the given user."""
        collection = self.db.get_collection(self.COLLECTION)

        now = datetime.now(timezone.utc)
        item_doc = {
            "owner_id": owner_id,
            "name": name,
            "description": description,
            "category": category,
            "status": status,
            "price": price,
            "quantity": quantity,
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
            "deleted_at": None,
        }

        result = await collection.insert_one(item_doc)
        item_doc["_id"] = result.inserted_id

        return self._to_entity(item_doc)

    async def get_by_id(self, item_id: str) -> Optional[ItemEntity]:
        collection = self.db.get_collection(self.COLLECTION)
        oid = ObjectId(item_id)

        item = await collection.find_one({"_id": oid, "is_deleted": False})

        return self._to_entity(item) if item else None

    async def list_items(
        self,
        page: int = 1,
        per_page: int = 20,
        status: Optional[str] = None,
        category: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> Tuple[List[ItemEntity], int]:
        collection = self.db.get_collection(self.COLLECTION)

        filter_query = {"is_deleted": False}
        if status:
            filter_query["status"] = status
        if category:
            filter_query["category"] = category

        total_count = await collection.count_documents(filter_query)

        skip = (page - 1) * per_page
        sort_direction = -1 if sort_order == "desc" else 1

        cursor = collection.find(filter_query)
        cursor = cursor.sort(sort_by, sort_direction)
        cursor = cursor.skip(skip).limit(per_page)

        items = [self._to_entity(item) async for item in cursor]

        return items, total_count

    async def update(
        self,
        item_id: str,
        **update_fields,
    ) -> Optional[ItemEntity]:
        """Update mutable item fields and return the updated entity."""
        collection = self.db.get_collection(self.COLLECTION)
        oid = ObjectId(item_id)

        update_data = {k: v for k, v in update_fields.items() if v is not None}
        update_data["updated_at"] = datetime.now(timezone.utc)

        result = await collection.find_one_and_update(
            {"_id": oid, "is_deleted": False},
            {"$set": update_data},
            return_document=True,
        )

        return self._to_entity(result) if result else None

    async def soft_delete(self, item_id: str) -> bool:
        """Mark an item as deleted without physical removal."""
        collection = self.db.get_collection(self.COLLECTION)
        oid = ObjectId(item_id)

        now = datetime.now(timezone.utc)
        result = await collection.update_one(
            {"_id": oid, "is_deleted": False},
            {"$set": {"is_deleted": True, "deleted_at": now, "updated_at": now}},
        )

        return result.modified_count > 0
