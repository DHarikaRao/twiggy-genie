import pytest
from datetime import datetime, timedelta, timezone

from app.auth.security import create_access_token, decode_access_token


def test_evaluator_token_success(client):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanuts"],
            "city": "Hyderabad",
            "budget": 500,
        },
    )

    assert response.status_code == 200
    assert list(response.json().keys()) == ["token"]
    assert response.json()["token"]


def test_evaluator_creates_fresh_user(client):
    payload = {
        "diet": "veg",
        "allergens": [],
        "city": "Hyderabad",
        "budget": 500,
    }

    first = client.post("/api/eval/token", json=payload)
    second = client.post("/api/eval/token", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["token"] != second.json()["token"]


def test_evaluator_token_authenticates_user(client):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "jain",
            "allergens": ["peanuts"],
            "city": "Hyderabad",
            "budget": 700,
        },
    )

    token = response.json()["token"]

    profile = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert profile.status_code == 200
    assert profile.json()["diet"] == "jain"
    assert profile.json()["allergens"] == ["peanut"]
    assert profile.json()["default_budget"] == 700
    assert profile.json()["address"] == "Hyderabad city centre"
    assert profile.json()["lat"] == pytest.approx(17.3850)
    assert profile.json()["lng"] == pytest.approx(78.4867)


def test_evaluator_token_expires_in_14_days(client):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": [],
            "city": "Hyderabad",
            "budget": 500,
        },
    )

    assert response.status_code == 200

    token = response.json()["token"]
    payload = decode_access_token(token)

    expiry = datetime.fromtimestamp(
        payload["exp"],
        tz=timezone.utc,
    )

    remaining_time = expiry - datetime.now(timezone.utc)

    assert timedelta(days=14) - timedelta(seconds=5) <= remaining_time
    assert remaining_time <= timedelta(days=14)


def test_default_access_token_expires_in_30_minutes(client):
    token = create_access_token("test-user")
    payload = decode_access_token(token)

    expiry = datetime.fromtimestamp(
        payload["exp"],
        tz=timezone.utc,
    )

    remaining_time = expiry - datetime.now(timezone.utc)

    assert timedelta(minutes=30) - timedelta(seconds=5) <= remaining_time
    assert remaining_time <= timedelta(minutes=30)


@pytest.mark.parametrize(
    "payload",
    [
        {
            "diet": None,
            "allergens": [],
            "city": "Hyderabad",
            "budget": 500,
        },
        {
            "diet": "veg",
            "allergens": [1],
            "city": "Hyderabad",
            "budget": 500,
        },
        {
            "diet": "veg",
            "allergens": [],
            "city": "Atlantis",
            "budget": 500,
        },
        {
            "diet": "invalid-diet",
            "allergens": [],
            "city": "Hyderabad",
            "budget": 500,
        },
    ],
)
def test_evaluator_rejects_invalid_input(client, payload):
    response = client.post("/api/eval/token", json=payload)

    assert response.status_code == 422

def test_evaluator_rejects_unknown_allergen(client):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["unknown_allergen"],
            "city": "Hyderabad",
            "budget": 500,
        },
    )

    assert response.status_code == 422
