import uuid
from threading import Lock
from datetime import datetime, timedelta, timezone
from typing import Annotated

import httpx
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from langgraph.checkpoint.memory import MemorySaver
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.support_graph import build_support_graph
from app.agents.support_nodes import SupportNodes
from app.config import get_settings
from app.database import get_db
from app.llm.base import LLMService
from app.llm.chat_model import create_chat_model
from app.models.user import Organization, User
from app.services.audit import AuditService
from app.services.embeddings import EmbeddingService, get_embedding_service
from app.services.ingestion import IngestionService
from app.services.storage import StorageService

settings = get_settings()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

# Global in-memory checkpointer for dev/test orchestration
global_memory_checkpointer = MemorySaver()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return False
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.JWT_EXPIRATION_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


async def _verify_supabase_token(token: str) -> str:
    """
    Validate a Supabase Auth JWT and return the verified user email.
    Never trusts client-supplied role or organization_id claims directly;
    downstream lookup resolves the authoritative local User record.
    """
    if settings.SUPABASE_JWT_SECRET:
        try:
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                audience="authenticated",
            )
            email = payload.get("email")
            if email:
                return email
        except JWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Supabase token",
            ) from exc

    if settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY:
        url = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/user"
        headers = {
            "apikey": settings.SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {token}",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, headers=headers)
        if resp.status_code == 200:
            email = resp.json().get("email")
            if email:
                return email

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Supabase token verification failed",
    )


async def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)] = None,
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Authenticate bearer token using configured AUTH_PROVIDER ('local' JWT or 'supabase').
    Never trusts user-provided organization IDs without backend DB authorization.
    """
    if token:
        if settings.AUTH_PROVIDER.lower() == "supabase":
            email = await _verify_supabase_token(token)
            res = await db.execute(
                select(User).where(User.email == email, User.is_active.is_(True))
            )
            user = res.scalar_one_or_none()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Authenticated Supabase user is not provisioned in an organization",
                )
            return user

        # Local JWT verification
        try:
            payload = jwt.decode(
                token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
            )
            user_id: str | None = payload.get("sub")
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token payload",
                )
            res = await db.execute(
                select(User).where(User.id == uuid.UUID(user_id), User.is_active.is_(True))
            )
            user = res.scalar_one_or_none()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found or inactive",
                )
            return user
        except (JWTError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token",
            ) from exc

    # Unauthenticated auto-provisioned dev fallback ONLY when explicitly enabled in development
    if not (settings.APP_ENV == "development" and settings.ALLOW_DEV_AUTO_AUTH):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    default_org_q = select(Organization).limit(1)
    res = await db.execute(default_org_q)
    org = res.scalar_one_or_none()
    if not org:
        org = Organization(name="ShopSphere Technologies Demo Org")
        db.add(org)
        await db.flush()

    user_q = select(User).where(User.organization_id == org.id).limit(1)
    u_res = await db.execute(user_q)
    user = u_res.scalar_one_or_none()
    if not user:
        user = User(
            organization_id=org.id,
            email="approver@shopsphere.example.com",
            full_name="Sarah Jenkins (Approver & Architect)",
            role="approver",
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
                detail=f"Operation requires one of roles: {allowed_roles}. Current: {current_user.role}",
            )
        return current_user

    return role_checker


def get_storage_service() -> StorageService:
    return StorageService()


def get_audit_service() -> AuditService:
    return AuditService()


def get_embedder() -> EmbeddingService:
    return get_embedding_service()


def get_ingestion_service(
    storage: StorageService = Depends(get_storage_service),
    embedder: EmbeddingService = Depends(get_embedder),
) -> IngestionService:
    return IngestionService(storage_service=storage, embedder_func=embedder)


_client_lock = Lock()


def get_llm_service(request: Request) -> LLMService:
    settings = get_settings()
    if settings.LLM_PROVIDER.lower() != "gemini":
        return LLMService()
    # Reuse the stateless SDK transport. Graphs, tickets and DB sessions stay request-scoped.
    state = request.app.state
    with _client_lock:
        if getattr(state, "gemini_settings", None) is not settings:
            state.gemini_service = LLMService()
            state.gemini_settings = settings
        return state.gemini_service


def get_support_graph(
    db: AsyncSession = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
    embedder: EmbeddingService = Depends(get_embedder),
    audit_service: AuditService = Depends(get_audit_service),
):
    nodes = SupportNodes(db=db, llm=llm, embedder=embedder)
    return build_support_graph(
        nodes=nodes,
        audit_service=audit_service,
        checkpointer=global_memory_checkpointer,
    )


def get_search_graph(
    db: AsyncSession = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
):
    from app.agents.search_agent.search_graph import build_search_graph
    from app.agents.search_agent.search_nodes import SearchNodes

    nodes = SearchNodes(db=db, llm=llm)
    return build_search_graph(
        nodes=nodes,
        checkpointer=global_memory_checkpointer,
    )


def get_order_graph(
    db: AsyncSession = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
):
    from app.agents.order_agent.graph import build_order_graph
    from app.agents.order_agent.nodes import OrderNodes

    nodes = OrderNodes(db=db, llm=llm)
    return build_order_graph(
        nodes=nodes,
        checkpointer=global_memory_checkpointer,
    )


def get_returns_graph(
    db: AsyncSession = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
    embedder: EmbeddingService = Depends(get_embedder),
):
    from app.agents.returns_agent.graph import build_returns_graph
    from app.agents.returns_agent.nodes import ReturnsNodes

    nodes = ReturnsNodes(db=db, llm=llm, embedder=embedder)
    return build_returns_graph(
        nodes=nodes,
        checkpointer=global_memory_checkpointer,
    )


def get_chat_model():
    return create_chat_model()


def get_supervisor_graph(
    db: AsyncSession = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
    embedder: EmbeddingService = Depends(get_embedder),
    chat_model=Depends(get_chat_model),
):
    from app.agents.supervisor.graph import build_supervisor_graph

    return build_supervisor_graph(
        chat_model=chat_model,
        db=db,
        llm=llm,
        embedder=embedder,
        checkpointer=global_memory_checkpointer,
    )
