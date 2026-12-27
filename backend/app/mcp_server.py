
import json
import hashlib
import uuid
import secrets
import os
from datetime import datetime, timezone, timedelta

from app.models import (
    Restaurant, Dish, User, CartItem,
    Order, OrderItem, OrderConfirmation
)

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.middleware.auth_context import get_access_token

from app.database import SessionLocal

def normalize_allergen(value):
    value = value.strip().lower()
    aliases = {
        "peanuts": "peanut",
        "tree nuts": "tree_nut",
        "tree-nut": "tree_nut",
        "tree nuts": "tree_nut",
    }
    return aliases.get(value, value)


class TwiggyTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        token_hash = hashlib.sha256(
            token.encode("utf-8")
        ).hexdigest()

        db = SessionLocal()

        try:
            user = db.query(User).filter(
                User.token_hash == token_hash
            ).first()

            if user is None:
                return None

            return AccessToken(
                token=token,
                client_id=user.id,
                subject=user.id,
                scopes=["twiggy"],
                claims={"user_id": user.id}
            )

        finally:
            db.close()


# Create the MCP server with bearer authentication
mcp = FastMCP(
    "Twiggy Genie",
    host="0.0.0.0",
    port=int(os.getenv("PORT", "8001")),
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=os.getenv("AUTH_ISSUER_URL", "http://127.0.0.1:8000"),
        resource_server_url=None,
        required_scopes=["twiggy"]
    )
)

def get_authenticated_user():
    access_token = get_access_token()

    if access_token is None or not access_token.subject:
        raise RuntimeError("Authentication required")

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == access_token.subject
        ).first()

        if user is None:
            raise RuntimeError("Authenticated user not found")

        return user.id

    finally:
        db.close()



@mcp.tool()
def search_restaurants(
    cuisine: str = "",
    veg_only: bool = False,
    min_rating: float = 0,
    max_dish_price: int = 10000
) -> str:
    """
    Search restaurants using the authenticated user's
    registered city, diet, allergens and price constraints.

    IMPORTANT:
    - The city parameter is ignored.
    - Always search only in the authenticated user's registered city.
    - Never infer or substitute a city from the user's message.
    - The registered_city field in the result is authoritative.
    """

    db = SessionLocal()

    try:
        user_id = get_authenticated_user()

        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            return json.dumps({
                "error": "Authenticated user not found"
            })

        registered_city = user.city

        user_allergens = {
            normalize_allergen(a) for a in (user.allergens or [])
        }

        restaurant_query = db.query(Restaurant).filter(
            Restaurant.city.ilike(registered_city),
            Restaurant.rating >= min_rating,
            Restaurant.is_open == True
        )

        if cuisine:
            restaurant_query = restaurant_query.filter(
                Restaurant.cuisine.ilike(f"%{cuisine}%")
            )

        restaurants = restaurant_query.all()

        if not restaurants:
            return json.dumps({
                "total": 0,
                "registered_city": registered_city,
                "restaurants": []
            })

        restaurant_ids = [
            restaurant.id for restaurant in restaurants
        ]

        dish_query = db.query(Dish).filter(
            Dish.restaurant_id.in_(restaurant_ids),
            Dish.price <= max_dish_price
        )

        # Enforce the authenticated user's registered diet.
        if user.diet == "veg" or veg_only:
            dish_query = dish_query.filter(
                Dish.veg_type == "veg"
            )

        if user.diet == "jain":
            dish_query = dish_query.filter(
                Dish.veg_type == "veg",
                Dish.jain_friendly == True
            )

        if user.diet == "eggetarian":
            dish_query = dish_query.filter(
                Dish.veg_type != "nonveg"
            )

        matching_dishes = dish_query.all()

        # Keep only restaurants with at least one eligible dish.
        eligible_restaurant_ids = set()
        unverified_dish_count = 0
        allergen_conflict_count = 0

        for dish in matching_dishes:

            dish_allergens = {
                normalize_allergen(a) for a in (dish.allergens or [])
            }

            conflicts = user_allergens.intersection(
                dish_allergens
            )

            if user_allergens and not dish.allergen_info_verified:
                unverified_dish_count += 1
                continue

            if conflicts:
                allergen_conflict_count += 1
                continue

            eligible_restaurant_ids.add(dish.restaurant_id)

        results = [
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
                "price_band": restaurant.price_band
            }
            for restaurant in restaurants
            if restaurant.id in eligible_restaurant_ids
        ]

        return json.dumps({
            "total": len(results),
            "registered_city": registered_city,
            "restaurants": results,
            "allergen_filter_applied": bool(user_allergens),
            "unverified_dish_count": unverified_dish_count,
            "allergen_conflict_count": allergen_conflict_count
        })

    except Exception as e:
        return json.dumps({"error": str(e)})

    finally:
        db.close()

