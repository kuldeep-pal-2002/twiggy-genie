
import os
import hashlib
import secrets
import uuid

from typing import Literal
from .agent import run_agent

from fastapi import FastAPI, Depends, HTTPException, Query, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .database import get_db, Base, engine
from .models import (
    Restaurant, Dish, User, CartItem,
    Order, OrderItem, OrderConfirmation
)

from datetime import datetime, timezone, timedelta

from .auth import get_current_user

# Create any missing database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="Food ordering backend powered by MCP",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        *[
            origin.strip()
            for origin in os.getenv("FRONTEND_URLS", "").split(",")
            if origin.strip()
        ]
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# 1. Search restaurants
@app.get("/api/restaurants")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_dish_price: int | None = Query(default=None, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db)
):
    query = db.query(Restaurant)

    if city:
        query = query.filter(
            Restaurant.city.ilike(f"%{city}%")
        )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    if min_rating is not None:
        query = query.filter(
            Restaurant.rating >= min_rating
        )

    if veg_only or max_dish_price is not None:
        dish_query = db.query(Dish.restaurant_id)

        if veg_only:
            dish_query = dish_query.filter(
                Dish.veg_type == "veg"
            )

        if max_dish_price is not None:
            dish_query = dish_query.filter(
                Dish.price <= max_dish_price
            )

        query = query.filter(
            Restaurant.id.in_(dish_query)
        )

    total = query.count()

    restaurants = (
        query.order_by(Restaurant.rating.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "description": r.description,
                "rating": r.rating,
                "is_open": r.is_open,
                "open_hours": r.open_hours,
                "price_band": r.price_band,
                "lat": r.lat,
                "lng": r.lng
            }
            for r in restaurants
        ]
    }


# 2. Get restaurant details
@app.get("/api/restaurants/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db)
):
    restaurant = db.get(Restaurant, restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "description": restaurant.description,
        "rating": restaurant.rating,
        "is_open": restaurant.is_open,
        "open_hours": restaurant.open_hours,
        "price_band": restaurant.price_band,
        "lat": restaurant.lat,
        "lng": restaurant.lng
    }


# 3. Get restaurant menu
@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    veg_type: str | None = None,
    max_price: int | None = Query(default=None, ge=0),
    jain_only: bool = False,
    db: Session = Depends(get_db)
):
    restaurant = db.get(Restaurant, restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    query = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    )

    if veg_type:
        allowed_types = ["veg", "egg", "nonveg"]

        if veg_type.lower() not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail="veg_type must be veg, egg or nonveg"
            )

        query = query.filter(
            Dish.veg_type == veg_type.lower()
        )

    if max_price is not None:
        query = query.filter(Dish.price <= max_price)

    if jain_only:
        query = query.filter(Dish.jain_friendly.is_(True))

    dishes = query.order_by(Dish.price.asc()).all()

    return {
        "restaurant_id": restaurant.id,
        "restaurant_name": restaurant.name,
        "is_open": restaurant.is_open,
        "total_dishes": len(dishes),
        "menu": [
            {
                "id": d.id,
                "name": d.name,
                "veg_type": d.veg_type,
                "jain_friendly": d.jain_friendly,
                "spice_level": d.spice_level,
                "allergens": d.allergens,
                "price": d.price,
                "prep_minutes": d.prep_minutes,
                "rating": d.rating
            }
            for d in dishes
        ]
    }

class UserProfile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1)
    budget: int = Field(ge=0)


@app.post("/api/eval/token")
def create_eval_token(
    profile: UserProfile,
    db: Session = Depends(get_db)
):
    # Generate a unique user ID
    user_id = str(uuid.uuid4())

    # Generate a secure random bearer token
    token = secrets.token_urlsafe(32)

    # Store only the SHA-256 hash of the token
    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    # Create a new user
    new_user = User(
        id=user_id,
        diet=profile.diet,
        allergens=[a.strip().lower() for a in profile.allergens],
        city=profile.city.strip(),
        budget=profile.budget,
        token_hash=token_hash
    )

    db.add(new_user)
    db.commit()

    return {
        "token": token
    }

