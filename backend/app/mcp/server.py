
from contextvars import ContextVar
from contextlib import contextmanager
from typing import Optional

from fastapi import HTTPException
from starlette.responses import JSONResponse

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from app.database import SessionLocal
from app.models import User
from app.auth.security import decode_access_token
from app.routers import catalog as catalog_router
from app.routers import cart as cart_router
from app.routers.cart import (
    AddCartItemRequest,
    UpdateCartItemRequest,
)
from app.services import order_service
from app.services.order_service import OrderServiceError
from app.services.profile_normalizer import normalize_diet


_authenticated_user_id: ContextVar[Optional[str]] = ContextVar(
    "authenticated_user_id",
    default=None,
)


SUPPORTED_CUISINES = {
    "biryani": "Biryani",
    "chinese": "Chinese",
    "desserts": "Desserts",
    "healthy": "Healthy",
    "north indian": "North Indian",
    "seafood": "Seafood",
    "south indian": "South Indian",
    "street food": "Street Food",
}


mcp = FastMCP(
    name="Twiggy Genie",
    instructions=(
        "Twiggy Genie is a food ordering assistant. "
        "Search restaurants and menus, manage the authenticated user's cart, "
        "preview orders, place confirmed orders, and track or cancel orders. "
        "Always inspect the cart and preview an order before placing it. "
        "Never attempt to bypass dietary, allergen, price, or confirmation rules. "
        "Jain is a dietary restriction, not a restaurant cuisine. "
        "For Jain-profile users, rely on authenticated Jain-safe filtering. "
        "When changing an existing cart item, use update_cart_item to SET "
        "the exact quantity. Do not use add_to_cart to change an existing "
        "quantity. Use view_cart first to obtain the exact item ID. "
        "Before removing an item, identify it from view_cart and confirm "
        "the intended item with the user when ambiguous. "
        "Never place or cancel an order without explicit user confirmation."
    ),
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "twiggy-genie-api-oxq8.onrender.com",
            "127.0.0.1:8000",
            "localhost:8000",
        ],
        allowed_origins=[
            "https://twiggy-genie-api-oxq8.onrender.com",
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        ],
    ),
)


class AuthenticatedMCPApp:
    """ASGI middleware requiring a valid Twiggy Genie bearer token."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode(
            "utf-8",
            errors="ignore",
        )

        if not authorization.startswith("Bearer "):
            response = JSONResponse(
                {"detail": "Bearer authentication is required"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        token = authorization[7:].strip()

        try:
            payload = decode_access_token(token)
            user_id = payload.get("sub")

            if not user_id:
                raise ValueError("Token does not contain a user ID")

            db = SessionLocal()

            try:
                user = db.query(User).filter(
                    User.id == user_id
                ).first()

                if not user or not user.is_active:
                    raise ValueError("User is missing or inactive")

            finally:
                db.close()

        except Exception:
            response = JSONResponse(
                {"detail": "Invalid or expired authentication token"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        context_token = _authenticated_user_id.set(user_id)

        try:
            await self.app(scope, receive, send)
        finally:
            _authenticated_user_id.reset(context_token)


@contextmanager
def authenticated_database():
    """Open a database session for the authenticated MCP user."""

    user_id = _authenticated_user_id.get()

    if not user_id:
        raise RuntimeError("Authentication context is unavailable")

    db = SessionLocal()

    try:
        user = db.query(User).filter(User.id == user_id).first()

        if not user or not user.is_active:
            raise RuntimeError("Authenticated user is unavailable")

        yield db, user

    finally:
        db.close()


def _http_error(error: HTTPException):
    return {
        "success": False,
        "error": str(error.detail),
        "status_code": error.status_code,
    }


def _order_error(error: OrderServiceError):
    return {
        "success": False,
        "error": error.message,
        "code": error.code,
        "status_code": error.status_code,
    }


@mcp.tool()
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    q: Optional[str] = None,
    min_rating: Optional[float] = None,
    min_spice: Optional[int] = None,
    is_open: Optional[bool] = None,
    include_closed: bool = False,
    veg_only: bool = False,
    max_price: Optional[float] = None,
    max_eta: Optional[int] = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    """
    Search restaurants using location, cuisine, rating, dietary,
    price and ETA filters.

    Only supported dataset cuisine categories are passed as cuisine
    filters. Unknown values such as meal names or dietary restrictions
    are ignored as cuisine filters.

    Jain is a dietary restriction, not a restaurant cuisine.
    The authenticated backend applies Jain dietary safety filtering.
    """

    try:
        with authenticated_database() as (db, user):

            effective_cuisine = None

            if isinstance(cuisine, str):
                cuisine_key = cuisine.strip().casefold()
                effective_cuisine = SUPPORTED_CUISINES.get(cuisine_key)

            try:
                user_diet = normalize_diet(user.diet)
            except (ValueError, AttributeError, TypeError):
                user_diet = None

            if (
                user_diet == "jain"
                and isinstance(cuisine, str)
                and cuisine.strip().casefold() == "jain"
            ):
                effective_cuisine = None

            return catalog_router.search_restaurants(
                city=city,
                cuisine=effective_cuisine,
                q=q,
                min_rating=min_rating,
                min_spice=min_spice,
                is_open=is_open,
                include_closed=include_closed,
                veg_only=veg_only,
                max_price=max_price,
                max_eta=max_eta,
                limit=limit,
                offset=offset,
                db=db,
                current_user=user,
            )

    except HTTPException as error:
        return _http_error(error)


@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get a restaurant's menu, including dietary and allergen safety information."""

    try:
        with authenticated_database() as (db, user):
            return catalog_router.get_menu(
                restaurant_id=restaurant_id,
                db=db,
                current_user=user,
            )
    except HTTPException as error:
        return _http_error(error)


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart after safety validation."""

    try:
        payload = AddCartItemRequest(
            dish_id=dish_id,
            quantity=quantity,
        )

        with authenticated_database() as (db, user):
            return cart_router.add_cart_item(
                payload=payload,
                db=db,
                current_user=user,
            )
    except HTTPException as error:
        return _http_error(error)


@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's current shopping cart and item IDs."""

    try:
        with authenticated_database() as (db, user):
            return cart_router.view_cart(
                db=db,
                current_user=user,
            )
    except HTTPException as error:
        return _http_error(error)


