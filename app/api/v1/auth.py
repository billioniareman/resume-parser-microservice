import uuid
import hashlib
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthContext, authenticate_user, get_current_auth_context
from app.core.security import create_access_token, hash_api_key
from app.db.models import ApiKey, Organization, ScopeEnum, User
from app.db.session import get_db
from app.schemas.api_key import CreateApiKeyResponse
from app.schemas.auth import RegisterRequest, RegisterResponse, TokenResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def simple_password_hash(password: str) -> str:
    """Simple password hash using SHA-256 with salt."""
    salt = "registration_salt_12345"
    return hashlib.sha256((password + salt).encode()).hexdigest()


@router.post("/token", response_model=TokenResponse)
async def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    user = await authenticate_user(form_data.username, form_data.password, db)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(subject=str(user.id), organization_id=str(user.organization_id), scope=user.scope.value)
    return TokenResponse(access_token=token)


@router.post("/register", response_model=RegisterResponse)
async def register(
    request: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> RegisterResponse:
    """Register a new user and organization."""
    
    # Check if email already exists
    existing_user = await db.scalar(
        select(User).where(User.email == request.email)
    )
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Check if organization name already exists
    existing_org = await db.scalar(
        select(Organization).where(Organization.name == request.organization_name)
    )
    if existing_org:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Organization name already exists"
        )
    
    # Create organization
    organization = Organization(name=request.organization_name)
    db.add(organization)
    await db.flush()
    
    # Create user with admin scope (first user in org is admin)
    user = User(
        id=uuid.uuid4(),
        organization_id=organization.id,
        email=request.email,
        hashed_password=simple_password_hash(request.password),
        scope=ScopeEnum.admin,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    
    return RegisterResponse(
        message="Registration successful",
        user_id=str(user.id),
        organization_id=str(organization.id)
    )


@router.post("/api-key", response_model=CreateApiKeyResponse)
async def create_api_key(
    context: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
) -> CreateApiKeyResponse:
    """Generate a new API key for the authenticated user's organization."""
    
    # Generate a random API key
    api_key = f"sk_{uuid.uuid4().hex}"
    api_key_hash = hash_api_key(api_key)
    
    # Create API key record
    key_record = ApiKey(
        organization_id=context.organization_id,
        key_hash=api_key_hash,
        scope=ScopeEnum.write,
        is_active=True,
    )
    db.add(key_record)
    await db.commit()
    
    return CreateApiKeyResponse(
        api_key=api_key,
        message="API key created successfully"
    )


@router.get("/me", response_model=UserResponse)
async def get_me(
    context: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Get the current authenticated user's details."""
    
    # Get user with organization (subject is user_id for JWT tokens)
    user_id = context.subject if context.auth_type == "jwt" else None
    
    # If using API key, we need to get the user from organization
    if not user_id:
        # For API key auth, get any user from the organization
        user = await db.scalar(
            select(User).where(User.organization_id == context.organization_id, User.is_active.is_(True))
        )
    else:
        user = await db.scalar(
            select(User).where(User.id == UUID(user_id))
        )
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Get organization
    organization = await db.scalar(
        select(Organization).where(Organization.id == user.organization_id)
    )
    
    return UserResponse(
        id=str(user.id),
        email=user.email,
        organization_id=str(user.organization_id),
        scope=user.scope.value,
        is_active=user.is_active,
        organization_name=organization.name if organization else "Unknown"
    )
