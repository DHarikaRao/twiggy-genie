
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.auth.dependencies import get_db, get_optional_current_user
from app.guardrails import check_dish
from app.models import Restaurant, Dish, User
from app.services.profile_normalizer import normalize_city
from app.services.delivery_estimator import calculate_delivery_eta


router = APIRouter(
    prefix="/api",
    tags=["Restaurant Catalog"],
)


@router.get("/restaurants")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    q: str | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    is_open: bool | None = None,
    include_closed: bool = False,
    veg_only: bool = False,
    max_price: int | None = Query(default=None, ge=0),
    max_eta: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
):
    # Resolve the requested city or the user's saved city.
    selected_city = city.strip() if city and city.strip() else None

    if selected_city is None and current_user:
        selected_city = current_user.city

    if selected_city:
        try:
            selected_city = normalize_city(selected_city)
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            ) from exc

    search_term = q.strip() if q and q.strip() else None
    cuisine_term = cuisine.strip() if cuisine and cuisine.strip() else None

    query = db.query(Restaurant)

    if selected_city:
        query = query.filter(
            Restaurant.city == selected_city
        )

    if cuisine_term:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine_term}%")
        )

    if min_rating is not None:
        query = query.filter(
            Restaurant.rating >= min_rating
        )

    # Explicit is_open takes priority over include_closed.
    if is_open is not None:
        query = query.filter(
            Restaurant.is_open == is_open
        )
    elif not include_closed:
        query = query.filter(
            Restaurant.is_open.is_(True)
        )

    # Build one correlated dish query so all dish filters
    # must match the same dish.
    dish_filter = db.query(Dish.id).filter(
        Dish.restaurant_id == Restaurant.id
    )

    if veg_only:
        dish_filter = dish_filter.filter(
            Dish.veg_type == "veg"
        )

    if max_price is not None:
        dish_filter = dish_filter.filter(
            Dish.price <= max_price
        )

    if min_spice is not None:
        dish_filter = dish_filter.filter(
            Dish.spice_level >= min_spice
        )

    # q can match the restaurant name, cuisine, or a dish name.
    if search_term:
        dish_name_filter = dish_filter.filter(
            Dish.name.ilike(f"%{search_term}%")
        )

        query = query.filter(
            or_(
                Restaurant.name.ilike(f"%{search_term}%"),
                Restaurant.cuisine.ilike(f"%{search_term}%"),
                dish_name_filter.exists(),
            )
        )
    elif veg_only or max_price is not None or min_spice is not None:
        query = query.filter(
            dish_filter.exists()
        )

    restaurants = query.order_by(
        Restaurant.rating.desc(),
        Restaurant.id.asc(),
    ).all()

    # Resolve the delivery origin.
    user_lat = current_user.lat if current_user else None
    user_lng = current_user.lng if current_user else None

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
            Restaurant.city == selected_city
        ).first()

        if (
            not city_coordinates
            or city_coordinates[0] is None
            or city_coordinates[1] is None
        ):
            raise HTTPException(
                status_code=422,
                detail="Cannot estimate delivery time for this city",
            )

        user_lat, user_lng = city_coordinates

    # Fetch eligible dishes in one query.
    restaurant_ids = [
        restaurant.id
        for restaurant in restaurants
    ]

    matching_dishes = []

    if restaurant_ids:
        matching_query = db.query(Dish).filter(
            Dish.restaurant_id.in_(restaurant_ids)
        )

        if veg_only:
            matching_query = matching_query.filter(
                Dish.veg_type == "veg"
            )

        if max_price is not None:
            matching_query = matching_query.filter(
                Dish.price <= max_price
            )

        if min_spice is not None:
            matching_query = matching_query.filter(
                Dish.spice_level >= min_spice
            )

        matching_dishes = matching_query.order_by(
            Dish.name.asc(),
            Dish.id.asc(),
        ).all()

    dishes_by_restaurant = {}

    for dish in matching_dishes:
        dishes_by_restaurant.setdefault(
            dish.restaurant_id,
            [],
        ).append(dish)

    results = []

    for restaurant in restaurants:
        candidate_dishes = dishes_by_restaurant.get(
            restaurant.id,
            [],
        )

        # A restaurant-name or cuisine match should retain all
        # eligible dishes. Only a dish-name match narrows the dishes.
        if search_term:
            restaurant_name_matches = (
                search_term.casefold()
                in (restaurant.name or "").casefold()
            )

            cuisine_matches = (
                search_term.casefold()
                in (restaurant.cuisine or "").casefold()
            )

            if not restaurant_name_matches and not cuisine_matches:
                candidate_dishes = [
                    dish
                    for dish in candidate_dishes
                    if search_term.casefold()
                    in (dish.name or "").casefold()
                ]

        # Apply profile guardrails to authenticated users.
        if current_user:
            safe_dishes = [
                dish
                for dish in candidate_dishes
                if not check_dish(
                    current_user,
                    dish,
                    restaurant,
                )
            ]
        else:
            safe_dishes = candidate_dishes

        # Never recommend a restaurant without a safe matching dish
        # to an authenticated user.
        if current_user and not safe_dishes:
            continue

        estimated_eta = None
        dish_results = []

        for dish in safe_dishes:
            dish_eta = None

            if user_lat is not None and user_lng is not None:
                dish_eta = calculate_delivery_eta(
                    user_lat,
                    user_lng,
                    restaurant,
                    dish,
                )

            if dish_eta is not None:
                if estimated_eta is None:
                    estimated_eta = dish_eta
                else:
                    estimated_eta = min(
                        estimated_eta,
                        dish_eta,
                    )

            dish_results.append({
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "estimated_eta_minutes": dish_eta,
            })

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
            "dishes": dish_results[:5],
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
    current_user: User | None = Depends(get_optional_current_user),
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
    ).order_by(
        Dish.name.asc(),
        Dish.id.asc(),
    ).all()

    menu = []

    for dish in dishes:
        safety_reasons = (
            check_dish(current_user, dish, restaurant)
            if current_user
            else None
        )

        menu.append({
            "id": dish.id,
            "name": dish.name,
            "veg_type": dish.veg_type,
            "jain_friendly": dish.jain_friendly,
            "spice_level": dish.spice_level,
            "allergens": dish.allergens,
            "price": dish.price,
            "prep_minutes": dish.prep_minutes,
            "rating": dish.rating,
            "safe": (
                not safety_reasons
                if safety_reasons is not None
                else None
            ),
            "safety_reasons": safety_reasons,
        })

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
        "menu": menu,
    }
