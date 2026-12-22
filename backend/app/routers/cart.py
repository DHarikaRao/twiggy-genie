from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_db, get_current_user
from app.guardrails import check_dish
from app.models import Cart, CartItem, Dish, Restaurant, User


router = APIRouter(
    prefix="/api/cart",
    tags=["Shopping Cart"],
)


class AddCartItemRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=100)
    quantity: int = Field(default=1, ge=1, le=99)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=99)


def _get_user_cart(db: Session, user_id: str):
    return db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()


def _get_or_create_user_cart(db: Session, user_id: str):
    cart = _get_user_cart(db, user_id)

    if cart is None:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.flush()

    return cart


def _build_cart_response(db: Session, cart: Cart | None, user_id: str):
    if cart is None:
        return {
            "id": None,
            "restaurant_id": None,
            "items": [],
            "item_count": 0,
            "total_amount": 0,
        }

    items = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.user_id == user_id,
    ).order_by(
        CartItem.id.asc()
    ).all()

    item_results = []
    total_amount = 0
    item_count = 0

    for item in items:
        line_total = item.unit_price * item.quantity
        total_amount += line_total
        item_count += item.quantity

        item_results.append({
            "id": item.id,
            "dish_id": item.dish_id,
            "dish_name": item.dish_name,
            "unit_price": item.unit_price,
            "quantity": item.quantity,
            "line_total": line_total,
        })

    return {
        "id": cart.id,
        "restaurant_id": cart.restaurant_id,
        "items": item_results,
        "item_count": item_count,
        "total_amount": total_amount,
    }


def _validate_dish_for_user(
    db: Session,
    dish_id: str,
    user: User,
):
    dish = db.query(Dish).filter(
        Dish.id == dish_id
    ).first()

    if dish is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dish not found",
        )

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Restaurant not found",
        )

    safety_reasons = check_dish(
        user,
        dish,
        restaurant,
    )

    if safety_reasons:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "This dish cannot be added to your cart",
                "reasons": safety_reasons,
            },
        )

    return dish, restaurant


@router.get("")
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = _get_user_cart(db, current_user.id)

    return _build_cart_response(
        db,
        cart,
        current_user.id,
    )


@router.post("/items", status_code=status.HTTP_201_CREATED)
def add_cart_item(
    payload: AddCartItemRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dish, restaurant = _validate_dish_for_user(
        db,
        payload.dish_id,
        current_user,
    )

    cart = _get_or_create_user_cart(
        db,
        current_user.id,
    )

    if cart.restaurant_id and cart.restaurant_id != restaurant.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Your cart already contains items from another "
                "restaurant. Remove those items before switching."
            ),
        )

    existing_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.user_id == current_user.id,
        CartItem.dish_id == dish.id,
    ).first()

    if existing_item:
        new_quantity = existing_item.quantity + payload.quantity

        if new_quantity > 99:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Maximum quantity per dish is 99",
            )

        existing_item.quantity = new_quantity
    else:
        new_item = CartItem(
            user_id=current_user.id,
            cart_id=cart.id,
            dish_id=dish.id,
            dish_name=dish.name,
            unit_price=dish.price,
            quantity=payload.quantity,
        )
        db.add(new_item)

    cart.restaurant_id = restaurant.id

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(cart)

    return _build_cart_response(
        db,
        cart,
        current_user.id,
    )


@router.patch("/items/{item_id}")
def update_cart_item(
    item_id: str,
    payload: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = _get_user_cart(
        db,
        current_user.id,
    )

    if cart is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart not found",
        )

    item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.cart_id == cart.id,
        CartItem.user_id == current_user.id,
    ).first()

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found",
        )

    dish, restaurant = _validate_dish_for_user(
        db,
        item.dish_id,
        current_user,
    )

    if restaurant.id != cart.restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cart restaurant does not match the dish restaurant",
        )

    item.quantity = payload.quantity

    # Refresh the stored price and name from the current catalog.
    item.unit_price = dish.price
    item.dish_name = dish.name

    db.commit()
    db.refresh(cart)

    return _build_cart_response(
        db,
        cart,
        current_user.id,
    )


@router.delete("/items/{item_id}")
def remove_cart_item(
    item_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cart = _get_user_cart(
        db,
        current_user.id,
    )

    if cart is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart not found",
        )

    item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.cart_id == cart.id,
        CartItem.user_id == current_user.id,
    ).first()

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found",
        )

    db.delete(item)
    db.flush()

    remaining_items = db.query(CartItem.id).filter(
        CartItem.cart_id == cart.id,
        CartItem.user_id == current_user.id,
    ).first()

    if remaining_items is None:
        cart.restaurant_id = None

    db.commit()
    db.refresh(cart)

    return _build_cart_response(
        db,
        cart,
        current_user.id,
    )