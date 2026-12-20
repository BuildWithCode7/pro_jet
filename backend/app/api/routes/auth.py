import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.user import User, Organization
from app.api.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.dependencies import (
    get_password_hash,
    verify_password,
    create_access_token,
    get_current_user
)

router = APIRouter()

@router.post("/register", response_model=TokenResponse)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    from app.config import get_settings
    if not get_settings().demo:
        raise HTTPException(403, "Contact your administrator for account provisioning")
    # Check if user already exists
    q = select(User).where(User.email == body.email)
    res = await db.execute(q)
    if res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists"
        )

    org = Organization(name=body.organization_name)
    db.add(org)
    await db.flush()

    user = User(
        organization_id=org.id,
        email=body.email,
        full_name=body.full_name,
        hashed_password=get_password_hash(body.password),
        role=body.role if body.role in ('requester', 'reviewer', 'approver', 'admin') else 'approver',
        is_active=True
    )
    db.add(user)
    await db.commit()

    token = create_access_token({"sub": str(user.id), "org": str(org.id), "role": user.role})
    return TokenResponse(access_token=token)

@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    q = select(User).where(User.email == body.email)
    res = await db.execute(q)
    user = res.scalar_one_or_none()
    if not user or not user.is_active or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )

    token = create_access_token({"sub": str(user.id), "org": str(user.organization_id), "role": user.role})
    return TokenResponse(access_token=token)

@router.get("/me", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user)):
    return user
