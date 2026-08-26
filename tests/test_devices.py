import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_device_lifecycle_and_site_assignment(client: AsyncClient, admin_headers: dict, it_ops_headers: dict):
    org_resp = await client.post("/api/v1/organizations", headers=admin_headers, json={"name": "Edge Corp"})
    site_resp = await client.post(
        "/api/v1/sites",
        headers=admin_headers,
        json={"name": "Site B", "organization_id": org_resp.json()["id"]},
    )
    site_id = site_resp.json()["id"]

    dev_resp = await client.post(
        "/api/v1/devices", headers=admin_headers, json={"hostname": "edge-node-01", "ip_address": "192.168.1.100"}
    )
    assert dev_resp.status_code == 201
    device_id = dev_resp.json()["id"]
    assert dev_resp.json()["site_id"] is None

    patch_resp = await client.patch(
        f"/api/v1/devices/{device_id}",
        headers=it_ops_headers,
        json={"site_id": site_id},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["site_id"] == site_id

    filter_resp = await client.get(f"/api/v1/devices?site_id={site_id}", headers=it_ops_headers)
    assert filter_resp.status_code == 200
    assert len(filter_resp.json()) == 1
    assert filter_resp.json()[0]["id"] == device_id


@pytest.mark.asyncio
async def test_duplicate_hostname_rejection(client: AsyncClient, admin_headers: dict):
    payload = {"hostname": "duplicate-host", "ip_address": "192.168.1.100"}
    await client.post("/api/v1/devices", headers=admin_headers, json=payload)

    dup_resp = await client.post("/api/v1/devices", headers=admin_headers, json=payload)
    assert dup_resp.status_code == 400
