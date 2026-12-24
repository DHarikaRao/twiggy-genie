import pytest


def test_signup_success(client):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Harika Test",
            "email": "HARIKA@GMAIL.COM",
            "password": "TestPass123!",
            "city": "hyderabad",
            "diet": "vegetarian",
            "allergens": ["Peanut", "dairy"],
        },
    )

    assert response.status_code == 200
    assert "access_token" in response.json()


def test_signup_duplicate_email(client):
    payload = {
        "name": "Test User",
        "email": "test@gmail.com",
        "password": "TestPass123!",
        "city": "Hyderabad",
    }

    first = client.post("/api/auth/signup", json=payload)
    second = client.post("/api/auth/signup", json=payload)

    assert first.status_code == 200
    assert second.status_code == 409


def test_login_success(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Login User",
            "email": "login@gmail.com",
            "password": "TestPass123!",
            "city": "Hyderabad",
        },
    )

    login = client.post(
        "/api/auth/login",
        json={
            "email": "LOGIN@GMAIL.COM",
            "password": "TestPass123!",
        },
    )

    assert signup.status_code == 200
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_get_current_profile(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Profile User",
            "email": "profile@gmail.com",
            "password": "TestPass123!",
            "city": "Hyderabad",
        },
    )

    token = signup.json()["access_token"]

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "profile@gmail.com"
    assert response.json()["address"] == "Hyderabad city centre"
    assert response.json()["lat"] == pytest.approx(17.3850)
    assert response.json()["lng"] == pytest.approx(78.4867)


def test_signup_with_coordinates(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Location User",
            "email": "location@gmail.com",
            "password": "TestPass123!",
            "city": "Hyderabad",
            "lat": 17.3850,
            "lng": 78.4867,
        },
    )

    assert signup.status_code == 200

    token = signup.json()["access_token"]

    profile = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert profile.status_code == 200
    assert profile.json()["lat"] == 17.3850
    assert profile.json()["lng"] == 78.4867


def test_signup_preserves_custom_address(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Custom Address User",
            "email": "customaddress@gmail.com",
            "password": "TestPass123!",
            "city": "Hyderabad",
            "address": "Gachibowli, Hyderabad",
        },
    )

    assert signup.status_code == 200

    token = signup.json()["access_token"]

    profile = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert profile.status_code == 200
    assert profile.json()["address"] == "Gachibowli, Hyderabad"
    assert profile.json()["lat"] == pytest.approx(17.3850)
    assert profile.json()["lng"] == pytest.approx(78.4867)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("lat", 91),
        ("lat", -91),
        ("lng", 181),
        ("lng", -181),
    ],
)
def test_signup_rejects_invalid_coordinates(client, field, value):
    payload = {
        "name": "Invalid Location",
        "email": f"invalid_{field}_{value}@gmail.com",
        "password": "TestPass123!",
        "city": "Hyderabad",
        field: value,
    }

    response = client.post("/api/auth/signup", json=payload)

    assert response.status_code == 422

def test_signup_normalizes_allergen_aliases(client):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Allergy Test",
            "email": "allergy.alias@gmail.com",
            "password": "TestPass123!",
            "city": "Hyderabad",
            "diet": "veg",
            "allergens": ["cashew", "paneer", "almond"],
        },
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    profile = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert profile.status_code == 200
    assert profile.json()["allergens"] == ["dairy", "tree_nut"]


def test_signup_rejects_unknown_allergen(client):
    response = client.post(
        "/api/auth/signup",
        json={
            "name": "Unknown Allergy Test",
            "email": "unknown.allergy@gmail.com",
            "password": "TestPass123!",
            "city": "Hyderabad",
            "diet": "veg",
            "allergens": ["unknown_allergen"],
        },
    )

    assert response.status_code == 422
