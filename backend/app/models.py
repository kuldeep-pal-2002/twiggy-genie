
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    ForeignKey,
    JSON,
    UniqueConstraint,
    DateTime
)

from datetime import datetime, timezone, timedelta

from .database import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    city = Column(String, nullable=False, index=True)
    cuisine = Column(String, nullable=False)
    description = Column(String)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(String)
    is_open = Column(Boolean, default=True)
    price_band = Column(Integer)


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True, index=True)

    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False,
        index=True
    )

    name = Column(String, nullable=False)
    veg_type = Column(String, nullable=False)
    jain_friendly = Column(Boolean, default=False)
    spice_level = Column(Integer)
    allergens = Column(JSON, default=list)
    allergen_info_verified = Column(Boolean, default=False, nullable=False)
    price = Column(Integer, nullable=False)
    prep_minutes = Column(Integer)
    rating = Column(Float)

from datetime import datetime, timezone

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    diet = Column(String, nullable=False)
    allergens = Column(JSON, default=list)
    city = Column(String, nullable=False)
    budget = Column(Integer, nullable=False)
    token_hash = Column(String, unique=True, nullable=False, index=True)
    created_at = Column(String, default=lambda: datetime.now(timezone.utc).isoformat())

class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "dish_id", name="unique_user_dish"),
    )

class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    total_amount = Column(Integer, nullable=False)
    status = Column(String, nullable=False, default="PLACED")
    delivery_city = Column(String, nullable=False)
    created_at = Column(
        String,
        default=lambda: datetime.now(timezone.utc).isoformat()
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(String, primary_key=True, index=True)
    order_id = Column(String, ForeignKey("orders.id"), nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    dish_name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Integer, nullable=False)

class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    cart_snapshot = Column(JSON, nullable=False)
    total_amount = Column(Integer, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, default=False)
    approved = Column(Boolean, default=False, nullable=False)