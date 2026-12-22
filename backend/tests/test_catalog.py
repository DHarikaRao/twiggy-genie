
from app.models import Restaurant, Dish


def add_restaurant(
    db,
    restaurant_id,
    name,
    city="Hyderabad",
    rating=4.0,
    cuisine="Indian",
    is_open=True,
):
    restaurant = Restaurant(
        id=restaurant_id,
        name=name,
        city=city,
        cuisine=cuisine,
        lat=17.385,
        lng=78.486,
        rating=rating,
        is_open=is_open,
        price_band=2,
    )
    db.add(restaurant)
    db.flush()
    return restaurant


def add_dish(
    db,
    dish_id,
    name,
    restaurant_id,
    veg_type="veg",
    price=150,
    prep_minutes=15,
):
    dish = Dish(
        id=dish_id,
        restaurant_id=restaurant_id,
        name=name,
        veg_type=veg_type,
        jain_friendly=True,
        spice_level=2,
        allergens=[],
        price=price,
        prep_minutes=prep_minutes,
        rating=4.0,
    )
    db.add(dish)
    db.flush()
    return dish


def create_authenticated_user(
    client,
    email="cataloguser@gmail.com",
    city="Hyderabad",
    lat=None,
    lng=None,
):
    payload = {
        "name": "Catalog User",
        "email": email,
        "password": "TestPass123!",
        "city": city,
        "lat": lat,
        "lng": lng,
    }

    response = client.post(
        "/api/auth/signup",
        json=payload,
    )

    assert response.status_code == 200
    return response.json()["access_token"]


# --------------------------------------------------
# Basic catalog tests
# --------------------------------------------------

def test_search_restaurants_returns_catalog(client, db_session):
    add_restaurant(db_session, "R001", "Hyderabad Kitchen")
    add_dish(db_session, "D001", "Veg Biryani", "R001")

    response = client.get("/api/restaurants")

    assert response.status_code == 200

    data = response.json()

    assert data["count"] == 1
    assert data["total"] == 1
    assert data["restaurants"][0]["id"] == "R001"


