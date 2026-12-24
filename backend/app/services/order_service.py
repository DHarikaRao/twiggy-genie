
import hashlib
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.guardrails import check_dish
from app.models import (
    Cart,
    CartItem,
    Dish,
    Restaurant,
    Order,
    OrderItem,
    OrderConfirmation,
    User,
)
from app.services.delivery_estimator import calculate_travel_minutes


CONFIRMATION_TTL_MINUTES = 5
HIGH_VALUE_THRESHOLD = 2000

ORDER_STATUS_FLOW = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}

CANCELLABLE_STATUSES = ("PLACED", "ACCEPTED")


class OrderServiceError(Exception):
    def __init__(self, message, code, status_code=400):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


def _utc_now():
    return datetime.now(timezone.utc)


def _normalize_datetime(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _get_cart(db: Session, user_id: str):
    cart = db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()

    if cart is None:
        raise OrderServiceError(
            "Your cart is empty",
            "EMPTY_CART",
        )

    items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.user_id == user_id,
    ).order_by(
        CartItem.dish_id.asc()
    ).all()

    if not items:
        raise OrderServiceError(
            "Your cart is empty",
            "EMPTY_CART",
        )

    return cart, items


def _calculate_total(items):
    return sum(
        item.unit_price * item.quantity
        for item in items
    )


def _validate_budget(user: User, total: int):
    budget = user.default_budget

    # A missing budget means no configured spending limit.
    if budget is None:
        return

    if total > budget:
        raise OrderServiceError(
            (
                f"Your cart total is ₹{total}, which exceeds "
                f"your saved budget of ₹{budget}. "
                "Update your budget or remove items to continue."
            ),
            "BUDGET_EXCEEDED",
            400,
        )


def _create_cart_snapshot(cart, items, delivery_address):
    snapshot = {
        "cart_id": cart.id,
        "restaurant_id": cart.restaurant_id,
        "delivery_address": delivery_address,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "unit_price": item.unit_price,
                "quantity": item.quantity,
            }
            for item in items
        ],
    }

    serialized = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def _validate_cart(db, cart, items, user):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == cart.restaurant_id
    ).first()

    if restaurant is None:
        raise OrderServiceError(
            "Restaurant not found",
            "RESTAURANT_NOT_FOUND",
            404,
        )

    if not restaurant.is_open:
        raise OrderServiceError(
            "Restaurant is currently closed",
            "RESTAURANT_CLOSED",
        )

    for item in items:
        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if dish is None:
            raise OrderServiceError(
                f"Dish not found: {item.dish_id}",
                "DISH_NOT_FOUND",
                404,
            )

        reasons = check_dish(
            user,
            dish,
            restaurant,
        )

        if reasons:
            raise OrderServiceError(
                "A cart item violates your dietary or allergy restrictions",
                "DISH_SAFETY_CONFLICT",
            )

        if dish.restaurant_id != restaurant.id:
            raise OrderServiceError(
                "Cart contains a dish from another restaurant",
                "RESTAURANT_MISMATCH",
            )

        if item.quantity < 1 or item.quantity > 99:
            raise OrderServiceError(
                "Cart contains an invalid quantity",
                "INVALID_QUANTITY",
            )

    return restaurant


def _get_prep_minutes(db, items):
    return max(
        (
            db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first().prep_minutes or 0
        )
        for item in items
    )


