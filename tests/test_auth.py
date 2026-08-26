import pytest
from httpx import AsyncClient

from app.auth import hash_password, verify_password


@pytest.mark.asyncio
async def test_password_hashing():
    pwd = "secretpassword"
    hashed = hash_password(pwd)
    assert verify_password(pwd, hashed) is True
    assert verify_password("wrongpassword", hashed) is False


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, admin_headers: dict[str, str]):
    response = await client.post(
        "/api/v1/auth/login", data={"username": "admin_user", "password": "password123"}, headers=admin_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient):
    response = await client.post("/api/v1/auth/login", data={"username": "nonexistent", "password": "wrong"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"
