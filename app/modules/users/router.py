from fastapi import APIRouter, Depends

from app.modules.users.schemas import (
    GetProfileResponse,
    ProfileUpdateRequest,
    UpdateProfileResponse,
)
from app.modules.users.service import UserService
from app.shared.auth import get_current_user
from app.shared.dependencies import get_user_service

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get(
    "/profile",
    response_model=GetProfileResponse,
    summary="Get current user profile",
    description="Get profile information of the authenticated user.",
)
async def get_profile(
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
):
    profile = await user_service.get_profile(
        user_id=current_user["user_id"],
    )

    return GetProfileResponse(
        success=True,
        data=profile,
    )


@router.put(
    "/profile",
    response_model=UpdateProfileResponse,
    summary="Update current user profile",
    description="Update profile information of the authenticated user.",
)
async def update_profile(
    request: ProfileUpdateRequest,
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
):
    profile = await user_service.update_profile(
        user_id=current_user["user_id"],
        first_name=request.first_name,
        last_name=request.last_name,
    )

    return UpdateProfileResponse(
        success=True,
        data=profile,
    )
