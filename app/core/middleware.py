from collections.abc import Awaitable, Callable
from fastapi import Request, status
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import UsageLog
from app.db.session import get_db


class TenantContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        token_header = request.headers.get("Authorization", "")
        if token_header.startswith("Bearer "):
            token = token_header.replace("Bearer ", "", 1).strip()
            try:
                payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
                org_id = payload.get("org_id")
                if org_id:
                    request.state.org_id = org_id
            except JWTError:
                pass
        
        # Get response
        response = await call_next(request)
        
        # Log usage if we have a response and org_id
        if hasattr(response, 'status_code') and hasattr(request.state, 'org_id'):
            await self._log_usage(request, response)
        
        return response
    
    async def _log_usage(self, request: Request, response: Response):
        """Log API usage to database."""
        try:
            # Get database session
            from app.db.session import async_session
            async with async_session() as db:
                # Determine endpoint from request
                endpoint = self._get_endpoint_from_request(request)
                
                # Create usage log entry
                usage_log = UsageLog(
                    organization_id=request.state.org_id,
                    endpoint=endpoint,
                    status_code=response.status_code,
                    usage_metadata={
                        "method": request.method,
                        "path": str(request.url.path),
                        "user_agent": request.headers.get("user-agent", ""),
                    }
                )
                
                db.add(usage_log)
                await db.commit()
        except Exception as e:
            # Don't let logging errors break the API
            pass
    
    def _get_endpoint_from_request(self, request: Request) -> str:
        """Extract endpoint name from request path."""
        path = str(request.url.path)
        
        # Map common paths to endpoint names
        endpoint_mapping = {
            "/v1/parse": "parse_resume",
            "/v1/match": "match_job_description",
            "/v1/embedding": "generate_embedding",
            "/v1/resume": "get_resume",
            "/v1/usage": "get_usage",
            "/v1/skills/taxonomy/populate": "populate_taxonomy",
            "/v1/skills/taxonomy/stats": "get_taxonomy_stats",
            "/v1/auth/register": "register_user",
            "/v1/auth/token": "login",
            "/v1/auth/me": "get_user_info",
            "/v1/auth/api-key": "create_api_key"
        }
        
        # Return the endpoint name or the path if not mapped
        return endpoint_mapping.get(path, path)
