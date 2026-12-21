
import json
from pathlib import Path

from app.database import Base, engine, SessionLocal
from app.models import Restaurant, Dish

# Locate the original dataset
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_DIR / "dataset" / "twiggy_genie_v1"

RESTAURANTS_FILE = DATASET_DIR / "restaurants.json"
DISHES_FILE = DATASET_DIR / "dishes.json"


def load_json(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database():
    # Create database tables
    Base.metadata.create_all(bind=engine)

    restaurants = load_json(RESTAURANTS_FILE)
    dishes = load_json(DISHES_FILE)

    db = SessionLocal()

    try:
        # Insert or update restaurants
        for restaurant_data in restaurants:
            db.merge(Restaurant(**restaurant_data))

        db.commit()
        print(f"Restaurants processed: {len(restaurants)}")

        # Insert or update dishes
        for dish_data in dishes:
            db.merge(Dish(**dish_data))

        db.commit()
        print(f"Dishes processed: {len(dishes)}")

        # Verify database records
        restaurant_count = db.query(Restaurant).count()
        dish_count = db.query(Dish).count()

        print("\n========== DATABASE VERIFICATION ==========")
        print(f"Total restaurants: {restaurant_count}")
        print(f"Total dishes: {dish_count}")

        # Verify original evaluation IDs
        restaurant = db.get(Restaurant, "R001")
        dish = db.get(Dish, "D0001")

        print("\nSample restaurant:", restaurant.name if restaurant else "NOT FOUND")
        print("Sample dish:", dish.name if dish else "NOT FOUND")

    except Exception as error:
        db.rollback()
        raise error

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
