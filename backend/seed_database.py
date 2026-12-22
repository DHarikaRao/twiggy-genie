
import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.database import Base, engine, SessionLocal
from app.models import Restaurant, Dish


PROJECT_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_DIR / "dataset" / "twiggy_genie_v1"

RESTAURANTS_FILE = DATASET_DIR / "restaurants.json"
DISHES_FILE = DATASET_DIR / "dishes.json"


def load_json(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database(db: Session):
    """Insert or update restaurant and dish records safely."""

    restaurants = load_json(RESTAURANTS_FILE)
    dishes = load_json(DISHES_FILE)

    try:
        for restaurant_data in restaurants:
            db.merge(Restaurant(**restaurant_data))

        for dish_data in dishes:
            db.merge(Dish(**dish_data))

        db.commit()

        return {
            "restaurants": db.query(Restaurant).count(),
            "dishes": db.query(Dish).count()
        }

    except Exception:
        db.rollback()
        raise


def run_seed():
    """Create tables and seed the local database."""

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        result = seed_database(db)

        print("========== DATABASE VERIFICATION ==========")
        print(f"Total restaurants: {result['restaurants']}")
        print(f"Total dishes: {result['dishes']}")

        restaurant = db.get(Restaurant, "R001")
        dish = db.get(Dish, "D0001")

        print(
            "Sample restaurant:",
            restaurant.name if restaurant else "NOT FOUND"
        )
        print(
            "Sample dish:",
            dish.name if dish else "NOT FOUND"
        )

    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