@mcp.tool()
def get_menu(
    restaurant_id: str,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: int = 10000
) -> str:
    """
    Get a restaurant menu while enforcing the user's dietary
    and allergen restrictions.
    """
    db = SessionLocal()

    try:
        user_id = get_authenticated_user()

        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if user is None:
            return json.dumps({"error": "Authenticated user not found"})

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id
        ).first()

        if restaurant is None:
            return json.dumps({"error": "Restaurant not found"})

        query = db.query(Dish).filter(
            Dish.restaurant_id == restaurant_id
        )

        if veg_only or user.diet == "veg":
            query = query.filter(Dish.veg_type == "veg")

        if jain_only or user.diet == "jain":
            query = query.filter(
                Dish.veg_type == "veg",
                Dish.jain_friendly == True
            )

        if user.diet == "eggetarian":
            query = query.filter(Dish.veg_type != "nonveg")

        query = query.filter(Dish.price <= max_price)

        user_allergens = {
            normalize_allergen(a) for a in (user.allergens or [])
        }

        dishes = query.all()
        results = []

        for dish in dishes:

            dish_allergens = {
                normalize_allergen(a) for a in (dish.allergens or [])
            }

            conflicts = user_allergens.intersection(dish_allergens)

            if user_allergens and (
                not dish.allergen_info_verified or conflicts
            ):
                continue

            results.append({
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "allergens": dish.allergens,
                "allergen_info_verified": dish.allergen_info_verified,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes
            })

        return json.dumps({
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "total_dishes": len(results),
            "dishes": results
        })

    except Exception as e:
        return json.dumps({"error": str(e)})

    finally:
        db.close()

@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> str:
    """
    Add a dish to the authenticated user's cart.
    Enforces dietary restrictions, allergens and budget.
    """

    if quantity <= 0:
        return json.dumps({"error": "Quantity must be greater than zero"})

    user_id = get_authenticated_user()
    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        dish = db.query(Dish).filter(
            Dish.id == dish_id
        ).first()

        if dish is None:
            return json.dumps({"error": "Dish not found"})

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if restaurant is None or not restaurant.is_open:
            return json.dumps({
                "error": "Restaurant is closed or unavailable"
            })

        # Dietary restrictions
        if user.diet == "veg" and dish.veg_type != "veg":
            return json.dumps({
                "error": "Only vegetarian dishes are allowed"
            })

        if user.diet == "jain" and (
            dish.veg_type != "veg" or not dish.jain_friendly
        ):
            return json.dumps({
                "error": "Dish does not satisfy Jain dietary requirements"
            })

        if user.diet == "eggetarian" and dish.veg_type == "nonveg":
            return json.dumps({
                "error": "Non-vegetarian dishes are not allowed"
            })

        # Allergen check
        user_allergens = {
            normalize_allergen(a) for a in (user.allergens or [])
        }
        # Require verified allergen information for users with allergies
        if user_allergens and not dish.allergen_info_verified:
            return json.dumps({
                "error": "Allergen information is not verified for this dish. Please choose another dish."
            })

        dish_allergens = {
            normalize_allergen(a) for a in (dish.allergens or [])
        }

        conflicts = user_allergens.intersection(dish_allergens)

        if conflicts:
            return json.dumps({
                "error": "Dish contains declared allergens",
                "conflicting_allergens": sorted(conflicts)
            })

        # Find existing cart item
        cart_item = db.query(CartItem).filter(
            CartItem.user_id == user_id,
            CartItem.dish_id == dish_id
        ).first()

        if cart_item:
            cart_item.quantity += quantity
        else:
            cart_item = CartItem(
                id=str(uuid.uuid4()),
                user_id=user_id,
                dish_id=dish_id,
                quantity=quantity,
                unit_price=dish.price
            )
            db.add(cart_item)

        # Calculate complete cart total
        db.flush()

        cart_items = db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).all()

        total = sum(
            item.quantity * item.unit_price
            for item in cart_items
        )

        if total > user.budget:
            db.rollback()
            return json.dumps({
                "error": "Cart exceeds your budget",
                "budget": user.budget,
                "attempted_total": total
            })

        db.commit()

        return json.dumps({
            "message": "Dish added to cart successfully",
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity_added": quantity,
            "cart_total": total,
            "budget": user.budget,
            "remaining_budget": user.budget - total
        })

    except Exception as e:
        db.rollback()
        return json.dumps({"error": str(e)})

    finally:
        db.close()

