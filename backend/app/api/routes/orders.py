from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.session import get_db
from app.models import Cart, Order, OrderItem, OrderStatusEvent, User
from app.repositories.commerce import find_cart, find_order_for_user, list_orders_for_user
from app.services.commerce import CommerceError, advance_order, cart_summary, profile_for, serialize_order, validate_allergens, validate_diet

router = APIRouter(tags=["orders"])


@router.get("/orders/preview")
def preview_order(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart_summary(db, user)


@router.post("/orders", status_code=201)
def place_order(user: User = Depends(current_user), db: Session = Depends(get_db)):
    cart = find_cart(db, user.id, with_items=True)
    if cart is None or not cart.items:
        raise HTTPException(400, detail={"code": "EMPTY_CART", "message": "Add an item before placing an order."})
    summary = cart_summary(db, user)
    restaurant = cart.items[0].dish.restaurant
    if not restaurant.is_open:
        raise HTTPException(409, detail={"code": "RESTAURANT_CLOSED", "message": "Restaurant is closed."})
    profile = profile_for(db, user)
    try:
        for row in cart.items:
            validate_diet(profile, row.dish)
            validate_allergens(profile, row.dish)
    except CommerceError as exc:
        raise HTTPException(exc.status_code, detail={"code": exc.code, "message": exc.message, "details": exc.details}) from None
    order = Order(user_id=user.id, restaurant_id=restaurant.id, status="PLACED", item_subtotal=summary["item_subtotal"], delivery_fee=summary["delivery_fee"], total=summary["total"])
    for row in cart.items:
        order.items.append(OrderItem(dish_id=row.dish_id, dish_name=row.dish.name, unit_price=row.dish.price, quantity=row.quantity, subtotal=row.dish.price * row.quantity))
    order.events.append(OrderStatusEvent(status="PLACED", details="Order placed"))
    db.add(order)
    cart.items.clear()
    db.commit()
    db.refresh(order)
    return serialize_order(order)


@router.get("/orders")
def list_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    orders = list_orders_for_user(db, user.id)
    for order in orders:
        advance_order(db, order)
    db.commit()
    return {"items": [serialize_order(order) for order in orders]}


@router.get("/orders/{order_id}")
def get_order(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    order = find_order_for_user(db, user.id, order_id)
    if order is None:
        raise HTTPException(404, detail={"code": "ORDER_NOT_FOUND", "message": "Order was not found."})
    advance_order(db, order)
    db.commit()
    return serialize_order(order)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    order = find_order_for_user(db, user.id, order_id)
    if order is None:
        raise HTTPException(404, detail={"code": "ORDER_NOT_FOUND", "message": "Order was not found."})
    advance_order(db, order)
    if order.status not in {"PLACED", "ACCEPTED"}:
        raise HTTPException(409, detail={"code": "ORDER_NOT_CANCELLABLE", "message": f"Orders in {order.status} state cannot be cancelled."})
    order.status = "CANCELLED"
    order.events.append(OrderStatusEvent(status="CANCELLED", details="Cancelled by user"))
    db.commit()
    return serialize_order(order)
