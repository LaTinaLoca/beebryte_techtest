import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_and_list_organization(client: AsyncClient, admin_headers: dict, org_manager_headers: dict):
    # Admin creates Organization
    create_resp = await client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={"name": "Acme Corp"},
    )
    assert create_resp.status_code == 201
    org_id = create_resp.json()["id"]

    # Org Manager lists Organizations
    list_resp = await client.get("/api/v1/organizations", headers=org_manager_headers)
    assert list_resp.status_code == 200
    assert any(org["id"] == org_id for org in list_resp.json())


@pytest.mark.asyncio
async def test_patch_organization(client: AsyncClient, admin_headers: dict):

    create_resp = await client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={"name": "Old Org Name"},
    )
    org_id = create_resp.json()["id"]

    patch_resp = await client.patch(
        f"/api/v1/organizations/{org_id}",
        headers=admin_headers,
        json={"name": "New Org Name"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["name"] == "New Org Name"
