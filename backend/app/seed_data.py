import json
from pathlib import Path

from sqlalchemy import select

from .database import Base, engine, SessionLocal
from .models import Restaurant, Dish


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "twiggy_genie_v1"


def load_json(filename):
    file_path = DATA_DIR / filename
    if not file_path.exists():
        raise FileNotFoundError(f"Missing file: {file_path}")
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
        existing_restaurant_ids = set(
            db.scalars(select(Restaurant.id)).all()
        )

        new_restaurants = [
            Restaurant(**item)
            for item in restaurants_data
            if item["id"] not in existing_restaurant_ids
        ]

        db.add_all(new_restaurants)
        db.flush()

        print(f"Added {len(new_restaurants)} restaurants")

        existing_dish_ids = set(
            db.scalars(select(Dish.id)).all()
        )

        new_dishes = [
            Dish(**item)
            for item in dishes_data
            if item["id"] not in existing_dish_ids
        ]

        db.add_all(new_dishes)
        db.commit()

        print("\nDatabase seeding completed!")
        print(f"Restaurants in database: {db.query(Restaurant).count()}")
        print(f"Dishes in database: {db.query(Dish).count()}")

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
