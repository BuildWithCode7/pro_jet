import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated, Generator
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from langgraph.checkpoint.memory import MemorySaver

from app.config import get_settings
from app.database import get_db
from app.models.user import User, Organization
from app.services.storage import StorageService
from app.services.versioning import VersionService
from app.services.audit import AuditService
from app.services.ingestion import IngestionService
from app.llm.base import LLMService
from app.agents.nodes import AgentNodes
from app.agents.graph import build_graph

settings = get_settings()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

# Global in-memory checkpointer for dev/test orchestration
global_memory_checkpointer = MemorySaver()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return True  # For dev mock users
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.JWT_EXPIRATION_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

async def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
    db: AsyncSession = Depends(get_db)
) -> User:
    """Authenticate JWT bearer token or return default demo user if unauthenticated in dev."""
    if token:
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
            user_id: str = payload.get("sub")
            if user_id:
                query = select(User).where(User.id == uuid.UUID(user_id))
                res = await db.execute(query)
                user = res.scalar_one_or_none()
                if user:
                    return user
        except JWTError:
            pass

    # Development auto-provisioned demo user fallback
    default_org_q = select(Organization).limit(1)
    res = await db.execute(default_org_q)
    org = res.scalar_one_or_none()
    if not org:
        org = Organization(name="Nexora Technologies Demo Org")
        db.add(org)
        await db.flush()

    user_q = select(User).where(User.organization_id == org.id).limit(1)
    u_res = await db.execute(user_q)
    user = u_res.scalar_one_or_none()
    if not user:
        user = User(
            organization_id=org.id,
            email="approver@nexora.example.com",
            full_name="Sarah Jenkins (Approver & Architect)",
            role="approver"
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    return user

def require_role(allowed_roles: list[str]):
    def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in allowed_roles and current_user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation requires one of roles: {allowed_roles}. Current: {current_user.role}"
            )
        return current_user
    return role_checker

def get_storage_service() -> StorageService:
    return StorageService()

def get_version_service(storage: StorageService = Depends(get_storage_service)) -> VersionService:
    return VersionService(storage_service=storage)

def get_audit_service() -> AuditService:
    return AuditService()

def get_ingestion_service(storage: StorageService = Depends(get_storage_service)) -> IngestionService:
    return IngestionService(storage_service=storage)

def get_llm_service() -> LLMService:
    return LLMService()

def get_graph(
    db: AsyncSession = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
    version_service: VersionService = Depends(get_version_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    nodes = AgentNodes(db=db, llm=llm)
    return build_graph(
        nodes=nodes,
        version_service=version_service,
        audit_service=audit_service,
        checkpointer=global_memory_checkpointer
    )
