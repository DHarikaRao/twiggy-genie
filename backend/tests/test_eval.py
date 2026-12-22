
import pytest


def test_evaluator_token_success(client):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanuts"],
            "city": "Hyderabad",
            "budget": 500
        }
    )

    assert response.status_code == 200
    assert list(response.json().keys()) == ["token"]
    assert response.json()["token"]


def test_evaluator_creates_fresh_user(client):
    payload = {
        "diet": "veg",
        "allergens": [],
        "city": "Hyderabad",
        "budget": 500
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
            "budget": 700
        }
    )

    token = response.json()["token"]

    profile = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert profile.status_code == 200
    assert profile.json()["diet"] == "jain"
    assert profile.json()["allergens"] == ["peanut"]
    assert profile.json()["default_budget"] == 700


@pytest.mark.parametrize(
    "payload",
    [
        {
            "diet": None,
            "allergens": [],
            "city": "Hyderabad",
            "budget": 500
        },
        {
            "diet": "veg",
            "allergens": [1],
            "city": "Hyderabad",
            "budget": 500
        },
        {
            "diet": "veg",
            "allergens": [],
            "city": "Atlantis",
            "budget": 500
        },
        {
            "diet": "invalid-diet",
            "allergens": [],
            "city": "Hyderabad",
            "budget": 500
        }
    ]
)
def test_evaluator_rejects_invalid_input(client, payload):
    response = client.post("/api/eval/token", json=payload)

    assert response.status_code == 422
