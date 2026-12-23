from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.models import Order, User
from app.services.commerce import add_cart_item
from app.services.confirmation import ConfirmationError, create_order_preview, place_confirmed_order


def test_concurrent_confirmation_replay_creates_at_most_one_order(commerce_db):
    with commerce_db.begin() as db:
        user = db.get(User, 1)
        add_cart_item(db, user, "D0001", 1)
        preview = create_order_preview(db, user, "12 Concurrent Lane", None)
        confirmation_id = preview["confirmation_id"]

    barrier = Barrier(2)

    def attempt():
        barrier.wait(timeout=5)
        db = commerce_db()
        try:
            user = db.get(User, 1)
            order, _ = place_confirmed_order(db, user, confirmation_id, explicit_user_approval=True, additional_high_value_approval=False)
            db.commit()
            return order.id
        except (ConfirmationError, OperationalError):
            db.rollback()
            return None
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _index: attempt(), range(2)))
    assert sum(result is not None for result in results) == 1
    with commerce_db() as db:
        assert db.scalar(select(func.count()).select_from(Order).where(Order.user_id == 1)) == 1
