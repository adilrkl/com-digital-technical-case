import asyncio
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from testcontainers.mongodb import MongoDbContainer
from testcontainers.redis import RedisContainer

from app.core.config import Settings
from app.shared.database import MongoDB
from app.shared.redis import RedisClient
from app.shared.security import SecurityService
from tests.factories import ItemFactory, TokenFactory, UserFactory


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def mongodb_container() -> Generator[MongoDbContainer, None, None]:
    container = MongoDbContainer("mongo:7.0")
    container.start()
    yield container
    container.stop()


@pytest.fixture(scope="session")
def redis_container() -> Generator[RedisContainer, None, None]:
    container = RedisContainer("redis:7-alpine")
    container.start()
    yield container
    container.stop()


@pytest.fixture(scope="session")
def test_settings(mongodb_container, redis_container) -> Settings:
    mongo_url = mongodb_container.get_connection_url()
    redis_url = f"redis://{redis_container.get_container_host_ip()}:{redis_container.get_exposed_port(6379)}"

    return Settings(
        APP_NAME="Test API",
        APP_ENV="testing",
        APP_PORT=8000,
        MONGO_URI=mongo_url,
        MONGO_DB_NAME="test_db",
        REDIS_URL=redis_url,
        JWT_SECRET="test-secret-key-for-testing-only",
        JWT_ALGORITHM="HS256",
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
        REFRESH_TOKEN_EXPIRE_DAYS=7,
        BCRYPT_ROUNDS=4,
        RATE_LIMIT_LOGIN_PER_MINUTE=100,
        LOG_LEVEL="DEBUG",
    )


@pytest_asyncio.fixture
async def mongodb(test_settings) -> AsyncGenerator[MongoDB, None]:
    db = MongoDB(uri=test_settings.MONGO_URI, db_name=test_settings.MONGO_DB_NAME)
    last_error: Exception | None = None
    for _ in range(10):
        try:
            await db.connect()
            break
        except Exception as exc:  # pragma: no cover - startup race handling
            last_error = exc
            await asyncio.sleep(0.5)
    else:
        raise (
            last_error
            if last_error
            else RuntimeError("Failed to connect to test MongoDB")
        )

    yield db
    await db.disconnect()


@pytest_asyncio.fixture
async def redis_client(test_settings) -> AsyncGenerator[RedisClient, None]:
    redis = RedisClient(url=test_settings.REDIS_URL)
    await redis.connect()
    yield redis
    await redis.disconnect()


@pytest_asyncio.fixture
async def security_service(test_settings, redis_client) -> SecurityService:
    return SecurityService(settings=test_settings, redis=redis_client)


@pytest_asyncio.fixture
async def app(test_settings, mongodb, redis_client, security_service):
    from fastapi import FastAPI, HTTPException
    from fastapi.exceptions import RequestValidationError
    from fastapi.middleware.cors import CORSMiddleware

    from app.modules.analytics.router import router as analytics_router
    from app.modules.auth.router import router as auth_router
    from app.modules.health.router import router as health_router
    from app.modules.items.router import router as items_router
    from app.modules.users.router import router as users_router
    from app.shared.dependencies import (
        get_mongodb,
        get_redis,
        get_security_service,
    )
    from app.shared.exceptions import (
        AppException,
        app_exception_handler,
        generic_exception_handler,
        http_exception_handler,
        request_validation_exception_handler,
    )
    from app.shared.middleware import RequestContextMiddleware

    application = FastAPI(title="Test API")

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(RequestContextMiddleware)

    application.add_exception_handler(AppException, app_exception_handler)
    application.add_exception_handler(HTTPException, http_exception_handler)
    application.add_exception_handler(
        RequestValidationError, request_validation_exception_handler
    )
    application.add_exception_handler(Exception, generic_exception_handler)

    application.dependency_overrides[get_mongodb] = lambda: mongodb
    application.dependency_overrides[get_redis] = lambda: redis_client
    application.dependency_overrides[get_security_service] = lambda: security_service

    application.include_router(auth_router)
    application.include_router(users_router)
    application.include_router(items_router)
    application.include_router(analytics_router)
    application.include_router(health_router)

    yield application

    application.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(app) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def clean_db(mongodb) -> AsyncGenerator[None, None]:
    if mongodb.database is not None:
        collections = await mongodb.database.list_collection_names()
        for collection in collections:
            if not collection.startswith("system."):
                await mongodb.database[collection].delete_many({})
    yield
    if mongodb.database is not None:
        collections = await mongodb.database.list_collection_names()
        for collection in collections:
            if not collection.startswith("system."):
                await mongodb.database[collection].delete_many({})


@pytest_asyncio.fixture
async def clean_redis(redis_client) -> AsyncGenerator[None, None]:
    if redis_client.client is not None:
        await redis_client.client.flushdb()
    yield
    if redis_client.client is not None:
        await redis_client.client.flushdb()


@pytest_asyncio.fixture
async def registered_user(client, clean_db, clean_redis, user_factory) -> dict:
    user_data = user_factory.build(email="test@example.com", password="password123")
    response = await client.post("/api/users/register", json=user_data)
    assert response.status_code == 201
    return {**user_data, "id": response.json()["data"]["id"]}


@pytest_asyncio.fixture
async def auth_tokens(client, registered_user, user_factory) -> dict:
    login_data = user_factory.build_login(
        email=registered_user["email"],
        password=registered_user["password"],
    )
    response = await client.post("/api/users/login", json=login_data)
    assert response.status_code == 200
    return response.json()["data"]


@pytest_asyncio.fixture
def auth_headers(auth_tokens) -> dict:
    return {"Authorization": f"Bearer {auth_tokens['access_token']}"}


@pytest.fixture
def user_factory() -> UserFactory:
    return UserFactory()


@pytest.fixture
def item_factory() -> ItemFactory:
    return ItemFactory()


@pytest.fixture
def token_factory() -> TokenFactory:
    return TokenFactory()
