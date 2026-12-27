
from datetime import datetime, timedelta, timezone

from app.models import (
    User,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    OrderConfirmation,
)


def create_user(
    client,
    db,
    email="orderuser@gmail.com",
    diet="veg",
    allergens=None,
    budget=500,
):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Order Test User",
            "email": email,
            "password": "TestPass123!",
            "city": "Hyderabad",
            "diet": diet,
            "allergens": allergens or [],
            "default_budget": budget,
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
        "Authorization": f"Bearer {response.json()['access_token']}"
    }


def setup_catalog(db):
    restaurant = Restaurant(
        id="ORDER_REST_1",
        name="Order Test Restaurant",
        city="Hyderabad",
        cuisine="Indian",
        description="Test restaurant",
        lat=17.385,
        lng=78.486,
        rating=4.5,
        is_open=True,
        price_band=2,
    )

    db.add(restaurant)

    dishes = [
        Dish(
            id="ORDER_DISH_1",
            restaurant_id="ORDER_REST_1",
            name="Paneer Biryani",
            veg_type="veg",
            jain_friendly=True,
            spice_level=2,
            allergens=[],
            price=180,
            prep_minutes=20,
            rating=4.5,
        ),
        Dish(
            id="ORDER_DISH_2",
            restaurant_id="ORDER_REST_1",
            name="Veg Fried Rice",
            veg_type="veg",
            jain_friendly=True,
            spice_level=1,
            allergens=[],
            price=120,
            prep_minutes=15,
            rating=4.2,
        ),
    ]

    db.add_all(dishes)
    db.commit()


def add_dish_to_cart(client, headers, dish_id="ORDER_DISH_1"):
    return client.post(
        "/api/cart/items",
        headers=headers,
        json={
            "dish_id": dish_id,
            "quantity": 1,
        },
    )


def preview_order(client, headers):
    return client.post(
        "/api/orders/preview",
        headers=headers,
        json={},
    )


def place_order(
    client,
    headers,
    confirmation_id,
    confirm_high_value=False,
):
    return client.post(
        "/api/orders",
        headers=headers,
        json={
            "confirmation_id": confirmation_id,
            "confirm_high_value": confirm_high_value,
        },
    )


def prepare_order(client, db):
    setup_catalog(db)

    headers = create_user(client, db)

    add_response = add_dish_to_cart(
        client,
        headers,
    )
    assert add_response.status_code == 201, add_response.text

    preview_response = preview_order(
        client,
        headers,
    )
    assert preview_response.status_code == 200, preview_response.text

    confirmation_id = preview_response.json()["confirmation_id"]

    return headers, confirmation_id


def prepare_high_value_order(client, db):
    setup_catalog(db)

    headers = create_user(
        client,
        db,
        budget=3000,
    )

    for _ in range(12):
        response = add_dish_to_cart(
            client,
            headers,
        )
        assert response.status_code == 201, response.text

    preview_response = preview_order(
        client,
        headers,
    )

    assert preview_response.status_code == 200, preview_response.text
    assert preview_response.json()["total_amount"] == 2160
    assert preview_response.json()["high_value"] is True

    return headers, preview_response.json()["confirmation_id"]


def test_preview_requires_authentication(client):
    response = client.post(
        "/api/orders/preview",
        json={},
    )

    assert response.status_code == 401


def test_place_order_requires_authentication(client):
    response = client.post(
        "/api/orders",
        json={
            "confirmation_id": "fake-confirmation",
        },
    )

    assert response.status_code == 401


def test_order_preview_requires_nonempty_cart(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client, db_session)

    response = preview_order(
        client,
        headers,
    )

    assert response.status_code == 400


