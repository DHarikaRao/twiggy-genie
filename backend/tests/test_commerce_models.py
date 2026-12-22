from sqlalchemy import create_engine, inspect
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import (
    User,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation,
)


def test_commerce_tables_are_created():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)

    expected_tables = {
        "users",
        "restaurants",
        "dishes",
        "carts",
        "cart_items",
        "orders",
        "order_items",
        "order_confirmations",
    }

    assert expected_tables.issubset(
        set(inspector.get_table_names())
    )

    engine.dispose()


def test_commerce_tables_have_user_foreign_keys():
    tables = [
        "carts",
        "cart_items",
        "orders",
        "order_items",
        "order_confirmations",
    ]

    for table_name in tables:
        table = Base.metadata.tables[table_name]

        user_foreign_keys = [
            fk
            for fk in table.foreign_keys
            if fk.parent.name == "user_id"
        ]

        assert len(user_foreign_keys) == 1
        assert user_foreign_keys[0].column.table.name == "users"


def test_cart_and_order_relationships_are_registered():
    assert "items" in Cart.__mapper__.relationships
    assert "cart" in CartItem.__mapper__.relationships

    assert "items" in Order.__mapper__.relationships
    assert "order" in OrderItem.__mapper__.relationships


def test_confirmation_has_expiry_and_usage_fields():
    columns = OrderConfirmation.__table__.columns

    assert "expires_at" in columns
    assert "used_at" in columns
    assert "cart_snapshot_hash" in columns
    assert "user_id" in columns
    assert "cart_id" in columns
