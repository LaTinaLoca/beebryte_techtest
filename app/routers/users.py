import uuid
from typing import Sequence

from fastapi import APIRouter, Depends, HTTPException, status
from opentelemetry import trace
from sqlalchemy import select

from app.auth import hash_password
from app.auth import role_checker as RoleChecker
from app.database import DatabaseSession
from app.models import User, UserRole
from app.observability import logger
from app.schemas import UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/api/v1/users", tags=["Users"])
tracer = trace.get_tracer(__name__)


@router.post(
    "",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN]))],
)
async def create_user(
    payload: UserCreate,
    db: DatabaseSession,
):
    """Create a new user with a specific role (Admin only)."""
    with tracer.start_as_current_span("users.create") as span:
        span.set_attribute("user.username", payload.username)
        span.set_attribute("user.role", str(payload.role))

        existing_user = await db.execute(select(User).where(User.username == payload.username))
        if existing_user.scalar_one_or_none():
            logger.warning("user_creation_failed_duplicate_username", username=payload.username)
            span.set_status(trace.StatusCode.ERROR, "Username already registered")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already registered",
            )

        hashed_pwd = hash_password(payload.password)
        user = User(
            username=payload.username,
            hashed_password=hashed_pwd,
            role=payload.role,
        )

        db.add(user)
        await db.commit()
        await db.refresh(user)

        span.set_attribute("user.id", str(user.id))
        logger.info("user_created", user_id=str(user.id), username=user.username, role=str(user.role))
        return user


@router.get(
    "",
    response_model=list[UserOut],
    dependencies=[Depends(RoleChecker([UserRole.ADMIN]))],
)
async def list_users(
    db: DatabaseSession,
) -> Sequence[User]:
    """List all registered users (Admin only)."""
    with tracer.start_as_current_span("users.list") as span:
        result = await db.execute(select(User))
        users = result.scalars().all()

        span.set_attribute("users.count", len(users))
        logger.info("users_listed", count=len(users))
        return users


@router.patch(
    "/{user_id}",
    response_model=UserOut,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN]))],
)
async def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    db: DatabaseSession,
):
    """Partially update user details, password, or role (Admin only)."""
    with tracer.start_as_current_span("users.update") as span:
        span.set_attribute("target_user.id", str(user_id))

        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user:
            logger.warning("user_update_failed_not_found", target_user_id=str(user_id))
            span.set_status(trace.StatusCode.ERROR, "User not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        update_data = payload.model_dump(exclude_unset=True)

        if "username" in update_data and update_data["username"] != user.username:
            existing = await db.execute(select(User).where(User.username == update_data["username"]))
            if existing.scalar_one_or_none():
                logger.warning("user_update_failed_duplicate_username", username=update_data["username"])
                span.set_status(trace.StatusCode.ERROR, "Username already in use")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Username already in use",
                )

        if "password" in update_data:
            update_data["hashed_password"] = hash_password(update_data.pop("password"))

        for field, value in update_data.items():
            setattr(user, field, value)

        await db.commit()
        await db.refresh(user)

        logger.info("user_updated", target_user_id=str(user.id), updated_fields=list(update_data.keys()))
        return user
