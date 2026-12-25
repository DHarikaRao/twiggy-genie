from contextlib import contextmanager
from types import SimpleNamespace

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


def test_non_jain_user_keeps_jain_cuisine_filter(monkeypatch):
    _, captured, _ = run_search(
        monkeypatch,
        diet="veg",
        cuisine="Jain",
    )

    assert captured["cuisine"] == "Jain"