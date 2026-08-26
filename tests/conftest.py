from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.auth import create_access_token, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import Device, Organization, Site, User, UserRole

# SQLite in-memory engine setup for tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine_test = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = async_sessionmaker(engine_test, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provides a fresh, isolated database session per test."""
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestingSessionLocal() as session:
        yield session

    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provides an HTTP async test client with overridden database dependency."""

    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# --- USER AND AUTH FIXTURES ---


async def _create_test_user(db: AsyncSession, username: str, role: UserRole) -> User:
    user = User(
        username=username,
        hashed_password=hash_password("password123"),
        role=role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def _get_auth_headers(username: str, role: UserRole) -> dict[str, str]:
    token = create_access_token(data={"sub": username, "role": role.value})
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def admin_headers(db_session: AsyncSession) -> dict[str, str]:
    user = await _create_test_user(db_session, "admin_user", UserRole.ADMIN)
    return _get_auth_headers(user.username, user.role)


@pytest_asyncio.fixture
async def it_ops_headers(db_session: AsyncSession) -> dict[str, str]:
    user = await _create_test_user(db_session, "it_ops_user", UserRole.IT_OPS)
    return _get_auth_headers(user.username, user.role)


@pytest_asyncio.fixture
async def org_manager_headers(db_session: AsyncSession) -> dict[str, str]:
    user = await _create_test_user(db_session, "manager_user", UserRole.ORGANIZATION_MANAGER)
    return _get_auth_headers(user.username, user.role)
