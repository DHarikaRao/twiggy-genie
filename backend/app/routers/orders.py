
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.dependencies import get_db, get_current_user
from app.models import User
from app.services.order_service import (
    OrderServiceError,
    preview_order as create_order_preview,
    place_order as create_order,
    track_order as get_order_tracking,
    cancel_order as cancel_existing_order,
    advance_order_status,
)


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"],
)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(
        min_length=1,
        max_length=100,
    )
    confirm_high_value: bool = False


def _raise_service_error(error: OrderServiceError):
    raise HTTPException(
        status_code=error.status_code,
        detail={
            "code": error.code,
            "message": error.message,
        },
    )


@router.post("/preview")
def preview_order(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_order_preview(
            db,
            current_user,
        )
    except OrderServiceError as error:
        _raise_service_error(error)


@router.post("", status_code=status.HTTP_201_CREATED)
def place_order(
    payload: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_order(
            db,
            current_user,
            payload.confirmation_id,
            payload.confirm_high_value,
        )
    except OrderServiceError as error:
        _raise_service_error(error)


@router.get("/{order_id}")
def track_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return get_order_tracking(
            db,
            current_user,
            order_id,
        )
    except OrderServiceError as error:
        _raise_service_error(error)


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return cancel_existing_order(
            db,
            current_user,
            order_id,
        )
    except OrderServiceError as error:
        _raise_service_error(error)


@router.post("/{order_id}/advance")
def advance_status(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return advance_order_status(
            db,
            current_user,
            order_id,
        )
    except OrderServiceError as error:
        _raise_service_error(error)