@mcp.tool()
def update_cart_item(item_id: str, quantity: int) -> dict:
    """
    Set an existing cart item's quantity to an exact value from 1 to 99.

    This replaces the quantity; it does not add to the current quantity.
    Obtain item_id from view_cart. The authenticated backend verifies
    ownership and revalidates dietary, allergen and catalog-price rules.
    """

    try:
        payload = UpdateCartItemRequest(quantity=quantity)

        with authenticated_database() as (db, user):
            result = cart_router.update_cart_item(
                item_id=item_id,
                payload=payload,
                db=db,
                current_user=user,
            )

            return {
                "success": True,
                "message": "Cart item quantity updated.",
                "quantity_set_to": quantity,
                "cart": result,
            }

    except HTTPException as error:
        return _http_error(error)


@mcp.tool()
def remove_cart_item(item_id: str) -> dict:
    """
    Remove one specific item from the authenticated user's cart.

    Obtain item_id from view_cart. The backend verifies ownership.
    """

    try:
        with authenticated_database() as (db, user):
            result = cart_router.remove_cart_item(
                item_id=item_id,
                db=db,
                current_user=user,
            )

            return {
                "success": True,
                "message": "Cart item removed.",
                "cart": result,
            }

    except HTTPException as error:
        return _http_error(error)


@mcp.tool()
def preview_order() -> dict:
    """Preview the cart and create a short-lived order confirmation ID."""

    try:
        with authenticated_database() as (db, user):
            return order_service.preview_order(
                db=db,
                user=user,
            )
    except OrderServiceError as error:
        return _order_error(error)


@mcp.tool()
def place_order(
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> dict:
    """
    Place an order using a valid, unexpired confirmation ID from preview_order.

    First show the complete preview to the user and obtain explicit
    confirmation. Never call this tool merely because the user asked
    to preview or review an order.

    For orders above Rs. 2,000, confirm_high_value must also be true
    after obtaining explicit confirmation from the user.
    """

    try:
        with authenticated_database() as (db, user):
            return order_service.place_order(
                db=db,
                user=user,
                confirmation_id=confirmation_id,
                confirm_high_value=confirm_high_value,
            )
    except OrderServiceError as error:
        return _order_error(error)


@mcp.tool()
def track_order(order_id: str) -> dict:
    """Track the status of an order belonging to the authenticated user."""

    try:
        with authenticated_database() as (db, user):
            return order_service.track_order(
                db=db,
                user=user,
                order_id=order_id,
            )
    except OrderServiceError as error:
        return _order_error(error)


@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """
    Cancel an eligible order belonging to the authenticated user.

    Obtain explicit user confirmation before calling this tool.
    """

    try:
        with authenticated_database() as (db, user):
            return order_service.cancel_order(
                db=db,
                user=user,
                order_id=order_id,
            )
    except OrderServiceError as error:
        return _order_error(error)
