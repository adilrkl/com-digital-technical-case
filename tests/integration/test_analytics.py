import pytest


class TestCategoryDensity:
    """Tests for category density analytics."""

    @pytest.mark.asyncio
    async def test_category_density_empty(self, client, clean_db, clean_redis):
        """Test category density with no items."""
        response = await client.get("/api/items/analytics/category-density")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["total_items"] == 0
        assert data["data"]["categories"] == []

    @pytest.mark.asyncio
    async def test_category_density_with_items(
        self, client, auth_headers, clean_db, clean_redis
    ):
        items = [
            {"name": "Item 1", "category": "electronics", "status": "active"},
            {"name": "Item 2", "category": "electronics", "status": "active"},
            {"name": "Item 3", "category": "clothing", "status": "active"},
        ]

        for item in items:
            await client.post("/api/items", headers=auth_headers, json=item)

        response = await client.get("/api/items/analytics/category-density")

        assert response.status_code == 200
        data = response.json()
        assert data["data"]["total_items"] == 3

        categories = {c["category"]: c for c in data["data"]["categories"]}
        assert "electronics" in categories
        assert "clothing" in categories
        assert categories["electronics"]["count"] == 2
        assert categories["clothing"]["count"] == 1
        assert abs(categories["electronics"]["percentage"] - 66.7) < 0.5
        assert abs(categories["clothing"]["percentage"] - 33.3) < 0.5

    @pytest.mark.asyncio
    async def test_category_density_excludes_deleted(
        self, client, auth_headers, clean_db, clean_redis
    ):
        create_response = await client.post(
            "/api/items",
            headers=auth_headers,
            json={"name": "To Delete", "category": "test", "status": "active"},
        )
        item_id = create_response.json()["data"]["id"]
        await client.delete(f"/api/items/{item_id}", headers=auth_headers)

        await client.post(
            "/api/items",
            headers=auth_headers,
            json={"name": "Active Item", "category": "test", "status": "active"},
        )

        response = await client.get("/api/items/analytics/category-density")

        assert response.status_code == 200
        data = response.json()
        assert data["data"]["total_items"] == 1

    @pytest.mark.asyncio
    async def test_category_density_caching(
        self, client, auth_headers, clean_db, clean_redis
    ):
        await client.post(
            "/api/items",
            headers=auth_headers,
            json={"name": "Item 1", "category": "test", "status": "active"},
        )

        response1 = await client.get("/api/items/analytics/category-density")
        assert response1.status_code == 200
        assert response1.json()["data"]["total_items"] == 1
        await client.post(
            "/api/items",
            headers=auth_headers,
            json={"name": "Item 2", "category": "test", "status": "active"},
        )

        response2 = await client.get("/api/items/analytics/category-density")
        assert response2.status_code == 200


class TestHealthEndpoints:
    @pytest.mark.asyncio
    async def test_liveness(self, client):
        response = await client.get("/health/live")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "alive"

    @pytest.mark.asyncio
    async def test_readiness(self, client):
        response = await client.get("/health/ready")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"
        assert data["checks"]["mongodb"] == "healthy"
        assert data["checks"]["redis"] == "healthy"
