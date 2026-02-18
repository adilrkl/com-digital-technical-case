from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from motor.motor_asyncio import (
    AsyncIOMotorClient,
    AsyncIOMotorClientSession,
    AsyncIOMotorDatabase,
)
from pymongo.errors import ConnectionFailure, PyMongoError, ServerSelectionTimeoutError

from app.core.logging import get_logger

logger = get_logger(__name__)


class MongoDB:
    def __init__(
        self,
        uri: str,
        db_name: str,
        min_pool_size: int = 10,
        max_pool_size: int = 100,
    ):
        self.uri = uri
        self.db_name = db_name
        self.min_pool_size = min_pool_size
        self.max_pool_size = max_pool_size
        self.client: Optional[AsyncIOMotorClient] = None
        self.database: Optional[AsyncIOMotorDatabase] = None
        self._supports_transactions: Optional[bool] = None

    async def connect(self) -> None:
        try:
            self.client = AsyncIOMotorClient(
                self.uri,
                minPoolSize=self.min_pool_size,
                maxPoolSize=self.max_pool_size,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=10000,
            )
            await self.client.admin.command("ping")
            self.database = self.client[self.db_name]

            await self._check_transaction_support()

            logger.info(
                "connected_to_mongodb",
                db_name=self.db_name,
                transactions_supported=self._supports_transactions,
            )
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            logger.error("failed_to_connect_to_mongodb", error=str(e))
            raise

    async def _check_transaction_support(self) -> None:
        try:
            hello = await self.client.admin.command("hello")
            self._supports_transactions = bool(hello.get("setName"))
            if self._supports_transactions:
                logger.info("mongodb_replica_set_detected_transactions_enabled")
            else:
                logger.warning(
                    "mongodb_standalone_mode_detected_transactions_disabled",
                    msg="Use replica set in production for ACID guarantees.",
                )
        except Exception:
            self._supports_transactions = False
            logger.warning(
                "could_not_verify_mongodb_transaction_support",
                msg="Use replica set in production for ACID guarantees.",
            )

    @property
    def supports_transactions(self) -> bool:
        return self._supports_transactions or False

    async def disconnect(self) -> None:
        if self.client:
            self.client.close()
            self.client = None
            self.database = None
            logger.info("Disconnected from MongoDB")

    async def is_healthy(self) -> bool:
        if self.client is None:
            return False
        try:
            await self.client.admin.command("ping")
            return True
        except Exception:
            return False

    def get_collection(self, name: str):
        if self.database is None:
            raise RuntimeError("Database not connected")
        return self.database[name]

    @asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncGenerator[Optional[AsyncIOMotorClientSession], None]:
        if self.client is None:
            raise RuntimeError("Database not connected")

        if not self._supports_transactions:
            logger.debug(
                "Transaction requested but not supported, running without session"
            )
            yield None
            return

        entered_transaction = False
        try:
            async with await self.client.start_session() as session:
                try:
                    async with session.start_transaction():
                        entered_transaction = True
                        yield session
                except PyMongoError:
                    if entered_transaction:
                        raise
                    logger.warning(
                        "MongoDB transaction not available at runtime, "
                        "falling back to non-transactional mode"
                    )
        except PyMongoError:
            logger.warning(
                "MongoDB session could not be started, falling back to non-transactional mode"
            )

        if not entered_transaction:
            yield None
