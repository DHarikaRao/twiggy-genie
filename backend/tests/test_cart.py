
import pytest


def create_user(client, email="cartuser@gmail.com", diet="veg", allergens=None):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Cart Test User",
            "email": email,
            "password": "TestPass123!",
            "city": "Hyderabad",
            "diet": diet,
            "allergens": allergens or [],
        },
    )

    assert response.status_code == 200, response.text

    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def add_restaurant(db, restaurant_id="REST_1", is_open=True):
    from app.models import Restaurant

    restaurant = Restaurant(
        id=restaurant_id,
        name=f"Restaurant {restaurant_id}",
        city="Hyderabad",
        cuisine="Indian",
        description="Test restaurant",
        lat=17.385,
        lng=78.486,
        rating=4.5,
        is_open=is_open,
        price_band=2,
    )

    db.add(restaurant)
    db.commit()
    return restaurant


def add_dish(
    db,
    restaurant_id="REST_1",
    dish_id="DISH_1",
    name="Paneer Biryani",
    veg_type="veg",
    price=180,
    allergens=None,
    jain_friendly=True,
):
    from app.models import Dish

    dish = Dish(
        id=dish_id,
        restaurant_id=restaurant_id,
        name=name,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        spice_level=2,
        allergens=allergens or [],
        price=price,
        prep_minutes=20,
        rating=4.5,
    )

    db.add(dish)
    db.commit()
    return dish


def setup_catalog(db):
    add_restaurant(db, "REST_1")
    add_restaurant(db, "REST_2")
    add_dish(db, "REST_1", "DISH_1")
    add_dish(
        db,
        "REST_1",
        "DISH_2",
        name="Veg Fried Rice",
        price=120,
    )
    add_dish(
        db,
        "REST_2",
        "DISH_3",
        name="Masala Dosa",
        price=100,
    )
    add_dish(
        db,
        "REST_1",
        "DISH_EGG",
        name="Egg Curry",
        veg_type="egg",
        price=150,
    )
    add_dish(
        db,
        "REST_1",
        "DISH_NONVEG",
        name="Chicken Biryani",
        veg_type="nonveg",
        price=250,
    )
    add_dish(
        db,
        "REST_1",
        "DISH_PEANUT",
        name="Peanut Chutney",
        allergens=["peanuts"],
        price=50,
    )


def test_cart_requires_authentication(client):
    response = client.get("/api/cart")
    assert response.status_code == 401


def test_add_cart_item_requires_authentication(client):
    response = client.post(
        "/api/cart/items",
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    assert response.status_code == 401


def test_empty_cart(client):
    headers = create_user(client)

    response = client.get("/api/cart", headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "id": None,
        "restaurant_id": None,
        "items": [],
        "item_count": 0,
        "total_amount": 0,
    }


def test_add_dish_to_cart(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 2},
    )

    assert response.status_code == 201
    data = response.json()

    assert data["restaurant_id"] == "REST_1"
    assert data["item_count"] == 2
    assert data["total_amount"] == 360
    assert len(data["items"]) == 1
    assert data["items"][0]["dish_name"] == "Paneer Biryani"
    assert data["items"][0]["unit_price"] == 180
    assert data["items"][0]["quantity"] == 2
    assert data["items"][0]["line_total"] == 360


def test_duplicate_dish_increments_quantity(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    first = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 2},
    )
    second = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 3},
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["items"][0]["quantity"] == 5
    assert second.json()["total_amount"] == 900


def test_view_cart_after_adding_items(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    response = client.get("/api/cart", headers=headers)

    assert response.status_code == 200
    assert response.json()["item_count"] == 1
    assert response.json()["total_amount"] == 180


def test_add_dish_from_another_restaurant_is_rejected(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    first = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    second = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_3", "quantity": 1},
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_update_cart_item_quantity(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    added = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    item_id = added.json()["items"][0]["id"]

    response = client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 4},
    )

    assert response.status_code == 200
    assert response.json()["items"][0]["quantity"] == 4
    assert response.json()["total_amount"] == 720


def test_update_quantity_rejects_zero(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    added = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    item_id = added.json()["items"][0]["id"]

    response = client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 0},
    )

    assert response.status_code == 422