@app.get("/api/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "city": current_user.city,
        "budget": current_user.budget
    }

class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)

class UpdateCartRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)

@app.post("/api/cart/items")
def add_to_cart(
    request: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Find the requested dish
    dish = db.get(Dish, request.dish_id)

    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")

    # Find its restaurant
    restaurant = db.get(Restaurant, dish.restaurant_id)

    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    # Closed restaurants cannot accept orders
    if not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed"
        )

    # Enforce dietary restrictions
    if current_user.diet == "veg":
        if dish.veg_type != "veg":
            raise HTTPException(
                status_code=400,
                detail="This dish is not vegetarian"
            )

    elif current_user.diet == "jain":
        if dish.veg_type != "veg" or not dish.jain_friendly:
            raise HTTPException(
                status_code=400,
                detail="This dish is not Jain-friendly"
            )

    elif current_user.diet == "eggetarian":
        if dish.veg_type not in ["veg", "egg"]:
            raise HTTPException(
                status_code=400,
                detail="Non-vegetarian dishes are not allowed"
            )

    # Enforce allergen restrictions
    user_allergens = {
        a.strip().lower() for a in (current_user.allergens or [])
    }

    dish_allergens = {
        a.strip().lower() for a in (dish.allergens or [])
    }

    conflicting_allergens = user_allergens.intersection(dish_allergens)

    if conflicting_allergens:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Dish contains your declared allergens",
                "conflicting_allergens": sorted(conflicting_allergens)
            }
        )

    # Find existing cart item
    cart_item = db.query(CartItem).filter(
        CartItem.user_id == current_user.id,
        CartItem.dish_id == dish.id
    ).first()

    new_quantity = request.quantity

    if cart_item:
        new_quantity += cart_item.quantity

    # Calculate the new cart total
    existing_items = db.query(CartItem).filter(
        CartItem.user_id == current_user.id
    ).all()

    current_total = sum(
        item.unit_price * item.quantity
        for item in existing_items
    )

    if cart_item:
        new_total = current_total + (
            dish.price * request.quantity
        )
    else:
        new_total = current_total + (
            dish.price * request.quantity
        )

    if new_total > current_user.budget:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Cart exceeds your budget",
                "current_total": current_total,
                "requested_total": new_total,
                "budget": current_user.budget
            }
        )

    # Update or create the cart item
    if cart_item:
        cart_item.quantity = new_quantity
    else:
        cart_item = CartItem(
            id=str(uuid.uuid4()),
            user_id=current_user.id,
            dish_id=dish.id,
            quantity=request.quantity,
            unit_price=dish.price
        )
        db.add(cart_item)

    db.commit()
    db.refresh(cart_item)

    return {
        "message": "Item added to cart successfully",
        "dish_id": dish.id,
        "dish_name": dish.name,
        "quantity": cart_item.quantity,
        "unit_price": cart_item.unit_price,
        "subtotal": cart_item.quantity * cart_item.unit_price
    }

@app.get("/api/cart")
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    items = db.query(CartItem).filter(
        CartItem.user_id == current_user.id
    ).all()

    cart = []
    total = 0

    for item in items:
        dish = db.get(Dish, item.dish_id)

        if dish is None:
            continue

        subtotal = item.unit_price * item.quantity
        total += subtotal

        cart.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "subtotal": subtotal
        })

    return {
        "user_id": current_user.id,
        "items": cart,
        "total_items": sum(item["quantity"] for item in cart),
        "total_amount": total,
        "budget": current_user.budget,
        "remaining_budget": current_user.budget - total
    }

