import uuid
from typing import Sequence

from fastapi import APIRouter, Depends, HTTPException, status
from opentelemetry import trace
from sqlalchemy import select

from app.auth import role_checker as RoleChecker
from app.database import DatabaseSession
from app.models import Organization, UserRole
from app.observability import logger
from app.schemas import OrganizationCreate, OrganizationOut, OrganizationUpdate

router = APIRouter(prefix="/api/v1/organizations", tags=["Organizations"])
tracer = trace.get_tracer(__name__)


@router.post(
    "",
    response_model=OrganizationOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN]))],
)
async def create_organization(
    payload: OrganizationCreate,
    db: DatabaseSession,
):
    """Create a new organization (Admin only)."""
    with tracer.start_as_current_span("organizations.create") as span:
        span.set_attribute("org.name", payload.name)

        existing = await db.execute(select(Organization).where(Organization.name == payload.name))
        if existing.scalar_one_or_none():
            logger.warning("organization_creation_failed_duplicate_name", name=payload.name)
            span.set_status(trace.StatusCode.ERROR, "Duplicate organization name")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Organization with this name already exists",
            )

        org = Organization(**payload.model_dump())
        db.add(org)
        await db.commit()
        await db.refresh(org)

        span.set_attribute("org.id", str(org.id))
        logger.info("organization_created", org_id=str(org.id), name=org.name)
        return org


@router.get(
    "",
    response_model=list[OrganizationOut],
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.ORGANIZATION_MANAGER]))],
)
async def list_organizations(
    db: DatabaseSession,
) -> Sequence[Organization]:
    """List all organizations (Admin and Organization Manager)."""
    with tracer.start_as_current_span("organizations.list") as span:
        result = await db.execute(select(Organization))
        organizations = result.scalars().all()

        span.set_attribute("organizations.count", len(organizations))
        logger.info("organizations_listed", count=len(organizations))
        return organizations


@router.patch(
    "/{org_id}",
    response_model=OrganizationOut,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.ORGANIZATION_MANAGER]))],
)
async def update_organization(
    org_id: uuid.UUID,
    payload: OrganizationUpdate,
    db: DatabaseSession,
):
    """Partially update an organization (Admin and Organization Manager)."""
    with tracer.start_as_current_span("organizations.update") as span:
        span.set_attribute("org.id", str(org_id))

        result = await db.execute(select(Organization).where(Organization.id == org_id))
        org = result.scalar_one_or_none()

        if not org:
            logger.warning("organization_update_failed_not_found", org_id=str(org_id))
            span.set_status(trace.StatusCode.ERROR, "Organization not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found",
            )

        update_data = payload.model_dump(exclude_unset=True)

        if "name" in update_data and update_data["name"] != org.name:
            existing = await db.execute(select(Organization).where(Organization.name == update_data["name"]))
            if existing.scalar_one_or_none():
                logger.warning("organization_update_failed_duplicate_name", name=update_data["name"])
                span.set_status(trace.StatusCode.ERROR, "Duplicate organization name")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Organization with this name already exists",
                )

        for field, value in update_data.items():
            setattr(org, field, value)

        await db.commit()
        await db.refresh(org)

        logger.info("organization_updated", org_id=str(org.id), updated_fields=list(update_data.keys()))
        return org
