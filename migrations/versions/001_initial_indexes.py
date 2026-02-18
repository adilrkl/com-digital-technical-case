from motor.motor_asyncio import AsyncIOMotorDatabase

from migrations.base import BaseMigration


class Migration001InitialIndexes(BaseMigration):
    @property
    def version(self) -> str:
        return "001"

    @property
    def name(self) -> str:
        return "initial_indexes"

    @property
    def description(self) -> str:
        return "Creates indexes for users, refresh_tokens, and items collections"

    async def up(self, db: AsyncIOMotorDatabase) -> None:
        users = db["users"]
        await users.create_index("email", unique=True, name="idx_users_email_unique")

        tokens = db["refresh_tokens"]
        await tokens.create_index("jti", unique=True, name="idx_refresh_tokens_jti_unique")
        await tokens.create_index("user_id", name="idx_refresh_tokens_user_id")
        await tokens.create_index("family_id", name="idx_refresh_tokens_family_id")
        await tokens.create_index("expires_at", expireAfterSeconds=0, name="idx_refresh_tokens_expires_at_ttl")

        items = db["items"]
        await items.create_index(
            [("is_deleted", 1), ("category", 1), ("created_at", -1)],
            name="idx_items_deleted_category_created",
        )
        await items.create_index([("is_deleted", 1), ("name", 1)], name="idx_items_deleted_name")
        await items.create_index([("is_deleted", 1), ("price", 1)], name="idx_items_deleted_price")
        await items.create_index([("is_deleted", 1), ("status", 1)], name="idx_items_deleted_status")

    async def down(self, db: AsyncIOMotorDatabase) -> None:
        users = db["users"]
        try:
            await users.drop_index("idx_users_email_unique")
        except Exception:
            pass

        tokens = db["refresh_tokens"]
        for idx in ["idx_refresh_tokens_jti_unique", "idx_refresh_tokens_user_id",
                    "idx_refresh_tokens_family_id", "idx_refresh_tokens_expires_at_ttl"]:
            try:
                await tokens.drop_index(idx)
            except Exception:
                pass

        items = db["items"]
        for idx in ["idx_items_deleted_category_created", "idx_items_deleted_name",
                    "idx_items_deleted_price", "idx_items_deleted_status"]:
            try:
                await items.drop_index(idx)
            except Exception:
                pass
