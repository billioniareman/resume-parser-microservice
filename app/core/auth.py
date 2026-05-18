from dataclasses import dataclass
from uuid import UUID
import hashlib

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_api_key, verify_password
from app.db.models import ApiKey, ScopeEnum, User
from app.db.session import get_db

api_key_scheme = APIKeyHeader(name=settings.api_key_header, auto_error=False)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/v1/auth/token", auto_error=False)


@dataclass
class AuthContext:
    subject: str
    organization_id: UUID
    scope: str
    auth_type: str


def _scope_allows(required: str, current: str) -> bool:
    order = [ScopeEnum.read.value, ScopeEnum.write.value, ScopeEnum.admin.value]
    return order.index(current) >= order.index(required)


async def _get_api_key_context(api_key: str, db: AsyncSession) -> AuthContext | None:
    key_hash = hash_api_key(api_key)
    row = await db.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.is_active.is_(True)))
    if not row:
        return None
    return AuthContext(subject=str(row.id), organization_id=row.organization_id, scope=row.scope.value, auth_type="api_key")


def _get_jwt_context(token: str) -> AuthContext | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        sub = payload.get("sub")
        org_id = payload.get("org_id")
        scope = payload.get("scope", ScopeEnum.read.value)
        if not sub or not org_id:
            return None
        return AuthContext(subject=sub, organization_id=UUID(org_id), scope=scope, auth_type="jwt")
    except JWTError:
        return None


async def get_current_auth_context(
    request: Request,
    db: AsyncSession = Depends(get_db),
    api_key: str | None = Security(api_key_scheme),
    token: str | None = Security(oauth2_scheme),
) -> AuthContext:
    context: AuthContext | None = None
    if api_key:
        context = await _get_api_key_context(api_key, db)
    if not context and token:
        context = _get_jwt_context(token)
    if not context:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    request.state.org_id = context.organization_id
    request.state.scope = context.scope
    return context


def require_scope(required_scope: str):
    async def dependency(context: AuthContext = Depends(get_current_auth_context)) -> AuthContext:
        if not _scope_allows(required_scope, context.scope):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient scope")
        return context

    return dependency


async def authenticate_user(email: str, password: str, db: AsyncSession) -> User | None:
    user = await db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if not user:
        return None
    
    # Check if hash is bcrypt format (starts with $2)
    if user.hashed_password.startswith("$2"):
        # Try bcrypt verification
        try:
            if verify_password(password, user.hashed_password):
                return user
        except Exception:
            pass
    
    # Fallback to simple SHA-256 hash (for seed data)
    salt = "seed_salt_12345"
    simple_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    if simple_hash == user.hashed_password:
        return user
    
    # Try registration salt (for registered users)
    registration_salt = "registration_salt_12345"
    registration_hash = hashlib.sha256((password + registration_salt).encode()).hexdigest()
    if registration_hash == user.hashed_password:
        return user
    
    return None