def preview_order(db: Session, user: User):
    cart, items = _get_cart(db, user.id)

    if not user.address:
        raise OrderServiceError(
            "Please add a delivery address before ordering",
            "DELIVERY_ADDRESS_REQUIRED",
        )

    restaurant = _validate_cart(
        db,
        cart,
        items,
        user,
    )

    if user.lat is None or user.lng is None:
        raise OrderServiceError(
            "Delivery coordinates are required to estimate delivery",
            "DELIVERY_LOCATION_REQUIRED",
        )

    total = _calculate_total(items)
    _validate_budget(user, total)

    prep_minutes = _get_prep_minutes(db, items)

    travel_minutes = calculate_travel_minutes(
        user.lat,
        user.lng,
        restaurant,
    )

    now = _utc_now()

    db.query(OrderConfirmation).filter(
        OrderConfirmation.user_id == user.id,
        OrderConfirmation.cart_id == cart.id,
        OrderConfirmation.used_at.is_(None),
        OrderConfirmation.revoked_at.is_(None),
    ).update(
        {"revoked_at": now},
        synchronize_session=False,
    )

    snapshot_hash = _create_cart_snapshot(
        cart,
        items,
        user.address,
    )

    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_id=cart.id,
        cart_snapshot_hash=snapshot_hash,
        total_amount=total,
        high_value=total > HIGH_VALUE_THRESHOLD,
        expires_at=now + timedelta(
            minutes=CONFIRMATION_TTL_MINUTES
        ),
    )

    db.add(confirmation)
    db.commit()
    db.refresh(confirmation)

    return {
        "confirmation_id": confirmation.id,
        "cart_id": cart.id,
        "restaurant_id": restaurant.id,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "unit_price": item.unit_price,
                "quantity": item.quantity,
                "line_total": item.unit_price * item.quantity,
            }
            for item in items
        ],
        "total_amount": total,
        "prep_minutes": prep_minutes,
        "travel_minutes": travel_minutes,
        "estimated_delivery_minutes": (
            prep_minutes + travel_minutes
        ),
        "delivery_address": user.address,
        "high_value": confirmation.high_value,
        "requires_explicit_confirmation": True,
        "expires_at": confirmation.expires_at.isoformat(),
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    confirm_high_value: bool = False,
):
    if not confirmation_id:
        raise OrderServiceError(
            "Confirmation ID is required",
            "CONFIRMATION_REQUIRED",
        )

    cart, items = _get_cart(db, user.id)

    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.id == confirmation_id,
        OrderConfirmation.user_id == user.id,
        OrderConfirmation.cart_id == cart.id,
    ).first()

    if confirmation is None:
        raise OrderServiceError(
            "Confirmation not found",
            "INVALID_CONFIRMATION",
            404,
        )

    now = _utc_now()
    expires_at = _normalize_datetime(
        confirmation.expires_at
    )

    if confirmation.used_at is not None:
        raise OrderServiceError(
            "This confirmation has already been used",
            "CONFIRMATION_ALREADY_USED",
            409,
        )

    if confirmation.revoked_at is not None:
        raise OrderServiceError(
            "This confirmation has been revoked",
            "CONFIRMATION_REVOKED",
            409,
        )

    if expires_at <= now:
        raise OrderServiceError(
            "This confirmation has expired. Preview your order again.",
            "CONFIRMATION_EXPIRED",
            409,
        )

    # Require a separate acknowledgement for orders above the threshold.
    # This check happens before the confirmation is consumed.
    if confirmation.high_value and not confirm_high_value:
        raise OrderServiceError(
            "This order exceeds ₹2,000. Explicit high-value confirmation is required.",
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
            409,
        )

    if not user.address:
        raise OrderServiceError(
            "Please add a delivery address before ordering",
            "DELIVERY_ADDRESS_REQUIRED",
        )

    restaurant = _validate_cart(
        db,
        cart,
        items,
        user,
    )

    current_total = _calculate_total(items)

    # Recheck the latest saved budget at final placement.
    _validate_budget(user, current_total)

    current_hash = _create_cart_snapshot(
        cart,
        items,
        user.address,
    )

    if current_hash != confirmation.cart_snapshot_hash:
        raise OrderServiceError(
            "Your cart has changed. Preview your order again.",
            "CART_CHANGED",
            409,
        )

    if current_total != confirmation.total_amount:
        raise OrderServiceError(
            "Order total has changed. Preview your order again.",
            "TOTAL_CHANGED",
            409,
        )

    if user.lat is None or user.lng is None:
        raise OrderServiceError(
            "Delivery coordinates are required",
            "DELIVERY_LOCATION_REQUIRED",
        )

    prep_minutes = _get_prep_minutes(db, items)

    travel_minutes = calculate_travel_minutes(
        user.lat,
        user.lng,
        restaurant,
    )

    # Atomically consume the confirmation exactly once.
    consume_result = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.revoked_at.is_(None),
            OrderConfirmation.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(
            synchronize_session=False
        )
    )

    if consume_result.rowcount != 1:
        db.rollback()
        raise OrderServiceError(
            "Confirmation is no longer valid",
            "CONFIRMATION_UNAVAILABLE",
            409,
        )

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=confirmation.id,
        status="PLACED",
        total_amount=current_total,
        delivery_address=user.address,
        prep_minutes=prep_minutes,
        travel_minutes=travel_minutes,
    )

    db.add(order)
    db.flush()

    for item in items:
        order_item = OrderItem(
            user_id=user.id,
            order_id=order.id,
            dish_id=item.dish_id,
            dish_name=item.dish_name,
            unit_price=item.unit_price,
            quantity=item.quantity,
        )
        db.add(order_item)

    # Clear the purchased cart in the same transaction.
    for item in items:
        db.delete(item)

    cart.restaurant_id = None

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(order)

    return {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "delivery_address": order.delivery_address,
        "estimated_delivery_minutes": (
            order.prep_minutes + order.travel_minutes
        ),
        "message": "Order placed successfully",
    }