def test_search_restaurants_filters_by_city(client, db_session):
    add_restaurant(db_session, "R001", "Hyderabad Kitchen")
    add_restaurant(
        db_session,
        "R002",
        "Bengaluru Kitchen",
        city="Bengaluru",
    )

    response = client.get(
        "/api/restaurants",
        params={"city": "Hyderabad"},
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["restaurants"][0]["city"] == "Hyderabad"


def test_search_restaurants_filters_by_cuisine(client, db_session):
    add_restaurant(
        db_session,
        "R001",
        "Italian Kitchen",
        cuisine="Italian",
    )
    add_restaurant(
        db_session,
        "R002",
        "Indian Kitchen",
        cuisine="Indian",
    )

    response = client.get(
        "/api/restaurants",
        params={"cuisine": "Italian"},
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["restaurants"][0]["id"] == "R001"


def test_search_restaurants_filters_by_min_rating(client, db_session):
    add_restaurant(db_session, "R001", "High Rated", rating=4.8)
    add_restaurant(db_session, "R002", "Low Rated", rating=3.2)

    response = client.get(
        "/api/restaurants",
        params={"min_rating": 4.5},
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["restaurants"][0]["id"] == "R001"


def test_search_restaurants_filters_by_open_status(client, db_session):
    add_restaurant(
        db_session,
        "R001",
        "Open Restaurant",
        is_open=True,
    )
    add_restaurant(
        db_session,
        "R002",
        "Closed Restaurant",
        is_open=False,
    )

    response = client.get(
        "/api/restaurants",
        params={"is_open": True},
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["restaurants"][0]["id"] == "R001"


# --------------------------------------------------
# Dish filter tests
# --------------------------------------------------

def test_search_restaurants_filters_vegetarian_dishes(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Veg Restaurant")
    add_dish(
        db_session,
        "D001",
        "Paneer Curry",
        "R001",
        veg_type="veg",
    )

    add_restaurant(db_session, "R002", "Nonveg Restaurant")
    add_dish(
        db_session,
        "D002",
        "Chicken Curry",
        "R002",
        veg_type="nonveg",
    )

    response = client.get(
        "/api/restaurants",
        params={"veg_only": True},
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["restaurants"][0]["id"] == "R001"


def test_search_restaurants_filters_by_max_price(client, db_session):
    add_restaurant(db_session, "R001", "Affordable Restaurant")
    add_dish(
        db_session,
        "D001",
        "Budget Meal",
        "R001",
        price=100,
    )

    add_restaurant(db_session, "R002", "Expensive Restaurant")
    add_dish(
        db_session,
        "D002",
        "Premium Meal",
        "R002",
        price=500,
    )

    response = client.get(
        "/api/restaurants",
        params={"max_price": 150},
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["restaurants"][0]["id"] == "R001"


def test_combined_dish_filters_must_match_same_dish(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Incorrect Match")

    add_dish(
        db_session,
        "D001",
        "Expensive Veg Meal",
        "R001",
        veg_type="veg",
        price=300,
    )

    add_dish(
        db_session,
        "D002",
        "Cheap Chicken Meal",
        "R001",
        veg_type="nonveg",
        price=100,
    )

    add_restaurant(db_session, "R002", "Correct Match")

    add_dish(
        db_session,
        "D003",
        "Cheap Veg Meal",
        "R002",
        veg_type="veg",
        price=100,
    )

    response = client.get(
        "/api/restaurants",
        params={
            "veg_only": True,
            "max_price": 150,
        },
    )

    assert response.status_code == 200

    restaurant_ids = [
        restaurant["id"]
        for restaurant in response.json()["restaurants"]
    ]

    assert restaurant_ids == ["R002"]


# --------------------------------------------------
# Pagination tests
# --------------------------------------------------

def test_search_restaurants_supports_pagination(client, db_session):
    for index in range(3):
        restaurant_id = f"R00{index + 1}"

        add_restaurant(
            db_session,
            restaurant_id,
            f"Restaurant {index + 1}",
            rating=4.0 + index * 0.1,
        )

    response = client.get(
        "/api/restaurants",
        params={
            "limit": 1,
            "offset": 1,
        },
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["total"] == 3
    assert response.json()["limit"] == 1
    assert response.json()["offset"] == 1


# --------------------------------------------------
# Delivery ETA tests
# --------------------------------------------------

def test_eta_filter_requires_city_or_user_location(client):
    response = client.get(
        "/api/restaurants",
        params={"max_eta": 30},
    )

    assert response.status_code == 422


def test_eta_filter_uses_preparation_time(client, db_session):
    add_restaurant(db_session, "R001", "Nearby Restaurant")

    add_dish(
        db_session,
        "D001",
        "Quick Meal",
        "R001",
        prep_minutes=15,
    )

    response = client.get(
        "/api/restaurants",
        params={
            "city": "Hyderabad",
            "max_eta": 15,
        },
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1

    assert (
        response.json()["restaurants"][0]["estimated_eta_minutes"]
        == 15
    )


def test_eta_filter_excludes_slow_restaurants(client, db_session):
    add_restaurant(db_session, "R001", "Slow Restaurant")

    add_dish(
        db_session,
        "D001",
        "Slow Meal",
        "R001",
        prep_minutes=30,
    )

    response = client.get(
        "/api/restaurants",
        params={
            "city": "Hyderabad",
            "max_eta": 20,
        },
    )

    assert response.status_code == 200
    assert response.json()["count"] == 0


def test_eta_uses_authenticated_user_coordinates(client, db_session):
    add_restaurant(db_session, "R001", "Nearby Restaurant")

    add_dish(
        db_session,
        "D001",
        "Quick Meal",
        "R001",
        prep_minutes=15,
    )

    token = create_authenticated_user(
        client,
        email="locationuser@gmail.com",
        lat=17.385,
        lng=78.486,
    )

    response = client.get(
        "/api/restaurants",
        params={"max_eta": 15},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    restaurants = response.json()["restaurants"]

    assert len(restaurants) == 1
    assert restaurants[0]["id"] == "R001"
    assert restaurants[0]["estimated_eta_minutes"] == 15


# --------------------------------------------------
# Menu endpoint tests
# --------------------------------------------------

def test_get_menu_returns_404_for_unknown_restaurant(client):
    response = client.get("/api/restaurants/UNKNOWN/menu")

    assert response.status_code == 404
    assert response.json()["detail"] == "Restaurant not found"


# --------------------------------------------------
# Authentication-aware catalog tests
# --------------------------------------------------

def test_authenticated_search_defaults_to_saved_city(
    client,
    db_session,
):
    add_restaurant(
        db_session,
        "R001",
        "Hyderabad Kitchen",
        city="Hyderabad",
    )
    add_restaurant(
        db_session,
        "R002",
        "Bengaluru Kitchen",
        city="Bengaluru",
    )

    token = create_authenticated_user(client)

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    restaurants = response.json()["restaurants"]

    assert [restaurant["id"] for restaurant in restaurants] == ["R001"]


def test_explicit_city_overrides_saved_city(client, db_session):
    add_restaurant(
        db_session,
        "R001",
        "Hyderabad Kitchen",
        city="Hyderabad",
    )
    add_restaurant(
        db_session,
        "R002",
        "Bengaluru Kitchen",
        city="Bengaluru",
    )

    token = create_authenticated_user(client)

    response = client.get(
        "/api/restaurants",
        params={"city": "Bengaluru"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    restaurants = response.json()["restaurants"]

    assert [restaurant["id"] for restaurant in restaurants] == ["R002"]


def test_invalid_bearer_token_returns_401(client, db_session):
    add_restaurant(db_session, "R001", "Hyderabad Kitchen")

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
