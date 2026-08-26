from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import hash_password
from app.database import Base, engine
from app.middleware import ObservabilityMiddleware
from app.models import User, UserRole
from app.observability import logger, setup_logging, setup_metrics, setup_tracing
from app.routers import auth, devices, organizations, sites, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("application_startup_beginning")
    # Setup OpenTelemetry DB/HTTP tracing
    setup_tracing(app, engine)

    # Auto-create tables on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed default users for testing purposes (Admin, IT Ops, Organization Manager)
    async with AsyncSession(engine) as db:
        admin_check = await db.execute(select(User).where(User.username == "admin"))
        if not admin_check.scalar_one_or_none():
            db.add_all(
                [
                    User(
                        username="admin",
                        hashed_password=hash_password("admin123"),
                        role=UserRole.ADMIN,
                    ),
                    User(
                        username="it_ops",
                        hashed_password=hash_password("ops123"),
                        role=UserRole.IT_OPS,
                    ),
                    User(
                        username="manager",
                        hashed_password=hash_password("mgr123"),
                        role=UserRole.ORGANIZATION_MANAGER,
                    ),
                ]
            )
            await db.commit()
            logger.info("default_users_seeded")

    logger.info("application_startup_complete")
    yield

    # Clean up database engine pool on shutdown
    logger.info("application_shutdown_beginning")
    await engine.dispose()
    logger.info("application_shutdown_complete")


app = FastAPI(title="Edge Computer Management API", lifespan=lifespan)

setup_logging()
setup_tracing(app, engine)

app.add_middleware(ObservabilityMiddleware)

app.include_router(users.router)
app.include_router(sites.router)
app.include_router(devices.router)
app.include_router(organizations.router)
app.include_router(auth.router)

setup_metrics(app)
