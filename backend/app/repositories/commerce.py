from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import Cart, CartItem, Order


def find_cart(db: Session, user_id: int, *, with_items: bool = False, for_update: bool = False) -> Cart | None:
    query = select(Cart).where(Cart.user_id == user_id)
    if with_items:
        query = query.options(selectinload(Cart.items).joinedload(CartItem.dish))
    if for_update:
        query = query.with_for_update(of=Cart)
    return db.scalar(query)


def find_cart_item_for_user(db: Session, user_id: int, item_id: int) -> CartItem | None:
    return db.scalar(select(CartItem).join(Cart).where(Cart.user_id == user_id, CartItem.id == item_id))


def find_order_for_user(db: Session, user_id: int, order_id: int) -> Order | None:
    return db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user_id).options(joinedload(Order.items), joinedload(Order.events)))


def list_orders_for_user(db: Session, user_id: int) -> list[Order]:
    return db.scalars(select(Order).where(Order.user_id == user_id).options(joinedload(Order.items), joinedload(Order.events)).order_by(Order.created_at.desc())).unique().all()