def test_update_quantity_rejects_more_than_99(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    added = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    item_id = added.json()["items"][0]["id"]

    response = client.patch(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 100},
    )

    assert response.status_code == 422


def test_add_quantity_cannot_exceed_99(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 100},
    )

    assert response.status_code == 422


def test_remove_cart_item(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    added = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    item_id = added.json()["items"][0]["id"]

    response = client.delete(
        f"/api/cart/items/{item_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["item_count"] == 0
    assert response.json()["total_amount"] == 0
    assert response.json()["restaurant_id"] is None


def test_remove_one_item_keeps_other_items(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    added = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_2", "quantity": 2},
    )

    item_to_remove = next(
        item for item in added.json()["items"]
        if item["dish_id"] == "DISH_1"
    )

    response = client.delete(
        f"/api/cart/items/{item_to_remove['id']}",
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["dish_id"] == "DISH_2"
    assert response.json()["restaurant_id"] == "REST_1"


def test_unknown_dish_returns_404(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "UNKNOWN_DISH", "quantity": 1},
    )

    assert response.status_code == 404


def test_closed_restaurant_dish_is_rejected(client, db_session):
    from app.models import Restaurant, Dish

    restaurant = add_restaurant(
        db_session,
        "CLOSED_REST",
        is_open=False,
    )
    add_dish(
        db_session,
        "CLOSED_REST",
        "CLOSED_DISH",
    )

    headers = create_user(client)

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "CLOSED_DISH", "quantity": 1},
    )

    assert response.status_code == 400
    assert "currently closed" in str(response.json()["detail"]).lower()


def test_vegetarian_user_cannot_add_egg_dish(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client, diet="veg")

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_EGG", "quantity": 1},
    )

    assert response.status_code == 400


def test_vegetarian_user_cannot_add_nonveg_dish(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client, diet="veg")

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_NONVEG", "quantity": 1},
    )

    assert response.status_code == 400


def test_eggetarian_user_can_add_egg_dish(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client, diet="eggetarian")

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_EGG", "quantity": 1},
    )

    assert response.status_code == 201


def test_eggetarian_user_cannot_add_nonveg_dish(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client, diet="eggetarian")

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_NONVEG", "quantity": 1},
    )

    assert response.status_code == 400


def test_allergen_dish_is_rejected(client, db_session):
    setup_catalog(db_session)
    headers = create_user(
        client,
        email="allergyuser@gmail.com",
        allergens=["peanuts"],
    )

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_PEANUT", "quantity": 1},
    )

    assert response.status_code == 400
    assert "peanut" in str(response.json()["detail"]).lower()


def test_user_cannot_view_another_users_cart(client, db_session):
    setup_catalog(db_session)

    first_user = create_user(
        client,
        email="firstcart@gmail.com",
    )
    second_user = create_user(
        client,
        email="secondcart@gmail.com",
    )

    client.post(
        "/api/cart/items",
        headers=first_user,
        json={"dish_id": "DISH_1", "quantity": 2},
    )

    response = client.get("/api/cart", headers=second_user)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total_amount"] == 0


def test_user_cannot_update_another_users_cart_item(client, db_session):
    setup_catalog(db_session)

    first_user = create_user(
        client,
        email="owner@gmail.com",
    )
    second_user = create_user(
        client,
        email="outsider@gmail.com",
    )

    added = client.post(
        "/api/cart/items",
        headers=first_user,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    item_id = added.json()["items"][0]["id"]

    response = client.patch(
        f"/api/cart/items/{item_id}",
        headers=second_user,
        json={"quantity": 5},
    )

    assert response.status_code == 404


def test_user_cannot_delete_another_users_cart_item(client, db_session):
    setup_catalog(db_session)

    first_user = create_user(
        client,
        email="ownerdelete@gmail.com",
    )
    second_user = create_user(
        client,
        email="outsiderdelete@gmail.com",
    )

    added = client.post(
        "/api/cart/items",
        headers=first_user,
        json={"dish_id": "DISH_1", "quantity": 1},
    )
    item_id = added.json()["items"][0]["id"]

    response = client.delete(
        f"/api/cart/items/{item_id}",
        headers=second_user,
    )

    assert response.status_code == 404


def test_invalid_quantity_type_is_rejected(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client)

    response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"dish_id": "DISH_1", "quantity": "many"},
    )

    assert response.status_code == 422
