
import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.dependencies import get_db, get_optional_current_user
from app.models import Restaurant, Dish, User


router = APIRouter(
    prefix="/api",
    tags=["Restaurant Catalog"],
)

ROAD_DISTANCE_FACTOR = 1.3
AVERAGE_SPEED_KMPH = 20


def calculate_distance_km(lat1, lng1, lat2, lng2):
    """Calculate approximate straight-line distance using Haversine."""
    radius_km = 6371

    lat1, lng1, lat2, lng2 = map(
        math.radians,
        [lat1, lng1, lat2, lng2],
    )

    delta_lat = lat2 - lat1
    delta_lng = lng2 - lng1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    # Protect against floating-point rounding errors.
    a = max(0.0, min(1.0, a))

    return 2 * radius_km * math.asin(math.sqrt(a))


def calculate_travel_minutes(user_lat, user_lng, restaurant):
    """Estimate travel time using approximate road distance and speed."""
    distance = calculate_distance_km(
        user_lat,
        user_lng,
        restaurant.lat,
        restaurant.lng,
    )

    road_distance = distance * ROAD_DISTANCE_FACTOR

    return math.ceil(
        road_distance / AVERAGE_SPEED_KMPH * 60
    )


@router.get("/restaurants")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    is_open: bool | None = None,
    veg_only: bool = False,
    max_price: int | None = Query(default=None, ge=0),
    max_eta: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
):
    # An explicitly supplied city takes priority over the saved city.
    selected_city = city.strip() if city and city.strip() else None

    if selected_city is None and current_user:
        selected_city = current_user.city

    query = db.query(Restaurant)

    if selected_city:
        query = query.filter(
            Restaurant.city.ilike(f"%{selected_city}%")
        )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine.strip()}%")
        )

    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)

    if is_open is not None:
        query = query.filter(Restaurant.is_open == is_open)

    # Apply all dish filters to the same dish.
    dish_query = db.query(Dish.id).filter(
        Dish.restaurant_id == Restaurant.id
    )

    if veg_only:
        dish_query = dish_query.filter(Dish.veg_type == "veg")

    if max_price is not None:
        dish_query = dish_query.filter(Dish.price <= max_price)

    if veg_only or max_price is not None:
        query = query.filter(dish_query.exists())

    # Use restaurant ID as a tie-breaker for stable ordering.
    restaurants = query.order_by(
        Restaurant.rating.desc(),
        Restaurant.id.asc(),
    ).all()

    # Use saved coordinates when available.
    user_lat = current_user.lat if current_user else None
    user_lng = current_user.lng if current_user else None

    # Otherwise estimate the user's location using the selected
    # city's average restaurant coordinates.
    if max_eta is not None and not (
        user_lat is not None and user_lng is not None
    ):
        if not selected_city:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Provide a city or save your location "
                    "to filter by ETA"
                ),
            )

        city_coordinates = db.query(
            func.avg(Restaurant.lat),
            func.avg(Restaurant.lng),
        ).filter(
            Restaurant.city.ilike(f"%{selected_city}%")
        ).first()

        if not city_coordinates or city_coordinates[0] is None:
            raise HTTPException(
                status_code=422,
                detail="Cannot estimate delivery time for this city",
            )

        user_lat, user_lng = city_coordinates

    # Fetch matching dishes in one query to avoid N+1 queries.
    restaurant_ids = [restaurant.id for restaurant in restaurants]

    matching_dishes = []

    if restaurant_ids:
        dish_query = db.query(Dish).filter(
            Dish.restaurant_id.in_(restaurant_ids)
        )

        if veg_only:
            dish_query = dish_query.filter(Dish.veg_type == "veg")

        if max_price is not None:
            dish_query = dish_query.filter(Dish.price <= max_price)

        matching_dishes = dish_query.all()

    dishes_by_restaurant = {}

    for dish in matching_dishes:
        dishes_by_restaurant.setdefault(
            dish.restaurant_id,
            [],
        ).append(dish)

    results = []

    for restaurant in restaurants:
        dishes = dishes_by_restaurant.get(restaurant.id, [])

        estimated_eta = None

        if (
            user_lat is not None
            and user_lng is not None
            and dishes
        ):
            travel_minutes = calculate_travel_minutes(
                user_lat,
                user_lng,
                restaurant,
            )

            estimated_eta = min(
                (dish.prep_minutes or 0) + travel_minutes
                for dish in dishes
            )

        if max_eta is not None:
            if estimated_eta is None or estimated_eta > max_eta:
                continue

        results.append({
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open,
            "price_band": restaurant.price_band,
            "estimated_eta_minutes": estimated_eta,
        })

    total_count = len(results)
    paginated_results = results[offset:offset + limit]

    return {
        "count": len(paginated_results),
        "total": total_count,
        "limit": limit,
        "offset": offset,
        "restaurants": paginated_results,
    }


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db),
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).order_by(Dish.name).all()

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "rating": restaurant.rating,
            "is_open": restaurant.is_open,
        },
        "dish_count": len(dishes),
        "menu": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating,
            }
            for dish in dishes
        ],
    }
