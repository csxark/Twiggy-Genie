"""Persisted, one-use confirmations for order creation."""
from datetime import timedelta
from decimal import Decimal
import hashlib
import json
import secrets

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Cart, Order, OrderConfirmation, OrderItem, OrderStatusEvent, User, utcnow
from app.repositories.commerce import find_cart
from app.services.commerce import CommerceError, cart_summary, profile_for, validate_allergens, validate_diet

HIGH_VALUE_THRESHOLD = Decimal("2000.00")


def requires_additional_approval(total: Decimal) -> bool:
    return Decimal(str(total)) > HIGH_VALUE_THRESHOLD


class ConfirmationError(CommerceError):
    pass


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _snapshot(cart: Cart, summary: dict, delivery_address: str, special_instructions: str | None) -> str:
    items = sorted(
        (
            {"dish_id": item.dish_id, "quantity": item.quantity, "unit_price": str(item.dish.price), "subtotal": str(item.dish.price * item.quantity)}
            for item in cart.items
        ),
        key=lambda item: item["dish_id"],
    )
    payload = {
        "cart_id": cart.id,
        "restaurant_id": cart.items[0].dish.restaurant_id,
        "items": items,
        "item_subtotal": str(summary["item_subtotal"]),
        "delivery_fee": str(summary["delivery_fee"]),
        "total": str(summary["total"]),
        "eta": summary["eta"],
        "delivery_address": delivery_address,
        "special_instructions": special_instructions,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return _hash(encoded)


def _validate_cart(db: Session, user: User, cart: Cart) -> tuple[dict, object]:
    if not cart.items:
        raise ConfirmationError("CART_EMPTY", "Add a dish before previewing an order.", 409)
    restaurant = cart.items[0].dish.restaurant
    if not restaurant.is_open:
        raise ConfirmationError("RESTAURANT_CLOSED", "Restaurant is no longer accepting orders.", 409)
    profile = profile_for(db, user)
    for item in cart.items:
        validate_diet(profile, item.dish)
        validate_allergens(profile, item.dish)
    summary = cart_summary(db, user)
    if profile.default_budget is not None and summary["total"] > profile.default_budget:
        raise ConfirmationError("BUDGET_EXCEEDED", "Order total exceeds the user's saved budget.", 422, {"budget": str(profile.default_budget), "total": str(summary["total"])})
    return summary, profile


def create_order_preview(
    db: Session,
    user: User,
    delivery_address: str | None,
    special_instructions: str | None,
) -> dict:
    cart = find_cart(db, user.id, with_items=True, for_update=True)
    if cart is None or not cart.items:
        raise ConfirmationError("CART_EMPTY", "Add a dish before previewing an order.", 409)
    summary, profile = _validate_cart(db, user, cart)
    resolved_address = (delivery_address or profile.delivery_address or "").strip()
    if not resolved_address:
        raise ConfirmationError("DELIVERY_ADDRESS_REQUIRED", "Provide a delivery address or save one to your profile.", 422)
    if len(resolved_address) > 1000:
        raise ConfirmationError("INVALID_DELIVERY_ADDRESS", "Delivery address must be at most 1000 characters.", 422)
    if special_instructions is not None:
        special_instructions = special_instructions.strip()[:1000] or None
    now = utcnow()
    db.execute(
        update(OrderConfirmation)
        .where(OrderConfirmation.user_id == user.id, OrderConfirmation.cart_id == cart.id, OrderConfirmation.consumed_at.is_(None), OrderConfirmation.invalidated_at.is_(None))
        .values(invalidated_at=now)
    )
    raw_confirmation_id = secrets.token_urlsafe(32)
    expires_at = now + timedelta(minutes=settings.confirmation_ttl_minutes)
    confirmation = OrderConfirmation(
        token_hash=_hash(raw_confirmation_id),
        user_id=user.id,
        cart_id=cart.id,
        snapshot_hash=_snapshot(cart, summary, resolved_address, special_instructions),
        total=summary["total"],
        delivery_address=resolved_address,
        special_instructions=special_instructions,
        created_at=now,
        expires_at=expires_at,
    )
    db.add(confirmation)
    db.flush()
    return {
        "confirmation_id": raw_confirmation_id,
        "cart_id": cart.id,
        "items": summary["items"],
        "restaurant": summary["restaurant"],
        "item_subtotal": summary["item_subtotal"],
        "delivery_fee": summary["delivery_fee"],
        "total": summary["total"],
        "delivery_address": resolved_address,
        "special_instructions": special_instructions,
        "eta": summary["eta"],
        "expires_at": expires_at,
        "requires_additional_approval": requires_additional_approval(summary["total"]),
    }


def confirmation_for_approval(db: Session, user: User, confirmation_id: str) -> dict:
    confirmation = db.scalar(select(OrderConfirmation).where(OrderConfirmation.token_hash == _hash(confirmation_id), OrderConfirmation.user_id == user.id))
    if confirmation is None:
        raise ConfirmationError("CONFIRMATION_NOT_FOUND", "Order confirmation was not found.", 404)
    _validate_state(confirmation)
    cart = find_cart(db, user.id, with_items=True)
    if cart is None or cart.id != confirmation.cart_id:
        raise ConfirmationError("CONFIRMATION_CART_CHANGED", "Cart no longer matches this preview.", 409)
    summary, _ = _validate_cart(db, user, cart)
    if _snapshot(cart, summary, confirmation.delivery_address, confirmation.special_instructions) != confirmation.snapshot_hash:
        raise ConfirmationError("CONFIRMATION_CART_CHANGED", "Cart or pricing changed after this preview.", 409)
    return {"total": confirmation.total, "delivery_address": confirmation.delivery_address, "expires_at": confirmation.expires_at, "requires_additional_approval": requires_additional_approval(confirmation.total)}


def _validate_state(confirmation: OrderConfirmation) -> None:
    if confirmation.invalidated_at is not None:
        raise ConfirmationError("CONFIRMATION_CART_CHANGED", "This confirmation has been invalidated.", 409)
    if confirmation.consumed_at is not None:
        raise ConfirmationError("CONFIRMATION_ALREADY_USED", "This confirmation has already been used.", 409)
    expires_at = confirmation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=utcnow().tzinfo)
    if expires_at <= utcnow():
        raise ConfirmationError("CONFIRMATION_EXPIRED", "This confirmation has expired. Preview the order again.", 410)