def _get_owned_order(db, user_id, order_id):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user_id,
    ).first()

    if order is None:
        raise OrderServiceError(
            "Order not found",
            "ORDER_NOT_FOUND",
            404,
        )

    return order


def _build_order_response(order):
    return {
        "order_id": order.id,
        "status": order.status,
        "restaurant_id": order.restaurant_id,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "unit_price": item.unit_price,
                "quantity": item.quantity,
                "line_total": item.unit_price * item.quantity,
            }
            for item in order.items
        ],
        "total_amount": order.total_amount,
        "delivery_address": order.delivery_address,
        "prep_minutes": order.prep_minutes,
        "travel_minutes": order.travel_minutes,
        "estimated_delivery_minutes": (
            order.prep_minutes + order.travel_minutes
        ),
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
        "cancelled_at": (
            order.cancelled_at.isoformat()
            if order.cancelled_at
            else None
        ),
    }


def track_order(db: Session, user: User, order_id: str):
    order = _get_owned_order(
        db,
        user.id,
        order_id,
    )

    return _build_order_response(order)


def cancel_order(db: Session, user: User, order_id: str):
    order = _get_owned_order(
        db,
        user.id,
        order_id,
    )

    if order.status not in CANCELLABLE_STATUSES:
        raise OrderServiceError(
            f"Orders in {order.status} status cannot be cancelled",
            "ORDER_NOT_CANCELLABLE",
            409,
        )

    now = _utc_now()

    result = db.execute(
        update(Order)
        .where(
            Order.id == order_id,
            Order.user_id == user.id,
            Order.status.in_(CANCELLABLE_STATUSES),
        )
        .values(
            status="CANCELLED",
            cancelled_at=now,
        )
        .execution_options(
            synchronize_session=False
        )
    )

    if result.rowcount != 1:
        db.rollback()
        raise OrderServiceError(
            "Order status changed and cancellation could not be completed",
            "ORDER_CANCELLATION_CONFLICT",
            409,
        )

    db.commit()
    db.expire_all()

    cancelled_order = _get_owned_order(
        db,
        user.id,
        order_id,
    )

    return _build_order_response(cancelled_order)


def advance_order_status(db: Session, user: User, order_id: str):
    order = _get_owned_order(
        db,
        user.id,
        order_id,
    )

    next_status = ORDER_STATUS_FLOW.get(order.status)

    if next_status is None:
        raise OrderServiceError(
            f"Order cannot advance from {order.status}",
            "ORDER_STATUS_TERMINAL",
            409,
        )

    current_status = order.status

    result = db.execute(
        update(Order)
        .where(
            Order.id == order_id,
            Order.user_id == user.id,
            Order.status == current_status,
        )
        .values(status=next_status)
        .execution_options(
            synchronize_session=False
        )
    )

    if result.rowcount != 1:
        db.rollback()
        raise OrderServiceError(
            "Order status changed before the update could complete",
            "ORDER_STATUS_CONFLICT",
            409,
        )

    db.commit()
    db.expire_all()

    updated_order = _get_owned_order(
        db,
        user.id,
        order_id,
    )

    return _build_order_response(updated_order)
