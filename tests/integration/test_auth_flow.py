import pytest


class TestAuthFlow:
    @pytest.mark.asyncio
    async def test_register_success(self, client, clean_db):
        response = await client.post(
            "/api/users/register",
            json={
                "email": "newuser@example.com",
                "password": "SecurePass123",
                "first_name": "New",
                "last_name": "User",
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["data"]["email"] == "newuser@example.com"
        assert data["data"]["first_name"] == "New"
        assert "id" in data["data"]

    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, client, registered_user):
        response = await client.post(
            "/api/users/register",
            json={
                "email": registered_user["email"],
                "password": "AnotherPass123",
                "first_name": "Another",
                "last_name": "User",
            },
        )

        assert response.status_code == 409
        data = response.json()
        assert data["success"] is False
        assert data["error"] == "DUPLICATE_EMAIL"

    @pytest.mark.asyncio
    async def test_register_invalid_email(self, client, clean_db):
        response = await client.post(
            "/api/users/register",
            json={
                "email": "invalid-email",
                "password": "SecurePass123",
                "first_name": "Test",
                "last_name": "User",
            },
        )

        assert response.status_code == 422  # Pydantic validation

    @pytest.mark.asyncio
    async def test_register_short_password(self, client, clean_db):
        response = await client.post(
            "/api/users/register",
            json={
                "email": "test@example.com",
                "password": "short",
                "first_name": "Test",
                "last_name": "User",
            },
        )

        assert response.status_code == 422  # Pydantic validation

    @pytest.mark.asyncio
    async def test_login_success(self, client, registered_user):
        response = await client.post(
            "/api/users/login",
            json={
                "email": registered_user["email"],
                "password": registered_user["password"],
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "access_token" in data["data"]
        assert "refresh_token" in data["data"]
        assert data["data"]["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_login_invalid_credentials(self, client, registered_user):
        response = await client.post(
            "/api/users/login",
            json={
                "email": registered_user["email"],
                "password": "WrongPassword123",
            },
        )

        assert response.status_code == 401
        data = response.json()
        assert data["error"] == "INVALID_CREDENTIALS"

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(self, client, clean_db):
        response = await client.post(
            "/api/users/login",
            json={
                "email": "nonexistent@example.com",
                "password": "SomePassword123",
            },
        )

        assert response.status_code == 401
        data = response.json()
        assert data["error"] == "INVALID_CREDENTIALS"

    @pytest.mark.asyncio
    async def test_get_profile_success(self, client, auth_headers, registered_user):
        response = await client.get("/api/users/profile", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["email"] == registered_user["email"]
        assert data["data"]["first_name"] == registered_user["first_name"]

    @pytest.mark.asyncio
    async def test_get_profile_unauthorized(self, client, clean_db):
        response = await client.get("/api/users/profile")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_update_profile_success(self, client, auth_headers):
        response = await client.put(
            "/api/users/profile",
            headers=auth_headers,
            json={
                "first_name": "Updated",
                "last_name": "Name",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["data"]["first_name"] == "Updated"
        assert data["data"]["last_name"] == "Name"

    @pytest.mark.asyncio
    async def test_refresh_tokens_success(self, client, auth_tokens):
        response = await client.post(
            "/api/users/refresh",
            json={"refresh_token": auth_tokens["refresh_token"]},
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data["data"]
        assert "refresh_token" in data["data"]
        # New refresh token should be different (rotation)
        assert data["data"]["refresh_token"] != auth_tokens["refresh_token"]

    @pytest.mark.asyncio
    async def test_refresh_tokens_invalid(self, client, clean_db):
        response = await client.post(
            "/api/users/refresh",
            json={"refresh_token": "invalid_token"},
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_logout_success(self, client, auth_headers):
        response = await client.post("/api/users/logout", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["message"] == "Logged out successfully"

    @pytest.mark.asyncio
    async def test_access_after_logout(self, client, auth_headers, clean_redis):
        # Logout
        await client.post("/api/users/logout", headers=auth_headers)

        # Try to access profile with same token
        response = await client.get("/api/users/profile", headers=auth_headers)

        assert response.status_code == 401
        data = response.json()
        assert data["error"] == "TOKEN_REVOKED"


class TestRateLimiting:
    @pytest.mark.asyncio
    async def test_rate_limit_exceeded(self, client, registered_user, clean_redis):
        # Make multiple failed login attempts
        for _ in range(6):  # Limit is 5
            await client.post(
                "/api/users/login",
                json={
                    "email": registered_user["email"],
                    "password": "WrongPassword",
                },
            )

        response = await client.post(
            "/api/users/login",
            json={
                "email": registered_user["email"],
                "password": registered_user["password"],
            },
        )

        assert response.status_code == 429
        data = response.json()
        assert data["error"] == "RATE_LIMIT_EXCEEDED"
