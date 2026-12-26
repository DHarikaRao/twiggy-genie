
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.mcp import server as mcp_server


def run_search(monkeypatch, diet, cuisine):
    user = SimpleNamespace(diet=diet)
    captured = {}

    @contextmanager
    def fake_authenticated_database():
        yield object(), user

    def fake_search_restaurants(**kwargs):
        captured.update(kwargs)
        return {"count": 1, "restaurants": []}

    monkeypatch.setattr(
        mcp_server,
        "authenticated_database",
        fake_authenticated_database,
    )
    monkeypatch.setattr(
        mcp_server.catalog_router,
        "search_restaurants",
        fake_search_restaurants,
    )

    result = mcp_server.search_restaurants(
        city="Mumbai",
        cuisine=cuisine,
    )

    return result, captured, user


def test_jain_user_does_not_pass_jain_as_cuisine(monkeypatch):
    result, captured, user = run_search(
        monkeypatch,
        diet="jain",
        cuisine="Jain",
    )

    assert result == {"count": 1, "restaurants": []}
    assert captured["cuisine"] is None
    assert captured["current_user"] is user


def test_jain_user_keeps_other_cuisine_filter(monkeypatch):
    _, captured, _ = run_search(
        monkeypatch,
        diet="jain",
        cuisine="South Indian",
    )

    assert captured["cuisine"] == "South Indian"


def test_non_jain_user_does_not_pass_jain_as_cuisine(monkeypatch):
    _, captured, _ = run_search(
        monkeypatch,
        diet="veg",
        cuisine="Jain",
    )

    assert captured["cuisine"] is None


@pytest.mark.parametrize(
    ("cuisine", "expected"),
    [
        ("Biryani", "Biryani"),
        ("Chinese", "Chinese"),
        ("Desserts", "Desserts"),
        ("Healthy", "Healthy"),
        ("North Indian", "North Indian"),
        ("Seafood", "Seafood"),
        ("South Indian", "South Indian"),
        ("Street Food", "Street Food"),
    ],
)
def test_supported_cuisine_filters_are_preserved(
    monkeypatch,
    cuisine,
    expected,
):
    _, captured, _ = run_search(
        monkeypatch,
        diet="veg",
        cuisine=cuisine,
    )

    assert captured["cuisine"] == expected


@pytest.mark.parametrize(
    "cuisine",
    [
        "Jain",
        "lunch",
        "gluten free",
        "breakfast",
        "",
    ],
)
def test_unsupported_cuisine_filters_are_ignored(
    monkeypatch,
    cuisine,
):
    _, captured, _ = run_search(
        monkeypatch,
        diet="veg",
        cuisine=cuisine,
    )

    assert captured["cuisine"] is None


def test_supported_cuisine_filter_is_case_insensitive(
    monkeypatch,
):
    _, captured, _ = run_search(
        monkeypatch,
        diet="veg",
        cuisine="  nOrTh InDiAn  ",
    )

    assert captured["cuisine"] == "North Indian"


def test_update_cart_item_sets_exact_quantity(monkeypatch):
    user = SimpleNamespace(id="user-1")
    db = object()
    captured = {}

    @contextmanager
    def fake_authenticated_database():
        yield db, user

    def fake_update_cart_item(**kwargs):
        captured.update(kwargs)
        return {
            "items": [
                {
                    "id": "item-1",
                    "quantity": kwargs["payload"].quantity,
                }
            ],
            "total_amount": 100,
        }

    monkeypatch.setattr(
        mcp_server,
        "authenticated_database",
        fake_authenticated_database,
    )
    monkeypatch.setattr(
        mcp_server.cart_router,
        "update_cart_item",
        fake_update_cart_item,
    )

    result = mcp_server.update_cart_item(
        item_id="item-1",
        quantity=1,
    )

    assert result["success"] is True
    assert result["quantity_set_to"] == 1
    assert result["cart"]["items"][0]["quantity"] == 1
    assert captured["item_id"] == "item-1"
    assert captured["payload"].quantity == 1
    assert captured["db"] is db
    assert captured["current_user"] is user


def test_update_cart_item_rejects_invalid_quantity():
    with pytest.raises(ValidationError):
        mcp_server.update_cart_item(
            item_id="item-1",
            quantity=0,
        )


def test_update_cart_item_returns_ownership_error(monkeypatch):
    user = SimpleNamespace(id="user-1")

    @contextmanager
    def fake_authenticated_database():
        yield object(), user

    def fake_update_cart_item(**kwargs):
        raise HTTPException(
            status_code=404,
            detail="Cart item not found",
        )

    monkeypatch.setattr(
        mcp_server,
        "authenticated_database",
        fake_authenticated_database,
    )
    monkeypatch.setattr(
        mcp_server.cart_router,
        "update_cart_item",
        fake_update_cart_item,
    )

    result = mcp_server.update_cart_item(
        item_id="another-users-item",
        quantity=1,
    )

    assert result["success"] is False
    assert result["status_code"] == 404
    assert result["error"] == "Cart item not found"


def test_remove_cart_item_delegates_to_authenticated_route(monkeypatch):
    user = SimpleNamespace(id="user-1")
    db = object()
    captured = {}

    @contextmanager
    def fake_authenticated_database():
        yield db, user

    def fake_remove_cart_item(**kwargs):
        captured.update(kwargs)
        return {
            "items": [],
            "item_count": 0,
            "total_amount": 0,
        }

    monkeypatch.setattr(
        mcp_server,
        "authenticated_database",
        fake_authenticated_database,
    )
    monkeypatch.setattr(
        mcp_server.cart_router,
        "remove_cart_item",
        fake_remove_cart_item,
    )

    result = mcp_server.remove_cart_item(
        item_id="item-1",
    )

    assert result["success"] is True
    assert result["cart"]["items"] == []
    assert captured["item_id"] == "item-1"
    assert captured["db"] is db
    assert captured["current_user"] is user


def test_remove_cart_item_returns_ownership_error(monkeypatch):
    user = SimpleNamespace(id="user-1")

    @contextmanager
    def fake_authenticated_database():
        yield object(), user

    def fake_remove_cart_item(**kwargs):
        raise HTTPException(
            status_code=404,
            detail="Cart item not found",
        )

    monkeypatch.setattr(
        mcp_server,
        "authenticated_database",
        fake_authenticated_database,
    )
    monkeypatch.setattr(
        mcp_server.cart_router,
        "remove_cart_item",
        fake_remove_cart_item,
    )

    result = mcp_server.remove_cart_item(
        item_id="another-users-item",
    )

    assert result["success"] is False
    assert result["status_code"] == 404
    assert result["error"] == "Cart item not found"
