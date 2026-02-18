from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorDatabase


class BaseMigration(ABC):
    @property
    @abstractmethod
    def version(self) -> str:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    def description(self) -> str:
        return ""

    @abstractmethod
    async def up(self, db: AsyncIOMotorDatabase) -> None:
        pass

    @abstractmethod
    async def down(self, db: AsyncIOMotorDatabase) -> None:
        pass

    def __repr__(self) -> str:
        return f"Migration({self.version}: {self.name})"


class MigrationRecord:
    def __init__(
        self,
        version: str,
        name: str,
        applied_at: Optional[datetime] = None,
        execution_time_ms: Optional[int] = None,
    ):
        self.version = version
        self.name = name
        self.applied_at = applied_at or datetime.now(timezone.utc)
        self.execution_time_ms = execution_time_ms

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "name": self.name,
            "applied_at": self.applied_at,
            "execution_time_ms": self.execution_time_ms,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MigrationRecord":
        return cls(
            version=data["version"],
            name=data["name"],
            applied_at=data.get("applied_at"),
            execution_time_ms=data.get("execution_time_ms"),
        )