def place_confirmed_order(
    db: Session,
    user: User,
    confirmation_id: str,
    *,
    explicit_user_approval: bool,
    additional_high_value_approval: bool,
) -> tuple[Order, dict]:
    confirmation = db.scalar(
        select(OrderConfirmation)
        .where(OrderConfirmation.token_hash == _hash(confirmation_id), OrderConfirmation.user_id == user.id)
        .with_for_update()
    )
    if confirmation is None:
        raise ConfirmationError("CONFIRMATION_NOT_FOUND", "Order confirmation was not found.", 404)
    _validate_state(confirmation)
    if not explicit_user_approval:
        raise ConfirmationError("CONFIRMATION_REQUIRED", "Explicit user approval through the MCP confirmation flow is required.", 409)

    cart = find_cart(db, user.id, with_items=True, for_update=True)
    if cart is None or cart.id != confirmation.cart_id:
        raise ConfirmationError("CONFIRMATION_CART_CHANGED", "Cart no longer matches this preview.", 409)
    summary, _profile = _validate_cart(db, user, cart)
    if _snapshot(cart, summary, confirmation.delivery_address, confirmation.special_instructions) != confirmation.snapshot_hash or summary["total"] != confirmation.total:
        raise ConfirmationError("CONFIRMATION_CART_CHANGED", "Cart contents or pricing changed after this preview.", 409)
    if requires_additional_approval(summary["total"]) and not additional_high_value_approval:
        raise ConfirmationError("ADDITIONAL_APPROVAL_REQUIRED", "Orders above ₹2,000 require a second explicit user approval.", 409)

    now = utcnow()
    confirmation.approved_at = now
    if requires_additional_approval(summary["total"]):
        confirmation.high_value_approved_at = now
    consumed = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation.id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.consumed_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
            OrderConfirmation.expires_at > now,
        )
        .values(consumed_at=now)
        .execution_options(synchronize_session=False)
    )
    if consumed.rowcount != 1:
        raise ConfirmationError("CONFIRMATION_ALREADY_USED", "This confirmation was already consumed by another request.", 409)
    confirmation.consumed_at = now

    restaurant = cart.items[0].dish.restaurant
    eta = summary["eta"]
    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        status="PLACED",
        item_subtotal=summary["item_subtotal"],
        delivery_fee=summary["delivery_fee"],
        total=summary["total"],
        delivery_address=confirmation.delivery_address,
        special_instructions=confirmation.special_instructions,
        eta_minutes=eta["eta_minutes"],
        prep_minutes=eta["prep_minutes"],
        travel_minutes=eta["travel_minutes"],
    )
    for item in cart.items:
        order.items.append(OrderItem(dish_id=item.dish_id, dish_name=item.dish.name, unit_price=item.dish.price, quantity=item.quantity, subtotal=item.dish.price * item.quantity))
    order.events.append(OrderStatusEvent(status="PLACED", details="Order placed after confirmed preview"))
    db.add(order)
    cart.items.clear()
    db.flush()
    return order, eta
