import asyncio
import argparse
import importlib
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Type

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from migrations.base import BaseMigration, MigrationRecord
from app.core.logging import get_logger

logger = get_logger(__name__)

SCHEMA_MIGRATIONS_COLLECTION = "schema_migrations"


class MigrationRunner:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.migrations: List[Type[BaseMigration]] = []

    def discover_migrations(self) -> List[Type[BaseMigration]]:
        migrations_dir = Path(__file__).parent / "versions"
        migrations = []

        for file_path in sorted(migrations_dir.glob("*.py")):
            if file_path.name.startswith("_"):
                continue

            module_name = f"migrations.versions.{file_path.stem}"
            try:
                module = importlib.import_module(module_name)

                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type)
                        and issubclass(attr, BaseMigration)
                        and attr is not BaseMigration
                    ):
                        migrations.append(attr)
                        logger.debug("discovered_migration", name=attr_name)

            except Exception as e:
                logger.error(
                    "failed_to_load_migration", path=str(file_path), error=str(e)
                )

        migrations.sort(key=lambda m: m().version)
        self.migrations = migrations
        return migrations

    async def get_applied_migrations(self) -> List[MigrationRecord]:
        collection = self.db[SCHEMA_MIGRATIONS_COLLECTION]
        cursor = collection.find({}).sort("version", 1)

        records = []
        async for doc in cursor:
            records.append(MigrationRecord.from_dict(doc))
        return records

    async def get_pending_migrations(self) -> List[Type[BaseMigration]]:
        applied = await self.get_applied_migrations()
        applied_versions = {r.version for r in applied}
        return [m for m in self.migrations if m().version not in applied_versions]

    async def apply_migration(self, migration_class: Type[BaseMigration]) -> bool:
        migration = migration_class()
        collection = self.db[SCHEMA_MIGRATIONS_COLLECTION]

        existing = await collection.find_one({"version": migration.version})
        if existing:
            logger.info(
                "migration_already_applied",
                version=migration.version,
                name=migration.name,
            )
            return True

        logger.info(
            "applying_migration", version=migration.version, name=migration.name
        )
        start_time = time.time()

        try:
            await migration.up(self.db)
            execution_time_ms = int((time.time() - start_time) * 1000)

            record = MigrationRecord(
                version=migration.version,
                name=migration.name,
                applied_at=datetime.now(timezone.utc),
                execution_time_ms=execution_time_ms,
            )
            await collection.insert_one(record.to_dict())

            logger.info(
                f"Migration {migration.version} applied successfully ({execution_time_ms}ms)"
            )
            return True

        except Exception as e:
            logger.error(f"Migration {migration.version} failed: {e}")
            return False

    async def rollback_migration(self, migration_class: Type[BaseMigration]) -> bool:
        migration = migration_class()
        collection = self.db[SCHEMA_MIGRATIONS_COLLECTION]

        existing = await collection.find_one({"version": migration.version})
        if not existing:
            logger.info(
                "migration_not_applied_skipping_rollback", version=migration.version
            )
            return True

        logger.info(
            "rolling_back_migration", version=migration.version, name=migration.name
        )

        try:
            await migration.down(self.db)
            await collection.delete_one({"version": migration.version})
            logger.info("migration_rolled_back_successfully", version=migration.version)
            return True

        except NotImplementedError:
            logger.error("migration_rollback_not_supported", version=migration.version)
            return False
        except Exception as e:
            logger.error("rollback_failed", version=migration.version, error=str(e))
            return False

    async def status(self) -> None:
        applied = await self.get_applied_migrations()
        applied_versions = {r.version: r for r in applied}

        print("\n" + "=" * 60)
        print("MIGRATION STATUS")
        print("=" * 60)

        if not self.migrations:
            print("No migrations found.")
            return

        for migration_class in self.migrations:
            migration = migration_class()
            record = applied_versions.get(migration.version)

            if record:
                status = "✓ Applied"
                time_info = f" ({record.applied_at.strftime('%Y-%m-%d %H:%M:%S')})"
            else:
                status = "○ Pending"
                time_info = ""

            print(f"  {migration.version} | {status} | {migration.name}{time_info}")

        print("=" * 60)

        pending = await self.get_pending_migrations()
        print(f"\nApplied: {len(applied)} | Pending: {len(pending)}\n")

    async def up(self, target_version: Optional[str] = None) -> bool:
        if target_version:
            target = None
            for m in self.migrations:
                if m().version == target_version:
                    target = m
                    break

            if not target:
                logger.error(f"Migration {target_version} not found")
                return False

            return await self.apply_migration(target)

        pending = await self.get_pending_migrations()

        if not pending:
            logger.info("No pending migrations")
            return True

        logger.info(f"Applying {len(pending)} pending migration(s)...")

        for migration_class in pending:
            if not await self.apply_migration(migration_class):
                logger.error("Migration failed, stopping")
                return False

        logger.info("All migrations applied successfully")
        return True

    async def down(self, target_version: Optional[str] = None) -> bool:
        applied = await self.get_applied_migrations()

        if not applied:
            logger.info("No migrations to rollback")
            return True

        if target_version:
            target = None
            for m in self.migrations:
                if m().version == target_version:
                    target = m
                    break

            if not target:
                logger.error(f"Migration {target_version} not found")
                return False

            return await self.rollback_migration(target)

        last_applied = applied[-1]
        for m in self.migrations:
            if m().version == last_applied.version:
                return await self.rollback_migration(m)

        logger.error(f"Migration class for {last_applied.version} not found")
        return False


async def main():
    parser = argparse.ArgumentParser(description="MongoDB Migration Runner")
    parser.add_argument(
        "command", choices=["status", "up", "down"], help="Command to run"
    )
    parser.add_argument(
        "version", nargs="?", help="Specific migration version (optional)"
    )
    parser.add_argument(
        "--mongo-uri",
        default="mongodb://localhost:27017",
        help="MongoDB connection URI",
    )
    parser.add_argument("--db-name", default="inventory_db", help="Database name")

    args = parser.parse_args()

    try:
        from app.core.config import get_settings

        settings = get_settings()
        mongo_uri = settings.MONGO_URI
        db_name = settings.MONGO_DB_NAME
    except Exception:
        mongo_uri = args.mongo_uri
        db_name = args.db_name

    client = AsyncIOMotorClient(mongo_uri)
    db = client[db_name]

    try:
        await client.admin.command("ping")
        logger.info(f"Connected to MongoDB: {db_name}")

        runner = MigrationRunner(db)
        runner.discover_migrations()

        if args.command == "status":
            await runner.status()
        elif args.command == "up":
            success = await runner.up(args.version)
            sys.exit(0 if success else 1)
        elif args.command == "down":
            success = await runner.down(args.version)
            sys.exit(0 if success else 1)

    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(main())
