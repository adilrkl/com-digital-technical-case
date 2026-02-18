import math
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from app.modules.items.schemas import (
    CreateItemRequest,
    CreateItemResponse,
    DeleteItemResponse,
    GetItemResponse,
    ListItemsResponse,
    SortBy,
    SortOrder,
    UpdateItemRequest,
    UpdateItemResponse,
)
from app.modules.items.service import ItemService
from app.shared.auth import get_current_user
from app.shared.dependencies import get_item_service
from app.shared.rate_limit import RateLimitTier, rate_limit
from app.shared.schemas import PaginationMeta

router = APIRouter(prefix="/api/items", tags=["Items"])
ObjectIdPath = Annotated[
    str,
    Path(
        pattern=r"^[0-9a-fA-F]{24}$",
        description="MongoDB ObjectId",
    ),
]


@router.get(
    "",
    response_model=ListItemsResponse,
    summary="List all items",
    dependencies=[rate_limit(RateLimitTier.ITEMS_READ)],
)
async def list_items(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
    category: str | None = Query(None),
    sort_by: SortBy = Query(SortBy.CREATED_AT),
    sort_order: SortOrder = Query(SortOrder.DESC),
    item_service: ItemService = Depends(get_item_service),
):
    items, total_count = await item_service.list_items(
        page=page,
        per_page=per_page,
        status=status,
        category=category,
        sort_by=sort_by.value,
        sort_order=sort_order.value,
    )

    total_pages = math.ceil(total_count / per_page) if total_count > 0 else 0

    return ListItemsResponse(
        success=True,
        data=items,
        meta=PaginationMeta(
            current_page=page,
            per_page=per_page,
            total_items=total_count,
            total_pages=total_pages,
        ),
    )


@router.post(
    "",
    response_model=CreateItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new item",
    dependencies=[rate_limit(RateLimitTier.ITEMS_WRITE)],
)
async def create_item(
    request: CreateItemRequest,
    current_user: dict = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service),
):
    item = await item_service.create_item(
        owner_id=current_user["user_id"],
        name=request.name,
        category=request.category,
        status=request.status.value,
        description=request.description,
        price=request.price,
        quantity=request.quantity,
    )

    return CreateItemResponse(success=True, data=item)


@router.get(
    "/{item_id}",
    response_model=GetItemResponse,
    summary="Get item by ID",
    dependencies=[rate_limit(RateLimitTier.ITEMS_READ)],
)
async def get_item(
    item_id: ObjectIdPath,
    item_service: ItemService = Depends(get_item_service),
):
    item = await item_service.get_item(item_id)
    return GetItemResponse(success=True, data=item)


@router.put(
    "/{item_id}",
    response_model=UpdateItemResponse,
    summary="Update an item",
    dependencies=[rate_limit(RateLimitTier.ITEMS_WRITE)],
)
async def update_item(
    item_id: ObjectIdPath,
    request: UpdateItemRequest,
    current_user: dict = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service),
):
    item = await item_service.update_item(
        item_id=item_id,
        actor_user_id=current_user["user_id"],
        actor_role=current_user.get("role", "user"),
        name=request.name,
        description=request.description,
        category=request.category,
        status=request.status.value if request.status else None,
        price=request.price,
        quantity=request.quantity,
    )

    return UpdateItemResponse(success=True, data=item)


@router.delete(
    "/{item_id}",
    response_model=DeleteItemResponse,
    summary="Delete an item",
    dependencies=[rate_limit(RateLimitTier.ITEMS_WRITE)],
)
async def delete_item(
    item_id: ObjectIdPath,
    current_user: dict = Depends(get_current_user),
    item_service: ItemService = Depends(get_item_service),
):
    await item_service.delete_item(
        item_id=item_id,
        actor_user_id=current_user["user_id"],
        actor_role=current_user.get("role", "user"),
    )
    return DeleteItemResponse(success=True, message="Item deleted successfully")
