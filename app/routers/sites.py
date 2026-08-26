import uuid
from typing import Sequence

from fastapi import APIRouter, Depends, HTTPException, status
from opentelemetry import trace
from sqlalchemy import select

from app.auth import role_checker as RoleChecker
from app.database import DatabaseSession, get_db
from app.models import Organization, Site, UserRole
from app.observability import logger
from app.schemas import OpenMeteoCurrentWeather, SiteCreate, SiteOut, SiteUpdate
from app.weather import fetch_weather_from_api

router = APIRouter(prefix="/api/v1/sites", tags=["Sites"])
tracer = trace.get_tracer(__name__)

SITE_NOT_FOUND_MSG = "Site not found"
ORGANIZATION_NOT_FOUND_MSG = "Organization not found"


@router.post(
    "",
    response_model=SiteOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.ORGANIZATION_MANAGER]))],
)
async def create_site(
    payload: SiteCreate,
    db: DatabaseSession,
):
    """Create a new site linked to an existing organization (Admin & Organization Manager)."""
    with tracer.start_as_current_span("sites.create") as span:
        span.set_attribute("site.name", payload.name)
        span.set_attribute("site.organization_id", str(payload.organization_id))

        org_result = await db.execute(select(Organization).where(Organization.id == payload.organization_id))
        if not org_result.scalar_one_or_none():
            logger.warning("site_creation_failed_org_not_found", organization_id=str(payload.organization_id))
            span.set_status(trace.StatusCode.ERROR, ORGANIZATION_NOT_FOUND_MSG)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=ORGANIZATION_NOT_FOUND_MSG,
            )

        site = Site(**payload.model_dump())
        db.add(site)
        await db.commit()
        await db.refresh(site)

        span.set_attribute("site.id", str(site.id))
        logger.info("site_created", site_id=str(site.id), name=site.name)
        return site


@router.get(
    "",
    response_model=list[SiteOut],
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.IT_OPS, UserRole.ORGANIZATION_MANAGER]))],
)
async def list_sites(
    db: DatabaseSession,
) -> Sequence[Site]:
    """List all sites across organizations (All Roles)."""
    with tracer.start_as_current_span("sites.list") as span:
        result = await db.execute(select(Site))
        sites = result.scalars().all()

        span.set_attribute("sites.count", len(sites))
        logger.info("sites_listed", count=len(sites))
        return sites


@router.get(
    "/{site_id}",
    response_model=SiteOut,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.IT_OPS, UserRole.ORGANIZATION_MANAGER]))],
)
async def get_site(
    site_id: uuid.UUID,
    db: DatabaseSession,
):
    """Retrieve details for a specific site by ID."""
    with tracer.start_as_current_span("sites.get_by_id") as span:
        span.set_attribute("site.id", str(site_id))

        result = await db.execute(select(Site).where(Site.id == site_id))
        site = result.scalar_one_or_none()
        if not site:
            logger.warning("site_get_failed_not_found", site_id=str(site_id))
            span.set_status(trace.StatusCode.ERROR, SITE_NOT_FOUND_MSG)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=SITE_NOT_FOUND_MSG,
            )

        logger.info("site_retrieved", site_id=str(site.id))
        return site


@router.patch(
    "/{site_id}",
    response_model=SiteOut,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.ORGANIZATION_MANAGER]))],
)
async def update_site(
    site_id: uuid.UUID,
    payload: SiteUpdate,
    db: DatabaseSession,
):
    """Partially update site details or reassign its organization (Admin & Organization Manager)."""
    with tracer.start_as_current_span("sites.update") as span:
        span.set_attribute("site.id", str(site_id))

        result = await db.execute(select(Site).where(Site.id == site_id))
        site = result.scalar_one_or_none()
        if not site:
            logger.warning("site_update_failed_not_found", site_id=str(site_id))
            span.set_status(trace.StatusCode.ERROR, SITE_NOT_FOUND_MSG)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=SITE_NOT_FOUND_MSG,
            )

        update_data = payload.model_dump(exclude_unset=True)

        if "organization_id" in update_data and update_data["organization_id"] is not None:
            org_result = await db.execute(select(Organization).where(Organization.id == update_data["organization_id"]))
            if not org_result.scalar_one_or_none():
                logger.warning("site_update_failed_org_not_found", organization_id=str(update_data["organization_id"]))
                span.set_status(trace.StatusCode.ERROR, ORGANIZATION_NOT_FOUND_MSG)
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=ORGANIZATION_NOT_FOUND_MSG,
                )

        for field, value in update_data.items():
            setattr(site, field, value)

        await db.commit()
        await db.refresh(site)

        logger.info("site_updated", site_id=str(site.id), updated_fields=list(update_data.keys()))
        return site


@router.get(
    "/{site_id}/weather",
    response_model=OpenMeteoCurrentWeather,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.IT_OPS, UserRole.ORGANIZATION_MANAGER]))],
)
async def get_site_weather(site_id: uuid.UUID, db: DatabaseSession):
    """Fetch current weather for a specific site based on its latitude and longitude using Open Meteo API as source."""
    with tracer.start_as_current_span("sites.get_weather") as span:
        span.set_attribute("site.id", str(site_id))

        result = await db.execute(select(Site).where(Site.id == site_id))
        site = result.scalar_one_or_none()

        if not site:
            logger.warning("site_weather_failed_not_found", site_id=str(site_id))
            span.set_status(trace.StatusCode.ERROR, SITE_NOT_FOUND_MSG)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=SITE_NOT_FOUND_MSG,
            )

        span.set_attribute("site.latitude", site.latitude if site.latitude is not None else 0.0)
        span.set_attribute("site.longitude", site.longitude if site.longitude is not None else 0.0)

        weather_data = await fetch_weather_from_api(site.latitude, site.longitude)
        logger.info("site_weather_fetched", site_id=str(site_id))
        return weather_data
