import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_site_and_get_details(client: AsyncClient, admin_headers: dict):
    org_resp = await client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={"name": "Site Test Org"},
    )
    org_id = org_resp.json()["id"]

    site_resp = await client.post(
        "/api/v1/sites",
        headers=admin_headers,
        json={
            "name": "Factory Alpha",
            "organization_id": org_id,
            "latitude": 41.3851,
            "longitude": 2.1734,
        },
    )
    assert site_resp.status_code == 201
    site_id = site_resp.json()["id"]

    get_resp = await client.get(f"/api/v1/sites/{site_id}", headers=admin_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Factory Alpha"


@pytest.mark.asyncio
async def test_create_site_nonexistent_org(client: AsyncClient, admin_headers: dict):
    response = await client.post(
        "/api/v1/sites",
        headers=admin_headers,
        json={
            "name": "Invalid Site",
            "organization_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert response.status_code == 404
