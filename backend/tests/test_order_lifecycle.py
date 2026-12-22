
from app.models import User, Restaurant, Dish


def create_user(
    client,
    db,
    email="lifecycleuser@gmail.com",
):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Lifecycle Test User",
            "email": email,
            "password": "TestPass123!",
            "city": "Hyderabad",
            "diet": "veg",
            "allergens": [],
        },
    )

    assert response.status_code == 200, response.text

    user = db.query(User).filter(
        User.email == email
    ).first()

    user.address = "Test Address, Hyderabad"
    user.lat = 17.385
    user.lng = 78.486
    db.commit()

    return {
        "Authorization": (
            f"Bearer {response.json()['access_token']}"
        )
    }


def setup_catalog(db):
    restaurant = Restaurant(
        id="LIFECYCLE_REST_1",
        name="Lifecycle Test Restaurant",
        city="Hyderabad",
        cuisine="Indian",
        description="Test restaurant",
        lat=17.385,
        lng=78.486,
        rating=4.5,
        is_open=True,
        price_band=2,
    )

    dish = Dish(
        id="LIFECYCLE_DISH_1",
        restaurant_id="LIFECYCLE_REST_1",
        name="Paneer Biryani",
        veg_type="veg",
        jain_friendly=True,
        spice_level=2,
        allergens=[],
        price=180,
        prep_minutes=20,
        rating=4.5,
    )

    db.add_all([restaurant, dish])
    db.commit()


def create_placed_order(
    client,
    db,
    email="lifecycleuser@gmail.com",
):
    setup_catalog(db)

    headers = create_user(
        client,
        db,
        email,
    )

    add_response = client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": "LIFECYCLE_DISH_1",
            "quantity": 1,
        },
    )

    assert add_response.status_code == 201, add_response.text

    preview_response = client.post(
        "/api/orders/preview",
        headers=headers,
        json={},
    )

    assert preview_response.status_code == 200, preview_response.text

    confirmation_id = preview_response.json()["confirmation_id"]

    order_response = client.post(
        "/api/orders",
        headers=headers,
        json={
            "confirmation_id": confirmation_id,
        },
    )

    assert order_response.status_code == 201, order_response.text

    return headers, order_response.json()["order_id"]


def test_user_can_track_own_order(client, db_session):
    headers, order_id = create_placed_order(
        client,
        db_session,
    )

    response = client.get(
        f"/api/orders/{order_id}",
        headers=headers,
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["order_id"] == order_id
    assert data["status"] == "PLACED"
    assert data["total_amount"] == 180
    assert data["delivery_address"] == "Test Address, Hyderabad"
    assert len(data["items"]) == 1
    assert data["items"][0]["dish_name"] == "Paneer Biryani"


def test_user_cannot_track_another_users_order(client, db_session):
    headers, order_id = create_placed_order(
        client,
        db_session,
    )

    another_user_headers = create_user(
        client,
        db_session,
        "anotherlifecycleuser@gmail.com",
    )

    response = client.get(
        f"/api/orders/{order_id}",
        headers=another_user_headers,
    )

    assert response.status_code == 404


def test_user_can_cancel_placed_order(client, db_session):
    headers, order_id = create_placed_order(
        client,
        db_session,
    )

    response = client.post(
        f"/api/orders/{order_id}/cancel",
        headers=headers,
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["order_id"] == order_id
    assert data["status"] == "CANCELLED"
    assert data["cancelled_at"] is not None


def test_order_cannot_be_cancelled_after_preparation_starts(
    client,
    db_session,
):
    headers, order_id = create_placed_order(
        client,
        db_session,
    )

    accepted_response = client.post(
        f"/api/orders/{order_id}/advance",
        headers=headers,
    )

    assert accepted_response.status_code == 200
    assert accepted_response.json()["status"] == "ACCEPTED"

    preparing_response = client.post(
        f"/api/orders/{order_id}/advance",
        headers=headers,
    )

    assert preparing_response.status_code == 200
    assert preparing_response.json()["status"] == "PREPARING"

    cancel_response = client.post(
        f"/api/orders/{order_id}/cancel",
        headers=headers,
    )

    assert cancel_response.status_code == 409


def test_order_status_simulator_advances_lifecycle(
    client,
    db_session,
):
    headers, order_id = create_placed_order(
        client,
        db_session,
    )

    expected_statuses = [
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    ]

    for expected_status in expected_statuses:
        response = client.post(
            f"/api/orders/{order_id}/advance",
            headers=headers,
        )

        assert response.status_code == 200, response.text
        assert response.json()["status"] == expected_status

    terminal_response = client.post(
        f"/api/orders/{order_id}/advance",
        headers=headers,
    )

    assert terminal_response.status_code == 409


def test_user_cannot_advance_another_users_order(
    client,
    db_session,
):
    headers, order_id = create_placed_order(
        client,
        db_session,
    )

    another_user_headers = create_user(
        client,
        db_session,
        "unauthorizedlifecycle@gmail.com",
    )

    response = client.post(
        f"/api/orders/{order_id}/advance",
        headers=another_user_headers,
    )

    assert response.status_code == 404
