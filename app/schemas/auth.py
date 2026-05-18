from pydantic import BaseModel, Field, field_validator


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=6, max_length=100)
    organization_name: str = Field(..., min_length=2, max_length=255)
    full_name: str | None = Field(None, max_length=255)
    
    @field_validator('email')
    @classmethod
    def validate_email(cls, v: str) -> str:
        if '@' not in v or '.' not in v.split('@')[1]:
            raise ValueError('Invalid email format')
        return v.lower()


class RegisterResponse(BaseModel):
    message: str
    user_id: str
    organization_id: str


class UserResponse(BaseModel):
    id: str
    email: str
    organization_id: str
    scope: str
    is_active: bool
    organization_name: str
