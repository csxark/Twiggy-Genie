import math
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models import Cart, CartItem, Dish, Order, OrderConfirmation, OrderItem, OrderStatusEvent, Restaurant, User, UserProfile, utcnow
from app.repositories.commerce import find_cart
from app.repositories.users import find_profile

CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946), "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090), "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707), "Pune": (18.5204, 73.8567),
}
VEG_TYPES = {"veg": "veg", "vegetarian": "veg", "egg": "egg", "eggetarian": "egg", "nonveg": "nonveg", "non-veg": "nonveg"}


class CommerceError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400, details: dict | None = None):
        self.code, self.message, self.status_code, self.details = code, message, status_code, details or {}


def normalize_names(values: list[str]) -> set[str]:
    return {value.strip().casefold() for value in values if value and value.strip()}


def validate_diet(profile: UserProfile, dish: Dish) -> None:
    kind = VEG_TYPES.get(dish.veg_type.casefold(), dish.veg_type.casefold())
    allowed = {"veg": {"veg"}, "jain": {"veg"}, "eggetarian": {"veg", "egg"}, "nonveg": {"veg", "egg", "nonveg"}}
    if kind not in allowed[profile.diet] or (profile.diet == "jain" and not dish.jain_friendly):
        raise CommerceError("DIETARY_RESTRICTION", "Dish does not match the user's dietary preference.", 422, {"dish_id": dish.id, "diet": profile.diet})


def validate_allergens(profile: UserProfile, dish: Dish) -> None:
    conflicts = sorted(normalize_names(profile.allergens or []) & normalize_names(dish.allergens or []))
    if conflicts:
        raise CommerceError("ALLERGEN_CONFLICT", "Dish contains an allergen in the user's profile.", 422, {"dish_id": dish.id, "allergens": conflicts})


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def delivery_eta(restaurant: Restaurant, profile: UserProfile, prep_minutes: int) -> dict:
    if profile.delivery_lat is not None and profile.delivery_lng is not None:
        lat, lng, basis = profile.delivery_lat, profile.delivery_lng, "saved_coordinates"
    else:
        lat, lng = CITY_CENTERS[profile.city]
        basis = "city_center_fallback"
    distance = haversine_km(restaurant.lat, restaurant.lng, lat, lng)
    speed = max(settings.travel_speed_kmh, 1)
    travel = math.ceil(distance / speed * 60)
    return {"eta_minutes": prep_minutes + travel, "prep_minutes": prep_minutes, "travel_minutes": travel, "distance_km": round(distance, 2), "location_basis": basis}


def profile_for(db: Session, user: User) -> UserProfile:
    profile = find_profile(db, user.id)
    if profile is None:
        raise CommerceError("PROFILE_NOT_FOUND", "User profile was not found.", 404)
    return profile


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = find_cart(db, user.id, with_items=True)
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def cart_summary(db: Session, user: User) -> dict:
    cart = get_or_create_cart(db, user)
    profile = profile_for(db, user)
    rows = []
    subtotal = Decimal("0.00")
    max_prep = 0
    restaurant = None
    for item in cart.items:
        dish = item.dish
        subtotal += dish.price * item.quantity
        max_prep = max(max_prep, dish.prep_minutes)
        restaurant = dish.restaurant
        rows.append({"id": item.id, "dish_id": dish.id, "name": dish.name, "quantity": item.quantity, "unit_price": dish.price, "subtotal": dish.price * item.quantity})
    fee = Decimal(settings.delivery_fee).quantize(Decimal("0.01")) if rows else Decimal("0.00")
    eta = delivery_eta(restaurant, profile, max_prep) if restaurant else None
    return {"id": cart.id, "restaurant": ({"id": restaurant.id, "name": restaurant.name, "is_open": restaurant.is_open} if restaurant else None), "items": rows, "item_subtotal": subtotal, "delivery_fee": fee, "total": subtotal + fee, "eta": eta}


def invalidate_confirmations_for_cart(db: Session, user_id: int, cart_id: int) -> None:
    db.execute(
        update(OrderConfirmation)
        .where(OrderConfirmation.user_id == user_id, OrderConfirmation.cart_id == cart_id, OrderConfirmation.consumed_at.is_(None), OrderConfirmation.invalidated_at.is_(None))
        .values(invalidated_at=utcnow())
    )


def add_cart_item(db: Session, user: User, dish_id: str, quantity: int) -> dict:
    dish = db.scalar(select(Dish).where(Dish.id == dish_id).options(joinedload(Dish.restaurant)))
    if dish is None:
        raise CommerceError("DISH_NOT_FOUND", "Dish was not found.", 404)
    if not dish.restaurant.is_open:
        raise CommerceError("RESTAURANT_CLOSED", "Restaurant is closed.", 409)
    profile = profile_for(db, user)
    validate_diet(profile, dish)
    validate_allergens(profile, dish)
    cart = get_or_create_cart(db, user)
    if cart.items and any(item.dish.restaurant_id != dish.restaurant_id for item in cart.items):
        raise CommerceError("MIXED_RESTAURANTS", "A cart can contain dishes from one restaurant only.", 409)
    item = next((row for row in cart.items if row.dish_id == dish_id), None)
    if item:
        if item.quantity + quantity > 99:
            raise CommerceError("INVALID_QUANTITY", "A dish quantity cannot exceed 99.", 422, {"maximum": 99})
        item.quantity += quantity
    else:
        cart.items.append(CartItem(dish_id=dish.id, quantity=quantity, dish=dish))
    invalidate_confirmations_for_cart(db, user.id, cart.id)
    db.flush()
    return cart_summary(db, user)


ORDER_STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def advance_order(db: Session, order: Order) -> Order:
    if order.status in {"CANCELLED", "DELIVERED"}:
        return order
    created_at = order.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=utcnow().tzinfo)
    elapsed = max(0, int((utcnow() - created_at).total_seconds()))
    target_index = min(len(ORDER_STAGES) - 1, elapsed // 60)
    current_index = ORDER_STAGES.index(order.status) if order.status in ORDER_STAGES else 0
    for idx in range(current_index + 1, target_index + 1):
        order.status = ORDER_STAGES[idx]
        order.events.append(OrderStatusEvent(status=order.status, details="Deterministic time-based status simulator"))
    return order


def serialize_order(order: Order) -> dict:
    return {"id": order.id, "status": order.status, "restaurant_id": order.restaurant_id, "item_subtotal": order.item_subtotal, "delivery_fee": order.delivery_fee, "total": order.total, "delivery_address": order.delivery_address, "special_instructions": order.special_instructions, "eta_minutes": order.eta_minutes, "prep_minutes": order.prep_minutes, "travel_minutes": order.travel_minutes, "created_at": order.created_at, "items": [{"dish_id": i.dish_id, "name": i.dish_name, "unit_price": i.unit_price, "quantity": i.quantity, "subtotal": i.subtotal} for i in order.items], "events": [{"status": e.status, "created_at": e.created_at} for e in order.events]}