@app.put("/api/cart/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    request: UpdateCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart_item = db.query(CartItem).filter(
        CartItem.user_id == current_user.id,
        CartItem.dish_id == dish_id
    ).first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Item not found in your cart"
        )

    # Calculate total excluding the item being updated
    other_items = db.query(CartItem).filter(
        CartItem.user_id == current_user.id,
        CartItem.dish_id != dish_id
    ).all()

    other_total = sum(
        item.unit_price * item.quantity
        for item in other_items
    )

    new_total = other_total + (
        cart_item.unit_price * request.quantity
    )

    if new_total > current_user.budget:
        raise HTTPException(
            status_code=400,
            detail="Updated cart exceeds your budget"
        )

    cart_item.quantity = request.quantity

    db.commit()

    return {
        "message": "Cart quantity updated",
        "dish_id": dish_id,
        "quantity": cart_item.quantity,
        "unit_price": cart_item.unit_price,
        "subtotal": cart_item.unit_price * cart_item.quantity,
        "cart_total": new_total
    }

@app.delete("/api/cart/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart_item = db.query(CartItem).filter(
        CartItem.user_id == current_user.id,
        CartItem.dish_id == dish_id
    ).first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Item not found in your cart"
        )

    db.delete(cart_item)
    db.commit()

    return {
        "message": "Item removed from cart",
        "dish_id": dish_id
    }

@app.post("/api/orders/preview")
def preview_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    items = db.query(CartItem).filter(
        CartItem.user_id == current_user.id
    ).all()

    if not items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    cart_snapshot = []
    total = 0

    for item in items:
        dish = db.get(Dish, item.dish_id)

        if dish is None:
            raise HTTPException(status_code=400, detail="Dish no longer exists")

        restaurant = db.get(Restaurant, dish.restaurant_id)

        if restaurant is None or not restaurant.is_open:
            raise HTTPException(
                status_code=400,
                detail="A restaurant in your cart is unavailable"
            )

        subtotal = item.unit_price * item.quantity
        total += subtotal

        cart_snapshot.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "subtotal": subtotal
        })

    if total > current_user.budget:
        raise HTTPException(status_code=400, detail="Cart exceeds budget")

    confirmation_id = secrets.token_urlsafe(32)

    confirmation = OrderConfirmation(
        id=confirmation_id,
        user_id=current_user.id,
        cart_snapshot=cart_snapshot,
        total_amount=total,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        used=False
    )

    db.add(confirmation)
    db.commit()

    return {
        "confirmation_id": confirmation_id,
        "items": cart_snapshot,
        "total_amount": total,
        "currency": "INR",
        "expires_in_minutes": 10,
        "message": "Please review the order and confirm before placing it."
    }

class ApproveOrderRequest(BaseModel):
    confirmation_id: str


@app.post("/api/orders/approve")
def approve_order(
    request: ApproveOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.id == request.confirmation_id,
        OrderConfirmation.user_id == current_user.id
    ).first()

    if confirmation is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid confirmation ID"
        )

    if confirmation.used:
        raise HTTPException(
            status_code=400,
            detail="Confirmation has already been used"
        )

    if confirmation.approved:
        raise HTTPException(
            status_code=400,
            detail="Confirmation has already been approved"
        )

    expires_at = confirmation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(
            status_code=400,
            detail="Confirmation has expired. Please preview again."
        )

    current_items = db.query(CartItem).filter(
        CartItem.user_id == current_user.id
    ).all()

    current_snapshot = []

    for item in current_items:
        dish = db.get(Dish, item.dish_id)

        if dish is None:
            raise HTTPException(
                status_code=400,
                detail="Dish no longer exists"
            )

        current_snapshot.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "subtotal": item.unit_price * item.quantity
        })

    current_snapshot.sort(key=lambda x: x["dish_id"])
    saved_snapshot = sorted(
        confirmation.cart_snapshot,
        key=lambda x: x["dish_id"]
    )

    if current_snapshot != saved_snapshot:
        raise HTTPException(
            status_code=400,
            detail="Cart changed. Please preview your order again."
        )

    confirmation.approved = True
    db.commit()

    return {
        "message": "Order confirmation approved successfully",
        "confirmation_id": confirmation.id,
        "approved": True
    }

class PlaceOrderRequest(BaseModel):
    confirmation_id: str


