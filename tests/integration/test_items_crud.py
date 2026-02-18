import pytest


class TestItemsCRUD:
    @pytest.mark.asyncio
    async def test_create_item_success(self, client, auth_headers, clean_db):
        response = await client.post(
            "/api/items",
            headers=auth_headers,
            json={
                "name": "Test Laptop",
                "description": "A test laptop",
                "category": "electronics",
                "status": "active",
                "price": 999.99,
                "quantity": 10,
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert data["success"] is True
        assert data["data"]["name"] == "Test Laptop"
        assert data["data"]["category"] == "electronics"
        assert "id" in data["data"]

    @pytest.mark.asyncio
    async def test_create_item_unauthorized(self, client, clean_db):
        response = await client.post(
            "/api/items",
            json={
                "name": "Test Item",
                "category": "test",
                "status": "active",
            },
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_item_validation_error(self, client, auth_headers, clean_db):
        response = await client.post(
            "/api/items",
            headers=auth_headers,
            json={
                "name": "",  # Empty name
                "category": "test",
                "status": "active",
            },
        )

        assert response.status_code == 422
        data = response.json()
        assert data["success"] is False
        assert data["error"] == "VALIDATION_ERROR"

    @pytest.mark.asyncio
    async def test_get_item_success(self, client, auth_headers, clean_db):
        create_response = await client.post(
            "/api/items",
            headers=auth_headers,
            json={
                "name": "Test Item",
                "category": "test",
                "status": "active",
            },
        )
        item_id = create_response.json()["data"]["id"]

        response = await client.get(f"/api/items/{item_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["data"]["id"] == item_id
        assert data["data"]["name"] == "Test Item"

    @pytest.mark.asyncio
    async def test_get_item_not_found(self, client, clean_db):
        response = await client.get("/api/items/507f1f77bcf86cd799439011")

        assert response.status_code == 404
        data = response.json()
        assert data["error"] == "ITEM_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_get_item_invalid_id(self, client, clean_db):
        response = await client.get("/api/items/invalid-id")

        assert response.status_code == 422
        data = response.json()
        assert data["success"] is False
        assert data["error"] == "VALIDATION_ERROR"

    @pytest.mark.asyncio
    async def test_list_items_success(self, client, auth_headers, clean_db):
        for i in range(3):
            await client.post(
                "/api/items",
                headers=auth_headers,
                json={
                    "name": f"Item {i}",
                    "category": "test",
                    "status": "active",
                },
            )

        response = await client.get("/api/items")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert len(data["data"]) == 3
        assert data["meta"]["total_items"] == 3

    @pytest.mark.asyncio
    async def test_list_items_pagination(self, client, auth_headers, clean_db):
        for i in range(5):
            await client.post(
                "/api/items",
                headers=auth_headers,
                json={
                    "name": f"Item {i}",
                    "category": "test",
                    "status": "active",
                },
            )

        response = await client.get("/api/items?page=1&per_page=2")

        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 2
        assert data["meta"]["total_items"] == 5
        assert data["meta"]["total_pages"] == 3

    @pytest.mark.asyncio
    async def test_list_items_filter_by_category(self, client, auth_headers, clean_db):
        await client.post(
            "/api/items",
            headers=auth_headers,
            json={
                "name": "Electronics Item",
                "category": "electronics",
                "status": "active",
            },
        )
        await client.post(
            "/api/items",
            headers=auth_headers,
            json={"name": "Clothing Item", "category": "clothing", "status": "active"},
        )

        response = await client.get("/api/items?category=electronics")

        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 1
        assert data["data"][0]["category"] == "electronics"

    @pytest.mark.asyncio
    async def test_update_item_success(self, client, auth_headers, clean_db):
        create_response = await client.post(
            "/api/items",
            headers=auth_headers,
            json={
                "name": "Original Name",
                "category": "test",
                "status": "active",
            },
        )
        item_id = create_response.json()["data"]["id"]

        response = await client.put(
            f"/api/items/{item_id}",
            headers=auth_headers,
            json={"name": "Updated Name"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["data"]["name"] == "Updated Name"

    @pytest.mark.asyncio
    async def test_update_item_not_found(self, client, auth_headers, clean_db):
        response = await client.put(
            "/api/items/507f1f77bcf86cd799439011",
            headers=auth_headers,
            json={"name": "Updated"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_item_success(self, client, auth_headers, clean_db):
        create_response = await client.post(
            "/api/items",
            headers=auth_headers,
            json={
                "name": "To Delete",
                "category": "test",
                "status": "active",
            },
        )
        item_id = create_response.json()["data"]["id"]

        response = await client.delete(f"/api/items/{item_id}", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Item deleted successfully"

        list_response = await client.get("/api/items")
        assert len(list_response.json()["data"]) == 0

        get_response = await client.get(f"/api/items/{item_id}")
        assert get_response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_item_not_found(self, client, auth_headers, clean_db):
        response = await client.delete(
            "/api/items/507f1f77bcf86cd799439011",
            headers=auth_headers,
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_item_forbidden_for_non_owner(
        self, client, auth_headers, clean_db
    ):
        create_response = await client.post(
            "/api/items",
            headers=auth_headers,
            json={
                "name": "Owned Item",
                "category": "test",
                "status": "active",
            },
        )
        item_id = create_response.json()["data"]["id"]

        await client.post(
            "/api/users/register",
            json={
                "email": "second@example.com",
                "password": "password123",
                "first_name": "Second",
                "last_name": "User",
            },
        )
        login_response = await client.post(
            "/api/users/login",
            json={"email": "second@example.com", "password": "password123"},
        )
        second_headers = {
            "Authorization": f"Bearer {login_response.json()['data']['access_token']}"
        }

        response = await client.delete(f"/api/items/{item_id}", headers=second_headers)

        assert response.status_code == 403
        data = response.json()
        assert data["error"] == "FORBIDDEN"
