from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.session import get_db
from app.models import User
from app.repositories.commerce import find_cart, find_cart_item_for_user
from app.schemas import CartItemIn, CartItemPatch
from app.services.commerce import CommerceError, add_cart_item, cart_summary, invalidate_confirmations_for_cart

router = APIRouter(tags=["cart"])


@router.post("/cart/items")
def add_item(payload: CartItemIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        result = add_cart_item(db, user, payload.dish_id, payload.quantity)
        db.commit()
        return result
    except CommerceError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, detail={"code": exc.code, "message": exc.message, "details": exc.details}) from None


@router.get("/cart")
def get_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    result = cart_summary(db, user)
    db.commit()
    return result


@router.patch("/cart/items/{item_id}")
def update_item(item_id: int, payload: CartItemPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = find_cart_item_for_user(db, user.id, item_id)
    if item is None:
        raise HTTPException(404, detail={"code": "CART_ITEM_NOT_FOUND", "message": "Cart item was not found."})
    if not item.dish.restaurant.is_open:
        raise HTTPException(409, detail={"code": "RESTAURANT_CLOSED", "message": "Restaurant is closed."})
    item.quantity = payload.quantity
    invalidate_confirmations_for_cart(db, user.id, item.cart_id)
    # Validate dietary/allergen metadata and the saved total budget before committing the edit.
    cart_summary(db, user)
    db.commit()
    return cart_summary(db, user)


@router.delete("/cart/items/{item_id}")
def delete_item(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = find_cart_item_for_user(db, user.id, item_id)
    if item is None:
        raise HTTPException(404, detail={"code": "CART_ITEM_NOT_FOUND", "message": "Cart item was not found."})
    db.delete(item)
    invalidate_confirmations_for_cart(db, user.id, item.cart_id)
    db.commit()
    return cart_summary(db, user)


@router.delete("/cart")
def clear_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    cart = find_cart(db, user.id)
    if cart:
        invalidate_confirmations_for_cart(db, user.id, cart.id)
        cart.items.clear()
        db.commit()
    return {"id": cart.id if cart else None, "items": [], "item_subtotal": "0.00", "delivery_fee": "0.00", "total": "0.00", "eta": None}
