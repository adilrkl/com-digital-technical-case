from typing import Any, Dict, Optional

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.shared.dependencies import get_security_service
from app.shared.exceptions import AuthenticationException
from app.shared.security import SecurityService

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    security_service: SecurityService = Depends(get_security_service),
) -> Dict[str, Any]:
    if not credentials:
        raise AuthenticationException()

    payload = await security_service.validate_access_token(credentials.credentials)

    return {
        "user_id": payload["sub"],
        "role": payload.get("role", "user"),
        "jti": payload.get("jti"),
        "exp": payload.get("exp"),
    }


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    security_service: SecurityService = Depends(get_security_service),
) -> Optional[Dict[str, Any]]:
    if not credentials:
        return None

    try:
        payload = await security_service.validate_access_token(credentials.credentials)
        return {
            "user_id": payload["sub"],
            "role": payload.get("role", "user"),
            "jti": payload.get("jti"),
            "exp": payload.get("exp"),
        }
    except Exception:
        return None