def test_preview_creates_confirmation(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client, db_session)

    add_dish_to_cart(client, headers)

    response = preview_order(
        client,
        headers,
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["confirmation_id"]
    assert data["total_amount"] == 180
    assert data["high_value"] is False
    assert data["expires_at"]


def test_preview_rejects_order_over_saved_budget(client, db_session):
    setup_catalog(db_session)

    headers = create_user(
        client,
        db_session,
        budget=100,
    )

    add_response = add_dish_to_cart(
        client,
        headers,
    )
    assert add_response.status_code == 201

    response = preview_order(
        client,
        headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "BUDGET_EXCEEDED"

    # No confirmation should be created for an over-budget cart.
    assert db_session.query(OrderConfirmation).count() == 0


def test_placement_rechecks_budget_after_preview(client, db_session):
    headers, confirmation_id = prepare_order(
        client,
        db_session,
    )

    user = db_session.query(User).filter(
        User.email == "orderuser@gmail.com"
    ).first()

    # The cart was previewed at ₹180, but the budget is now ₹100.
    user.default_budget = 100
    db_session.commit()

    response = place_order(
        client,
        headers,
        confirmation_id,
    )

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "BUDGET_EXCEEDED"

    confirmation = db_session.query(
        OrderConfirmation
    ).filter(
        OrderConfirmation.id == confirmation_id
    ).first()

    # A rejected order must not consume its confirmation.
    assert confirmation.used_at is None


def test_place_order_without_preview_is_rejected(client, db_session):
    setup_catalog(db_session)
    headers = create_user(client, db_session)

    add_dish_to_cart(client, headers)

    response = place_order(
        client,
        headers,
        "not-a-real-confirmation",
    )

    assert response.status_code in (400, 404, 409)


def test_expired_confirmation_is_rejected(client, db_session):
    headers, confirmation_id = prepare_order(
        client,
        db_session,
    )

    confirmation = db_session.query(
        OrderConfirmation
    ).filter(
        OrderConfirmation.id == confirmation_id
    ).first()

    confirmation.expires_at = (
        datetime.now(timezone.utc) - timedelta(minutes=1)
    )
    db_session.commit()

    response = place_order(
        client,
        headers,
        confirmation_id,
    )

    assert response.status_code in (400, 409)


def test_another_user_cannot_use_confirmation(client, db_session):
    headers, confirmation_id = prepare_order(
        client,
        db_session,
    )

    another_user = create_user(
        client,
        db_session,
        email="anotherorderuser@gmail.com",
    )

    response = place_order(
        client,
        another_user,
        confirmation_id,
    )

    assert response.status_code in (400, 404, 409)


def test_confirmation_cannot_be_reused(client, db_session):
    headers, confirmation_id = prepare_order(
        client,
        db_session,
    )

    first_response = place_order(
        client,
        headers,
        confirmation_id,
    )

    assert first_response.status_code == 201, first_response.text

    second_response = place_order(
        client,
        headers,
        confirmation_id,
    )

    assert second_response.status_code in (400, 404, 409)


def test_cart_change_invalidates_confirmation(client, db_session):
    headers, confirmation_id = prepare_order(
        client,
        db_session,
    )

    add_response = add_dish_to_cart(
        client,
        headers,
        "ORDER_DISH_2",
    )

    assert add_response.status_code == 201

    response = place_order(
        client,
        headers,
        confirmation_id,
    )

    assert response.status_code in (400, 409)


def test_confirmation_is_bound_to_its_owner(client, db_session):
    headers, confirmation_id = prepare_order(
        client,
        db_session,
    )

    confirmation = db_session.query(
        OrderConfirmation
    ).filter(
        OrderConfirmation.id == confirmation_id
    ).first()

    assert confirmation is not None
    assert confirmation.user_id is not None
    assert confirmation.cart_id is not None
    assert confirmation.cart_snapshot_hash
    assert confirmation.total_amount == 180
    assert confirmation.used_at is None
    assert confirmation.revoked_at is None


def test_high_value_order_is_flagged(client, db_session):
    headers, confirmation_id = prepare_high_value_order(
        client,
        db_session,
    )

    confirmation = db_session.query(
        OrderConfirmation
    ).filter(
        OrderConfirmation.id == confirmation_id
    ).first()

    assert confirmation.high_value is True
    assert confirmation.total_amount == 2160


def test_high_value_order_requires_explicit_confirmation(
    client,
    db_session,
):
    headers, confirmation_id = prepare_high_value_order(
        client,
        db_session,
    )

    response = place_order(
        client,
        headers,
        confirmation_id,
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == (
        "HIGH_VALUE_CONFIRMATION_REQUIRED"
    )

    confirmation = db_session.query(
        OrderConfirmation
    ).filter(
        OrderConfirmation.id == confirmation_id
    ).first()

    # Rejection must not consume the confirmation.
    assert confirmation.used_at is None


def test_high_value_order_succeeds_after_explicit_confirmation(
    client,
    db_session,
):
    headers, confirmation_id = prepare_high_value_order(
        client,
        db_session,
    )

    response = place_order(
        client,
        headers,
        confirmation_id,
        confirm_high_value=True,
    )

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "PLACED"
    assert response.json()["total_amount"] == 2160


def test_normal_order_does_not_require_high_value_confirmation(
    client,
    db_session,
):
    headers, confirmation_id = prepare_order(
        client,
        db_session,
    )

    response = place_order(
        client,
        headers,
        confirmation_id,
    )

    assert response.status_code == 201, response.text
    assert response.json()["total_amount"] == 180


def test_place_order_rejects_restaurant_closed_after_preview(
    client,
    db_session,
):
    headers, confirmation_id = prepare_order(
        client,
        db_session,
    )

    restaurant = db_session.query(Restaurant).filter(
        Restaurant.id == "ORDER_REST_1"
    ).first()

    assert restaurant is not None
    restaurant.is_open = False
    db_session.commit()

    response = place_order(
        client,
        headers,
        confirmation_id,
    )

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "RESTAURANT_CLOSED"

    confirmation = db_session.query(
        OrderConfirmation
    ).filter(
        OrderConfirmation.id == confirmation_id
    ).first()

    assert confirmation.used_at is None
