import uuid
from pydantic import BaseModel, EmailStr, ConfigDict

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = "password"

class RegisterRequest(BaseModel):
    organization_name: str
    email: EmailStr
    full_name: str
    password: str
    role: str = "approver"

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class UserOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    email: str
    full_name: str | None
    role: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)