@mcp.tool()
def view_cart() -> str:
    """
    View the authenticated user's shopping cart,
    including item subtotals and remaining budget.
    """

    user_id = get_authenticated_user()
    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        cart_items = db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).all()

        items = []
        total = 0

        for item in cart_items:

            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if dish is None:
                continue

            subtotal = item.quantity * item.unit_price
            total += subtotal

            items.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": subtotal
            })

        return json.dumps({
            "user_id": user_id,
            "items": items,
            "total_items": len(items),
            "total_amount": total,
            "currency": "INR",
            "budget": user.budget,
            "remaining_budget": user.budget - total
        })

    except Exception as e:
        return json.dumps({"error": str(e)})

    finally:
        db.close()

@mcp.tool()
def preview_order() -> str:
    """
    Generate an order preview and secure confirmation ID.
    The user must explicitly confirm before placing the order.
    """

    user_id = get_authenticated_user()
    db = SessionLocal()

    try:
        cart_items = db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).all()

        if not cart_items:
            return json.dumps({
                "error": "Your cart is empty"
            })

        items = []
        total = 0

        for item in cart_items:
            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if dish is None:
                return json.dumps({
                    "error": f"Dish {item.dish_id} is unavailable"
                })

            subtotal = item.quantity * item.unit_price
            total += subtotal

            items.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": subtotal
            })

        user = db.query(User).filter(
            User.id == user_id
        ).first()

        if total > user.budget:
            return json.dumps({
                "error": "Cart exceeds your budget"
            })

        confirmation_id = secrets.token_urlsafe(32)

        confirmation = OrderConfirmation(
            id=confirmation_id,
            user_id=user_id,
            cart_snapshot=items,
            total_amount=total,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            used=False,
            approved=False
        )

        db.add(confirmation)
        db.commit()

        return json.dumps({
            "confirmation_id": confirmation_id,
            "items": items,
            "total_amount": total,
            "currency": "INR",
            "expires_in_minutes": 10,
            "message": "Please review the order and explicitly confirm before placing it."
        })

    except Exception as e:
        db.rollback()
        return json.dumps({"error": str(e)})

    finally:
        db.close()

@mcp.tool()
def approve_order(confirmation_id: str) -> str:
    """
    Approve a genuine, pending order confirmation
    belonging to the authenticated user.
    """

    user_id = get_authenticated_user()
    db = SessionLocal()

    try:
        confirmation = db.query(OrderConfirmation).filter(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user_id
        ).first()

        if confirmation is None:
            return json.dumps({
                "error": "Invalid confirmation ID"
            })

        if confirmation.used:
            return json.dumps({
                "error": "Confirmation ID has already been used"
            })

        if confirmation.approved:
            return json.dumps({
                "error": "Confirmation has already been approved"
            })

        expiry = confirmation.expires_at

        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) > expiry:
            return json.dumps({
                "error": "Confirmation has expired. Please preview again."
            })

        # Verify that the cart still matches the preview.
        cart_items = db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).all()

        current_snapshot = []

        for item in cart_items:
            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if dish is None:
                return json.dumps({
                    "error": "A dish in your cart is unavailable"
                })

            current_snapshot.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.quantity * item.unit_price
            })

        saved_snapshot = sorted(
            confirmation.cart_snapshot,
            key=lambda x: x["dish_id"]
        )

        current_snapshot = sorted(
            current_snapshot,
            key=lambda x: x["dish_id"]
        )

        if saved_snapshot != current_snapshot:
            return json.dumps({
                "error": "Cart has changed. Please preview your order again."
            })

        confirmation.approved = True
        db.commit()

        return json.dumps({
            "message": "Order confirmation approved successfully",
            "confirmation_id": confirmation.id,
            "approved": True
        })

    except Exception as e:
        db.rollback()
        return json.dumps({
            "error": str(e)
        })

    finally:
        db.close()

