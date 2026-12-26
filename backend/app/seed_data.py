
import json
from pathlib import Path

from .database import Base, engine, SessionLocal
from .models import Restaurant, Dish


# Project root: twiggy-genie/
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"


def load_json(filename):
    file_path = DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(
            f"Dataset file not found: {file_path}"
        )

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database():

    restaurants_data = load_json("restaurants.json")
    dishes_data = load_json("dishes.json")

    print(f"Found {len(restaurants_data)} restaurants")
    print(f"Found {len(dishes_data)} dishes")

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        for item in restaurants_data:
            existing = db.get(Restaurant, item["id"])

            if existing is None:
                db.add(Restaurant(**item))

        db.flush()

        for item in dishes_data:
            existing = db.get(Dish, item["id"])

            if existing is None:
                db.add(Dish(**item))

        db.commit()

        restaurant_count = db.query(Restaurant).count()
        dish_count = db.query(Dish).count()

        print("\nDatabase seeding completed!")
        print(f"Restaurants in database: {restaurant_count}")
        print(f"Dishes in database: {dish_count}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
