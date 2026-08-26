import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_admin_can_create_user(client: AsyncClient, admin_headers: dict):
    response = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "username": "new_ops",
            "password": "securepassword",
            "role": "IT_OPS",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == "new_ops"
    assert data["role"] == "IT_OPS"


@pytest.mark.asyncio
async def test_non_admin_cannot_create_user(client: AsyncClient, it_ops_headers: dict):
    response = await client.post(
        "/api/v1/users",
        headers=it_ops_headers,
        json={
            "username": "unauthorized_user",
            "password": "password123",
            "role": "IT_OPS",
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_users(client: AsyncClient, admin_headers: dict):
    response = await client.get("/api/v1/users", headers=admin_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
