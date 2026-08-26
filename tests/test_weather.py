from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Organization, Site


@pytest.mark.asyncio
async def test_site_weather_success(client: AsyncClient, db_session: AsyncSession, it_ops_headers: dict[str, str]):
    org = Organization(name="Weather Test Org")
    db_session.add(org)
    await db_session.commit()

    site = Site(name="Berlin Office", organization_id=org.id, latitude=52.52, longitude=13.405)
    db_session.add(site)
    await db_session.commit()

    # Mock external HTTP GET call to Open Meteo API
    mock_weather_data = {"temperature": 19.5, "windspeed": 12.3, "weathercode": 1}

    # Use MagicMock for the response because .json() and .raise_for_status() are sync methods on httpx.Response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"current_weather": mock_weather_data}
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.get", return_value=mock_response):
        response = await client.get(f"/api/v1/sites/{site.id}/weather", headers=it_ops_headers)

    assert response.status_code == 200
    assert response.json()["current_weather"]["temperature"] == 19.5


@pytest.mark.asyncio
async def test_site_weather_missing_coordinates(client: AsyncClient, db_session: AsyncSession, admin_headers: dict[str, str]):
    org = Organization(name="No Coords Org")
    db_session.add(org)
    await db_session.commit()

    site = Site(name="Unknown Location", organization_id=org.id, latitude=None, longitude=None)
    db_session.add(site)
    await db_session.commit()

    response = await client.get(f"/api/v1/sites/{site.id}/weather", headers=admin_headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "Site does not have valid latitude and longitude coordinates."
