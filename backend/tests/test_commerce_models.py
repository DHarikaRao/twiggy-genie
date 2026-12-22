
import pytest

from datetime import datetime, timezone

from sqlalchemy import create_engine, inspect, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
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
from app.services.time_utils import utcnow, as_utc


def create_sqlite_test_engine():
    """Create an SQLite test engine with foreign keys enabled."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def test_commerce_tables_are_created():
    engine = create_sqlite_test_engine()

    try:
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

    finally:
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

        assert (
            user_foreign_keys[0].column.table.name
            == "users"
        )


def test_cart_and_order_relationships_are_registered():
    assert "items" in Cart.__mapper__.relationships
    assert "cart" in CartItem.__mapper__.relationships

    assert "items" in Order.__mapper__.relationships
    assert "order" in OrderItem.__mapper__.relationships


def test_confirmation_has_required_fields():
    columns = OrderConfirmation.__table__.columns

    expected_columns = {
        "expires_at",
        "used_at",
        "revoked_at",
        "high_value",
        "cart_snapshot_hash",
        "user_id",
        "cart_id",
        "total_amount",
    }

    assert expected_columns.issubset(
        set(columns.keys())
    )


def test_order_has_required_fields():
    columns = Order.__table__.columns

    expected_columns = {
        "prep_minutes",
        "travel_minutes",
        "cancelled_at",
        "confirmation_id",
        "status",
        "total_amount",
    }

    assert expected_columns.issubset(
        set(columns.keys())
    )


def test_cart_rejects_nonexistent_user():
    engine = create_sqlite_test_engine()
    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(bind=engine)
    db = TestingSession()

    try:
        cart = Cart(user_id="no-such-user")

        db.add(cart)

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()

    finally:
        db.close()
        engine.dispose()


def test_one_cart_per_user():
    engine = create_sqlite_test_engine()
    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(bind=engine)
    db = TestingSession()

    try:
        user = User(
            name="Test User",
            email="cart-test@example.com",
            hashed_password="test-hash",
            city="Hyderabad",
        )

        db.add(user)
        db.commit()

        db.add_all([
            Cart(user_id=user.id),
            Cart(user_id=user.id),
        ])

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()

    finally:
        db.close()
        engine.dispose()


def test_deleting_user_cascades_to_cart_and_items():
    engine = create_sqlite_test_engine()
    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(bind=engine)
    db = TestingSession()

    try:
        user = User(
            name="Cascade User",
            email="cascade-test@example.com",
            hashed_password="test-hash",
            city="Hyderabad",
        )

        restaurant = Restaurant(
            id="TEST_R1",
            name="Test Restaurant",
            city="Hyderabad",
            cuisine="Indian",
            lat=17.385,
            lng=78.4867,
        )

        db.add_all([user, restaurant])
        db.commit()

        dish = Dish(
            id="TEST_D1",
            restaurant_id=restaurant.id,
            name="Test Dosa",
            veg_type="veg",
            price=150,
        )

        db.add(dish)
        db.commit()

        cart = Cart(user_id=user.id)

        db.add(cart)
        db.commit()

        cart_item = CartItem(
            user_id=user.id,
            cart_id=cart.id,
            dish_id=dish.id,
            dish_name=dish.name,
            unit_price=dish.price,
            quantity=2,
        )

        db.add(cart_item)
        db.commit()

        user_id = user.id

        db.delete(user)
        db.commit()

        assert db.query(Cart).filter(
            Cart.user_id == user_id
        ).count() == 0

        assert db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).count() == 0

    finally:
        db.close()
        engine.dispose()


def test_utc_helpers_handle_sqlite_naive_datetimes():
    aware = utcnow()

    naive = datetime(
        2026, 12, 22, 10, 0, 0
    )

    normalized = as_utc(naive)

    assert aware.tzinfo == timezone.utc
    assert normalized.tzinfo == timezone.utc

    assert as_utc(aware) == aware

    assert isinstance(
        normalized < utcnow(),
        bool,
    )
def test_cart_can_be_reused_after_clearing_items():
    engine = create_sqlite_test_engine()
    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(bind=engine)
    db = TestingSession()

    try:
        user = User(
            name="Reuse User",
            email="reuse-test@example.com",
            hashed_password="test-hash",
            city="Hyderabad",
        )

        restaurant = Restaurant(
            id="REUSE_R1",
            name="Reuse Restaurant",
            city="Hyderabad",
            cuisine="Indian",
            lat=17.385,
            lng=78.4867,
        )

        db.add_all([user, restaurant])
        db.commit()

        dish = Dish(
            id="REUSE_D1",
            restaurant_id=restaurant.id,
            name="Masala Dosa",
            veg_type="veg",
            price=150,
        )

        db.add(dish)
        db.commit()

        cart = Cart(user_id=user.id)
        db.add(cart)
        db.commit()

        original_cart_id = cart.id

        cart.items.append(
            CartItem(
                user_id=user.id,
                dish_id=dish.id,
                dish_name=dish.name,
                unit_price=dish.price,
                quantity=1,
            )
        )
        db.commit()

        assert len(cart.items) == 1

        # Simulate successful checkout: clear items, retain cart.
        cart.items.clear()
        db.commit()

        reused_cart = db.query(Cart).filter(
            Cart.user_id == user.id
        ).one()

        assert reused_cart.id == original_cart_id
        assert len(reused_cart.items) == 0

        reused_cart.items.append(
            CartItem(
                user_id=user.id,
                dish_id=dish.id,
                dish_name=dish.name,
                unit_price=dish.price,
                quantity=2,
            )
        )
        db.commit()

        assert len(reused_cart.items) == 1
        assert reused_cart.items[0].quantity == 2

    finally:
        db.close()
        engine.dispose()