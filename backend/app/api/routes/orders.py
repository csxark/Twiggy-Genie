from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.session import get_db
from app.models import Cart, Order, OrderItem, OrderStatusEvent, User
from app.repositories.commerce import find_cart, find_order_for_user, list_orders_for_user
from app.schemas import OrderCreateIn
from app.services.commerce import advance_order, cart_summary, serialize_order
from app.services.confirmation import ConfirmationError, place_confirmed_order

router = APIRouter(tags=["orders"])


@router.get("/orders/preview")
def preview_order(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart_summary(db, user)


@router.post("/orders", status_code=201)
def place_order(payload: OrderCreateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        order, _eta = place_confirmed_order(db, user, payload.confirmation_id, explicit_user_approval=False, additional_high_value_approval=False)
        db.commit()
        db.refresh(order)
        return serialize_order(order)
    except ConfirmationError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, detail={"code": exc.code, "message": exc.message, "details": exc.details}) from None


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
