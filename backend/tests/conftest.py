import pytest
import pytest_asyncio
import uuid
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.database import Base
from app.models.user import Organization, User
from app.services.storage import StorageService
from app.services.versioning import VersionService
from app.services.audit import AuditService
from app.llm.base import LLMService

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

@pytest_asyncio.fixture
async def test_db() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async_session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        org = Organization(id=uuid.uuid4(), name="Test Nexora Organization")
        session.add(org)
        await session.flush()

        user = User(
            id=uuid.uuid4(),
            organization_id=org.id,
            email="test.approver@nexora.example.com",
            full_name="Sarah Jenkins (Approver)",
            role="approver"
        )
        session.add(user)
        await session.commit()

        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()

@pytest.fixture
def mock_llm() -> LLMService:
    return LLMService(api_key="mock-key")

@pytest.fixture
def storage_service(tmp_path) -> StorageService:
    service = StorageService()
    service.backend = "local"
    service.local_dir = tmp_path
    return service

@pytest.fixture
def version_service(storage_service) -> VersionService:
    return VersionService(storage_service=storage_service)

@pytest.fixture
def audit_service() -> AuditService:
    return AuditService()
