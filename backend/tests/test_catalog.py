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
    spice_level=2,
    allergens=None,
    jain_friendly=True,
):
    dish = Dish(
        id=dish_id,
        restaurant_id=restaurant_id,
        name=name,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        spice_level=spice_level,
        allergens=allergens or [],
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
    diet="veg",
    allergens=None,
):
    payload = {
        "name": "Catalog User",
        "email": email,
        "password": "TestPass123!",
        "city": city,
        "lat": lat,
        "lng": lng,
        "diet": diet,
        "allergens": allergens or [],
    }

    response = client.post(
        "/api/auth/signup",
        json=payload,
    )

    assert response.status_code == 200, response.text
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
    assert [
        restaurant["id"]
        for restaurant in response.json()["restaurants"]
    ] == ["R001"]


def test_search_restaurants_filters_by_cuisine(client, db_session):
    add_restaurant(
        db_session,
        "R001",
        "Hyderabad Kitchen",
        cuisine="Indian",
    )
    add_restaurant(
        db_session,
        "R002",
        "Pizza House",
        cuisine="Italian",
    )

    response = client.get(
        "/api/restaurants",
        params={"cuisine": "Italian"},
    )

    assert response.status_code == 200
    assert [
        restaurant["id"]
        for restaurant in response.json()["restaurants"]
    ] == ["R002"]


def test_search_restaurants_filters_by_min_rating(client, db_session):
    add_restaurant(
        db_session,
        "R001",
        "Low Rated",
        rating=3.0,
    )
    add_restaurant(
        db_session,
        "R002",
        "High Rated",
        rating=4.5,
    )

    response = client.get(
        "/api/restaurants",
        params={"min_rating": 4.0},
    )

    assert response.status_code == 200
    assert [
        restaurant["id"]
        for restaurant in response.json()["restaurants"]
    ] == ["R002"]


def test_search_restaurants_filters_by_open_status(client, db_session):
    add_restaurant(
        db_session,
        "R001",
        "Open Kitchen",
        is_open=True,
    )
    add_restaurant(
        db_session,
        "R002",
        "Closed Kitchen",
        is_open=False,
    )

    response = client.get(
        "/api/restaurants",
        params={"is_open": False},
    )

    assert response.status_code == 200
    assert [
        restaurant["id"]
        for restaurant in response.json()["restaurants"]
    ] == ["R002"]