@mcp.tool()
def place_order(confirmation_id: str) -> str:
    """
    Place an order using a valid confirmation ID.
    The confirmation must belong to the authenticated user,
    be unused, unexpired, and match the current cart.
    """

    user_id = get_authenticated_user()
    db = SessionLocal()

    try:
        # Find the confirmation
        confirmation = db.query(OrderConfirmation).filter(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user_id
        ).first()

        if confirmation is None:
            return json.dumps({
                "error": "Invalid confirmation ID"
            })

        if confirmation.used:
            return json.dumps({
                "error": "Confirmation ID has already been used"
            })

        if not confirmation.approved:
            return json.dumps({
                "error": "Order not approved. Please explicitly confirm first."
            })

        # Check expiry
        expiry = confirmation.expires_at

        # SQLite may return a naive datetime.
        # Treat it as UTC.
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) > expiry:
            return json.dumps({
                "error": "Confirmation ID has expired. Please preview your order again."
            })

        # Retrieve current user and cart
        user = db.query(User).filter(
            User.id == user_id
        ).first()

        cart_items = db.query(CartItem).filter(
            CartItem.user_id == user_id
        ).all()

        if not cart_items:
            return json.dumps({
                "error": "Your cart is empty"
            })

        # Rebuild current cart snapshot
        current_snapshot = []
        total = 0

        for item in cart_items:
            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if dish is None:
                return json.dumps({
                    "error": f"Dish {item.dish_id} is unavailable"
                })

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            if restaurant is None or not restaurant.is_open:
                return json.dumps({
                    "error": f"Restaurant for {dish.name} is closed or unavailable"
                })

            subtotal = item.quantity * item.unit_price
            total += subtotal

            current_snapshot.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": subtotal
            })

        # Compare snapshots independent of item ordering
        saved_snapshot = sorted(
            confirmation.cart_snapshot,
            key=lambda x: x["dish_id"]
        )

        current_snapshot_sorted = sorted(
            current_snapshot,
            key=lambda x: x["dish_id"]
        )

        if saved_snapshot != current_snapshot_sorted:
            return json.dumps({
                "error": "Cart has changed since preview. Please preview again."
            })

        # Check budget again
        if total > user.budget:
            return json.dumps({
                "error": "Order exceeds your budget"
            })

        # Create order
        order_id = str(uuid.uuid4())

        order = Order(
            id=order_id,
            user_id=user_id,
            total_amount=total,
            status="PLACED",
            delivery_city=user.city
        )

        db.add(order)

        # Create order items
        for item in cart_items:
            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            order_item = OrderItem(
                id=str(uuid.uuid4()),
                order_id=order_id,
                dish_id=dish.id,
                dish_name=dish.name,
                quantity=item.quantity,
                unit_price=item.unit_price
            )

            db.add(order_item)

        # Mark confirmation as used
        confirmation.used = True

        # Empty the user's cart
        for item in cart_items:
            db.delete(item)

        db.commit()

        return json.dumps({
            "message": "Order placed successfully",
            "order_id": order_id,
            "status": "PLACED",
            "total_amount": total,
            "currency": "INR"
        })

    except Exception as e:
        db.rollback()
        return json.dumps({
            "error": str(e)
        })

    finally:
        db.close()

@mcp.tool()
def list_orders(limit: int = 5) -> str:
    """
    List recent orders belonging to the authenticated user.
    """
    user_id = get_authenticated_user()
    db = SessionLocal()

    try:
        limit = max(1, min(int(limit), 10))

        orders = db.query(Order).filter(
            Order.user_id == user_id
        ).order_by(
            Order.created_at.desc()
        ).limit(limit).all()

        result = []

        for order in orders:
            result.append({
                "order_id": order.id,
                "status": order.status,
                "total_amount": order.total_amount,
                "delivery_city": order.delivery_city,
                "created_at": order.created_at
            })

        return json.dumps({"orders": result})

    except Exception as e:
        return json.dumps({"error": str(e)})

    finally:
        db.close()


@mcp.tool()
def track_order(order_id: str) -> str:
    """
    Track an order belonging to the authenticated user.
    """

    user_id = get_authenticated_user()
    db = SessionLocal()

    try:
        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user_id
        ).first()

        if order is None:
            return json.dumps({
                "error": "Order not found"
            })

        order_items = db.query(OrderItem).filter(
            OrderItem.order_id == order_id
        ).all()

        items = []

        for item in order_items:
            items.append({
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.quantity * item.unit_price
            })

        return json.dumps({
            "order_id": order.id,
            "status": order.status,
            "total_amount": order.total_amount,
            "currency": "INR",
            "delivery_city": order.delivery_city,
            "created_at": order.created_at,
            "items": items
        })

    except Exception as e:
        return json.dumps({"error": str(e)})

    finally:
        db.close()

@mcp.tool()
def cancel_order(order_id: str) -> str:
    """
    Cancel an order belonging to the authenticated user.
    Cancellation is allowed only before OUT_FOR_DELIVERY.
    """

    user_id = get_authenticated_user()
    db = SessionLocal()

    try:
        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user_id
        ).first()

        if order is None:
            return json.dumps({
                "error": "Order not found"
            })

        cancellable_statuses = [
            "PLACED",
            "ACCEPTED",
            "PREPARING"
        ]

        if order.status not in cancellable_statuses:
            return json.dumps({
                "error": f"Order cannot be cancelled in {order.status} status"
            })

        previous_status = order.status

        order.status = "CANCELLED"
        db.commit()

        return json.dumps({
            "message": "Order cancelled successfully",
            "order_id": order.id,
            "previous_status": previous_status,
            "status": "CANCELLED"
        })

    except Exception as e:
        db.rollback()
        return json.dumps({
            "error": str(e)
        })

    finally:
        db.close()

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
