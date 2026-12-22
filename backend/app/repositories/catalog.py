from sqlalchemy.orm import Session

from app.models import Restaurant


def find_restaurant(db: Session, restaurant_id: str) -> Restaurant | None:
    return db.get(Restaurant, restaurant_id)
