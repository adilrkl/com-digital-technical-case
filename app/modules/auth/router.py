from fastapi import APIRouter, Depends, Request, status

from app.modules.auth.schemas import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RefreshRequest,
    RefreshResponse,
    RegisterRequest,
    RegisterResponse,
)
from app.modules.auth.service import AuthService
from app.shared.auth import get_current_user
from app.shared.dependencies import get_auth_service
from app.shared.rate_limit import (
    RateLimiter,
    RateLimitTier,
    get_client_ip,
    rate_limit_auth,
)

router = APIRouter(prefix="/api/users", tags=["Authentication"])


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(
    request: RegisterRequest,
    req: Request,
    auth_service: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = rate_limit_auth(),
):
    await limiter.check(
        RateLimitTier.AUTH_STRICT,
        request.email.lower(),
    )

    user = await auth_service.register(
        email=request.email,
        password=request.password,
        first_name=request.first_name,
        last_name=request.last_name,
    )

    return RegisterResponse(success=True, data=user)


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Login with email and password",
)
async def login(
    request: LoginRequest,
    req: Request,
    auth_service: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = rate_limit_auth(),
):
    client_ip = get_client_ip(req)

    await limiter.check(
        RateLimitTier.AUTH_STRICT,
        request.email.lower(),
    )

    tokens = await auth_service.login(
        email=request.email,
        password=request.password,
        client_ip=client_ip,
    )

    return LoginResponse(success=True, data=tokens)


@router.post(
    "/refresh",
    response_model=RefreshResponse,
    summary="Refresh access token",
)
async def refresh(
    request: RefreshRequest,
    req: Request,
    auth_service: AuthService = Depends(get_auth_service),
    limiter: RateLimiter = rate_limit_auth(),
):
    tokens = await auth_service.refresh_tokens(refresh_token=request.refresh_token)
    return RefreshResponse(success=True, data=tokens)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Logout user",
)
async def logout(
    current_user: dict = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
):
    await auth_service.logout(current_user)
    return LogoutResponse(success=True, message="Logged out successfully")