def test_search_restaurants_filters_vegetarian_dishes(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Mixed Kitchen")

    add_dish(
        db_session,
        "D001",
        "Veg Biryani",
        "R001",
        veg_type="veg",
    )
    add_dish(
        db_session,
        "D002",
        "Chicken Biryani",
        "R001",
        veg_type="nonveg",
    )

    response = client.get(
        "/api/restaurants",
        params={"veg_only": True},
    )

    assert response.status_code == 200

    restaurant = response.json()["restaurants"][0]

    assert restaurant["id"] == "R001"
    assert all(
        dish["veg_type"] == "veg"
        for dish in restaurant["dishes"]
    )


def test_search_restaurants_filters_by_max_price(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Budget Kitchen")

    add_dish(
        db_session,
        "D001",
        "Affordable Meal",
        "R001",
        price=100,
    )
    add_dish(
        db_session,
        "D002",
        "Premium Meal",
        "R001",
        price=500,
    )

    response = client.get(
        "/api/restaurants",
        params={"max_price": 200},
    )

    assert response.status_code == 200

    dishes = response.json()["restaurants"][0]["dishes"]

    assert len(dishes) == 1
    assert dishes[0]["name"] == "Affordable Meal"


def test_combined_dish_filters_must_match_same_dish(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Mixed Kitchen")

    add_dish(
        db_session,
        "D001",
        "Cheap Spicy Meal",
        "R001",
        price=100,
        spice_level=1,
    )
    add_dish(
        db_session,
        "D002",
        "Expensive Mild Meal",
        "R001",
        price=300,
        spice_level=4,
    )

    response = client.get(
        "/api/restaurants",
        params={
            "max_price": 150,
            "min_spice": 3,
        },
    )

    assert response.status_code == 200
    assert response.json()["restaurants"] == []


def test_search_restaurants_filters_by_min_spice(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Spicy Kitchen")

    add_dish(
        db_session,
        "D001",
        "Mild Curry",
        "R001",
        spice_level=1,
    )
    add_dish(
        db_session,
        "D002",
        "Hot Curry",
        "R001",
        spice_level=4,
    )

    response = client.get(
        "/api/restaurants",
        params={"min_spice": 3},
    )

    assert response.status_code == 200

    dishes = response.json()["restaurants"][0]["dishes"]

    assert len(dishes) == 1
    assert dishes[0]["name"] == "Hot Curry"


def test_search_restaurants_supports_pagination(
    client,
    db_session,
):
    for index in range(1, 5):
        restaurant_id = f"R00{index}"

        add_restaurant(
            db_session,
            restaurant_id,
            f"Kitchen {index}",
            rating=5.0 - index * 0.1,
        )
        add_dish(
            db_session,
            f"D00{index}",
            f"Dish {index}",
            restaurant_id,
        )

    response = client.get(
        "/api/restaurants",
        params={"limit": 2, "offset": 1},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["count"] == 2
    assert data["total"] == 4
    assert data["limit"] == 2
    assert data["offset"] == 1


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
    restaurant = add_restaurant(
        db_session,
        "R001",
        "Nearby Kitchen",
    )
    restaurant.lat = 17.385
    restaurant.lng = 78.486

    add_dish(
        db_session,
        "D001",
        "Quick Meal",
        "R001",
        prep_minutes=10,
    )

    token = create_authenticated_user(
        client,
        lat=17.385,
        lng=78.486,
    )

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
        params={"max_eta": 15},
    )

    assert response.status_code == 200

    restaurant_result = response.json()["restaurants"][0]

    assert restaurant_result["estimated_eta_minutes"] == 10


def test_eta_filter_excludes_slow_restaurants(client, db_session):
    add_restaurant(db_session, "R001", "Slow Kitchen")

    add_dish(
        db_session,
        "D001",
        "Slow Meal",
        "R001",
        prep_minutes=60,
    )

    token = create_authenticated_user(
        client,
        lat=17.385,
        lng=78.486,
    )

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
        params={"max_eta": 30},
    )

    assert response.status_code == 200
    assert response.json()["restaurants"] == []


def test_eta_uses_authenticated_user_coordinates(
    client,
    db_session,
):
    restaurant = add_restaurant(
        db_session,
        "R001",
        "Nearby Kitchen",
    )
    restaurant.lat = 17.385
    restaurant.lng = 78.486

    add_dish(
        db_session,
        "D001",
        "Quick Meal",
        "R001",
        prep_minutes=10,
    )

    token = create_authenticated_user(
        client,
        lat=17.385,
        lng=78.486,
    )

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    restaurant_result = response.json()["restaurants"][0]

    assert restaurant_result["estimated_eta_minutes"] == 10


def test_eta_uses_30_kmph_speed():
    from app.services.delivery_estimator import (
        calculate_travel_minutes,
    )

    class FakeRestaurant:
        lat = 17.385
        lng = 78.486

    travel_minutes = calculate_travel_minutes(
        17.385,
        78.496,
        FakeRestaurant(),
    )

    assert travel_minutes == 2


# --------------------------------------------------
# Restaurant availability tests
# --------------------------------------------------

def test_closed_restaurants_are_excluded_by_default(
    client,
    db_session,
):
    add_restaurant(
        db_session,
        "R001",
        "Open Kitchen",
        is_open=True,
    )
    add_restaurant(
        db_session,
        "R002",
        "Closed Kitchen",
        is_open=False,
    )

    response = client.get("/api/restaurants")

    assert response.status_code == 200

    assert [
        restaurant["id"]
        for restaurant in response.json()["restaurants"]
    ] == ["R001"]


def test_include_closed_returns_closed_restaurants(
    client,
    db_session,
):
    add_restaurant(
        db_session,
        "R001",
        "Open Kitchen",
        is_open=True,
    )
    add_restaurant(
        db_session,
        "R002",
        "Closed Kitchen",
        is_open=False,
    )

    response = client.get(
        "/api/restaurants",
        params={"include_closed": True},
    )

    assert response.status_code == 200

    assert {
        restaurant["id"]
        for restaurant in response.json()["restaurants"]
    } == {"R001", "R002"}


# --------------------------------------------------
# Search query tests
# --------------------------------------------------

def test_search_q_matches_dish_name(client, db_session):
    add_restaurant(db_session, "R001", "Hyderabad Kitchen")

    add_dish(
        db_session,
        "D001",
        "Paneer Biryani",
        "R001",
    )
    add_dish(
        db_session,
        "D002",
        "Veg Fried Rice",
        "R001",
    )

    response = client.get(
        "/api/restaurants",
        params={"q": "Paneer"},
    )

    assert response.status_code == 200

    restaurants = response.json()["restaurants"]

    assert len(restaurants) == 1
    assert restaurants[0]["id"] == "R001"
    assert [
        dish["name"]
        for dish in restaurants[0]["dishes"]
    ] == ["Paneer Biryani"]


def test_search_q_matches_restaurant_cuisine(client, db_session):
    add_restaurant(
        db_session,
        "R001",
        "South Kitchen",
        cuisine="South Indian",
    )
    add_dish(
        db_session,
        "D001",
        "Idli",
        "R001",
    )

    response = client.get(
        "/api/restaurants",
        params={"q": "South"},
    )

    assert response.status_code == 200

    restaurants = response.json()["restaurants"]

    assert len(restaurants) == 1
    assert restaurants[0]["id"] == "R001"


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

    add_dish(
        db_session,
        "D001",
        "Hyderabad Veg Biryani",
        "R001",
    )
    add_dish(
        db_session,
        "D002",
        "Bengaluru Veg Biryani",
        "R002",
    )

    token = create_authenticated_user(client)

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    restaurants = response.json()["restaurants"]

    assert [
        restaurant["id"]
        for restaurant in restaurants
    ] == ["R001"]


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

    add_dish(
        db_session,
        "D001",
        "Hyderabad Veg Biryani",
        "R001",
    )
    add_dish(
        db_session,
        "D002",
        "Bengaluru Veg Biryani",
        "R002",
    )

    token = create_authenticated_user(client)

    response = client.get(
        "/api/restaurants",
        params={"city": "Bengaluru"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    restaurants = response.json()["restaurants"]

    assert [
        restaurant["id"]
        for restaurant in restaurants
    ] == ["R002"]


def test_invalid_bearer_token_returns_401(client, db_session):
    add_restaurant(db_session, "R001", "Hyderabad Kitchen")

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_unknown_city_returns_422(client):
    response = client.get(
        "/api/restaurants",
        params={"city": "Unknown City"},
    )

    assert response.status_code == 422


# --------------------------------------------------
# Dietary guardrail tests
# --------------------------------------------------

def test_authenticated_search_excludes_nonveg_for_vegetarian(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Mixed Kitchen")

    add_dish(
        db_session,
        "D001",
        "Veg Biryani",
        "R001",
        veg_type="veg",
    )
    add_dish(
        db_session,
        "D002",
        "Chicken Biryani",
        "R001",
        veg_type="nonveg",
    )

    token = create_authenticated_user(
        client,
        diet="veg",
    )

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    dishes = response.json()["restaurants"][0]["dishes"]

    assert all(
        dish["veg_type"] == "veg"
        for dish in dishes
    )


def test_eggetarian_can_receive_egg_and_vegetarian_dishes(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Mixed Kitchen")

    add_dish(
        db_session,
        "D001",
        "Veg Biryani",
        "R001",
        veg_type="veg",
    )
    add_dish(
        db_session,
        "D002",
        "Egg Biryani",
        "R001",
        veg_type="egg",
    )
    add_dish(
        db_session,
        "D003",
        "Chicken Biryani",
        "R001",
        veg_type="nonveg",
    )

    token = create_authenticated_user(
        client,
        diet="eggetarian",
    )

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    dishes = response.json()["restaurants"][0]["dishes"]

    dish_types = {
        dish["veg_type"]
        for dish in dishes
    }

    assert dish_types == {"veg", "egg"}


def test_jain_search_excludes_non_jain_friendly_dishes(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Jain Kitchen")

    add_dish(
        db_session,
        "D001",
        "Jain Meal",
        "R001",
        veg_type="veg",
        jain_friendly=True,
    )
    add_dish(
        db_session,
        "D002",
        "Regular Veg Meal",
        "R001",
        veg_type="veg",
        jain_friendly=False,
    )

    token = create_authenticated_user(
        client,
        diet="jain",
    )

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    dishes = response.json()["restaurants"][0]["dishes"]

    assert [
        dish["name"]
        for dish in dishes
    ] == ["Jain Meal"]

    assert dishes[0]["jain_friendly"] is True


def test_authenticated_search_excludes_user_allergens(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Allergy Aware Kitchen")

    add_dish(
        db_session,
        "D001",
        "Safe Veg Meal",
        "R001",
        allergens=["dairy"],
    )
    add_dish(
        db_session,
        "D002",
        "Peanut Curry",
        "R001",
        allergens=["peanut"],
    )

    token = create_authenticated_user(
        client,
        allergens=["peanut"],
    )

    response = client.get(
        "/api/restaurants",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    dishes = response.json()["restaurants"][0]["dishes"]

    assert [
        dish["name"]
        for dish in dishes
    ] == ["Safe Veg Meal"]


# --------------------------------------------------
# Menu safety tests
# --------------------------------------------------

def test_get_menu_returns_404_for_unknown_restaurant(
    client,
):
    response = client.get(
        "/api/restaurants/UNKNOWN/menu",
    )

    assert response.status_code == 404


def test_menu_marks_allergen_dish_unsafe(
    client,
    db_session,
):
    add_restaurant(db_session, "R001", "Menu Kitchen")

    safe_dish = add_dish(
        db_session,
        "D001",
        "Safe Veg Meal",
        "R001",
        allergens=["dairy"],
    )
    unsafe_dish = add_dish(
        db_session,
        "D002",
        "Peanut Curry",
        "R001",
        allergens=["peanut"],
    )

    token = create_authenticated_user(
        client,
        email="menuuser@gmail.com",
        allergens=["peanut"],
    )

    response = client.get(
        "/api/restaurants/R001/menu",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    menu = {
        dish["id"]: dish
        for dish in response.json()["menu"]
    }

    assert menu[safe_dish.id]["safe"] is True
    assert menu[unsafe_dish.id]["safe"] is False
    assert "Contains allergen: peanut" in (
        menu[unsafe_dish.id]["safety_reasons"]
    )


def test_search_q_matches_restaurant_name_for_authenticated_user(
    client,
    db_session,
):
    add_restaurant(
        db_session,
        "R040",
        "Sweet Express 40",
        city="Hyderabad",
    )

    add_dish(
        db_session,
        "D040",
        "Veg Thali Regular",
        "R040",
        price=319,
    )

    add_dish(
        db_session,
        "D041",
        "Paneer Rice Combo",
        "R040",
        price=399,
    )

    token = create_authenticated_user(
        client,
        email="sweetexpressuser@gmail.com",
        city="Hyderabad",
        diet="veg",
    )

    response = client.get(
        "/api/restaurants",
        params={"q": "Sweet Express 40"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text

    restaurants = response.json()["restaurants"]

    assert len(restaurants) == 1
    assert restaurants[0]["id"] == "R040"
    assert restaurants[0]["name"] == "Sweet Express 40"

    # Restaurant-name matching must preserve its eligible dishes.
    assert {
        dish["name"]
        for dish in restaurants[0]["dishes"]
    } == {
        "Veg Thali Regular",
        "Paneer Rice Combo",
    }
