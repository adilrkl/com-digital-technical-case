from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    USER = "user"


class CollectionNames(StrEnum):
    ITEMS = "items"
    USERS = "users"