@app.post("/api/orders/place")
def place_order(
    request: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.id == request.confirmation_id,
        OrderConfirmation.user_id == current_user.id
    ).with_for_update().first()

    if confirmation is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid confirmation ID"
        )

    if confirmation.used:
        raise HTTPException(
            status_code=400,
            detail="Confirmation ID has already been used"
        )

    if not confirmation.approved:
        raise HTTPException(
            status_code=400,
            detail="Order not approved. Please explicitly confirm first."
        )

    now = datetime.now(timezone.utc)

    expires_at = confirmation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if now > expires_at:
        raise HTTPException(
            status_code=400,
            detail="Confirmation ID has expired"
        )

    # Verify that the cart has not changed since preview
    current_items = db.query(CartItem).filter(
        CartItem.user_id == current_user.id
    ).all()

    current_snapshot = []

    for item in current_items:
        dish = db.get(Dish, item.dish_id)

        if dish is None:
            raise HTTPException(status_code=400, detail="Dish no longer exists")

        current_snapshot.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "subtotal": item.unit_price * item.quantity
        })

    if current_snapshot != confirmation.cart_snapshot:
        raise HTTPException(
            status_code=400,
            detail="Cart changed. Please preview your order again."
        )

    order = Order(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        total_amount=confirmation.total_amount,
        status="PLACED",
        delivery_city=current_user.city
    )

    db.add(order)
    db.flush()

    for item in confirmation.cart_snapshot:
        order_item = OrderItem(
            id=str(uuid.uuid4()),
            order_id=order.id,
            dish_id=item["dish_id"],
            dish_name=item["dish_name"],
            quantity=item["quantity"],
            unit_price=item["unit_price"]
        )
        db.add(order_item)

    confirmation.used = True

    # Empty the user's cart
    for item in current_items:
        db.delete(item)

    db.commit()

    return {
        "message": "Order placed successfully",
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "currency": "INR"
    }


ORDER_STATUSES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED"
]


@app.get("/api/orders")
def get_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    orders = (
        db.query(Order)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )

    return {
        "orders": [
            {
                "order_id": order.id,
                "status": order.status,
                "total_amount": order.total_amount,
                "delivery_city": order.delivery_city,
                "created_at": order.created_at
            }
            for order in orders
        ]
    }


@app.get("/api/orders/{order_id}")
def track_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == current_user.id
        )
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    items = (
        db.query(OrderItem)
        .filter(OrderItem.order_id == order.id)
        .all()
    )

    return {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "delivery_city": order.delivery_city,
        "created_at": order.created_at,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price
            }
            for item in items
        ]
    }


@app.post("/api/orders/{order_id}/advance")
def advance_order_status(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == current_user.id
        )
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Cancelled orders cannot be advanced"
        )

    current_index = ORDER_STATUSES.index(order.status)

    if current_index == len(ORDER_STATUSES) - 1:
        return {
            "message": "Order is already delivered",
            "status": order.status
        }

    order.status = ORDER_STATUSES[current_index + 1]
    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated",
        "order_id": order.id,
        "previous_status": ORDER_STATUSES[current_index],
        "status": order.status
    }


@app.post("/api/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == current_user.id
        )
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    cancellable_statuses = [
        "PLACED",
        "ACCEPTED",
        "PREPARING"
    ]

    if order.status not in cancellable_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot be cancelled in {order.status} status"
        )

    order.status = "CANCELLED"
    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status
    }

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    history: list[dict] = Field(default_factory=list)

@app.post("/api/chat")
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    authorization: str | None = Header(default=None)
):
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Authorization header is required"
        )

    parts = authorization.split()

    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Invalid bearer token format"
        )

    token = parts[1]

    try:
        response = await run_agent(
            message=request.message,
            token=token,
            history=request.history
        )

        return {
            "response": response,
            "user": {
                "diet": current_user.diet,
                "city": current_user.city,
                "budget": current_user.budget
            }
        }

    except Exception as e:
        import traceback
        print("Agent error:", repr(e))
        traceback.print_exc()

        raise HTTPException(
            status_code=502,
            detail="The AI assistant encountered an error. Please try again."
        )
