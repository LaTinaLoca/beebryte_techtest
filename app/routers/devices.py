import uuid
from typing import Annotated, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query, status
from opentelemetry import trace
from sqlalchemy import select

from app.auth import role_checker as RoleChecker
from app.database import DatabaseSession
from app.models import Device, Site, UserRole
from app.observability import logger
from app.schemas import DeviceCreate, DeviceOut, DeviceUpdate

router = APIRouter(prefix="/api/v1/devices", tags=["Devices"])
tracer = trace.get_tracer(__name__)


@router.post(
    "",
    response_model=DeviceOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN]))],
)
async def create_device(
    payload: DeviceCreate,
    db: DatabaseSession,
):
    """Create a new edge computer (Admin only)."""
    with tracer.start_as_current_span("devices.create") as span:
        span.set_attribute("device.hostname", payload.hostname)
        if payload.site_id:
            span.set_attribute("device.site_id", str(payload.site_id))

        # Check if hostname already exists
        existing = await db.execute(select(Device).where(Device.hostname == payload.hostname))
        if existing.scalar_one_or_none():
            logger.warning("device_creation_failed_duplicate_hostname", hostname=payload.hostname)
            span.set_status(trace.StatusCode.ERROR, "Duplicate hostname")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Device with hostname '{payload.hostname}' already exists",
            )

        # If site_id is provided, verify target site exists
        if payload.site_id is not None:
            site_result = await db.execute(select(Site).where(Site.id == payload.site_id))
            if not site_result.scalar_one_or_none():
                logger.warning("device_creation_failed_site_not_found", site_id=str(payload.site_id))
                span.set_status(trace.StatusCode.ERROR, "Target site not found")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Site not found",
                )

        device = Device(**payload.model_dump())
        db.add(device)
        await db.commit()
        await db.refresh(device)

        span.set_attribute("device.id", str(device.id))
        logger.info("device_created", device_id=str(device.id), hostname=device.hostname)
        return device


@router.get(
    "",
    response_model=list[DeviceOut],
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.IT_OPS, UserRole.ORGANIZATION_MANAGER]))],
)
async def list_devices(
    db: DatabaseSession,
    site_id: Annotated[uuid.UUID | None, Query(description="Filter edge computers by assigned Site Id")] = None,
) -> Sequence[Device]:
    """List all edge computers, optionally filtered by site_id (Accessible by all roles)."""
    with tracer.start_as_current_span("devices.list") as span:
        if site_id:
            span.set_attribute("filter.site_id", str(site_id))

        query = select(Device)
        if site_id is not None:
            query = query.where(Device.site_id == site_id)

        result = await db.execute(query)
        devices = result.scalars().all()

        span.set_attribute("devices.count", len(devices))
        logger.info("devices_listed", count=len(devices), filter_site_id=str(site_id) if site_id else None)
        return devices


@router.patch(
    "/{device_id}",
    response_model=DeviceOut,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.IT_OPS]))],
)
async def update_device(
    device_id: uuid.UUID,
    payload: DeviceUpdate,
    db: DatabaseSession,
):
    """Update edge computer details or reassign/unassign site (Admin and IT Ops)."""
    with tracer.start_as_current_span("devices.update") as span:
        span.set_attribute("device.id", str(device_id))

        result = await db.execute(select(Device).where(Device.id == device_id))
        device = result.scalar_one_or_none()
        if not device:
            logger.warning("device_update_failed_not_found", device_id=str(device_id))
            span.set_status(trace.StatusCode.ERROR, "Device not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Device not found",
            )

        update_data = payload.model_dump(exclude_unset=True)

        if "hostname" in update_data and update_data["hostname"] != device.hostname:
            existing_host = await db.execute(select(Device).where(Device.hostname == update_data["hostname"]))
            if existing_host.scalar_one_or_none():
                logger.warning("device_update_failed_duplicate_hostname", hostname=update_data["hostname"])
                span.set_status(trace.StatusCode.ERROR, "Duplicate hostname")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Hostname '{update_data['hostname']}' is already in use",
                )

        if "site_id" in update_data and update_data["site_id"] is not None:
            site_result = await db.execute(select(Site).where(Site.id == update_data["site_id"]))
            if not site_result.scalar_one_or_none():
                logger.warning("device_update_failed_site_not_found", site_id=str(update_data["site_id"]))
                span.set_status(trace.StatusCode.ERROR, "Target site not found")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Site not found",
                )

        for field, value in update_data.items():
            setattr(device, field, value)

        await db.commit()
        await db.refresh(device)

        logger.info("device_updated", device_id=str(device.id), updated_fields=list(update_data.keys()))
        return device
