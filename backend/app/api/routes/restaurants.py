from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.session import get_db
from app.models import Dish, Restaurant, User
from app.repositories.catalog import find_restaurant
from app.services.commerce import CommerceError, delivery_eta, validate_allergens, validate_diet
from app.schemas import CITIES
from fastapi import HTTPException

router = APIRouter(tags=["restaurants"])


@router.get("/restaurants")
def list_restaurants(city: str | None = None, cuisine: str | None = None, min_rating: float | None = Query(default=None, ge=0, le=5), is_open: bool | None = None, budget: Decimal | None = Query(default=None, gt=0), vegetarian: bool = False, max_eta: int | None = Query(default=None, gt=0), sort: str = "rating", limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0), user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = user.profile
    city = city or profile.city
    if city not in CITIES:
        raise HTTPException(422, detail={"code": "INVALID_CITY", "message": "Unsupported city."})
    query = select(Restaurant).where(Restaurant.city == city)
    if cuisine:
        query = query.where(func.lower(Restaurant.cuisine).contains(cuisine.lower()))
    if min_rating is not None:
        query = query.where(Restaurant.rating >= min_rating)
    if is_open is not None:
        query = query.where(Restaurant.is_open.is_(is_open))
    if budget is not None:
        query = query.where(exists(select(Dish.id).where(Dish.restaurant_id == Restaurant.id, Dish.price <= budget)))
    if vegetarian:
        query = query.where(exists(select(Dish.id).where(Dish.restaurant_id == Restaurant.id, func.lower(Dish.veg_type).in_(["veg", "vegetarian"]))))
    if sort == "rating":
        query = query.order_by(Restaurant.rating.desc(), Restaurant.id)
    elif sort == "price":
        query = query.order_by(Restaurant.price_band, Restaurant.id)
    elif sort != "eta":
        raise HTTPException(422, detail={"code": "INVALID_SORT", "message": "sort must be rating, price, or eta."})
    rows = db.scalars(query).all()
    results = []
    effective_budget = budget
    if profile.default_budget is not None:
        effective_budget = min(effective_budget, profile.default_budget) if effective_budget is not None else profile.default_budget
    for restaurant in rows:
        dishes = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant.id)).all()
        safe_dishes = []
        for dish in dishes:
            try:
                validate_diet(profile, dish)
                validate_allergens(profile, dish)
            except CommerceError:
                continue
            if effective_budget is not None and dish.price > effective_budget:
                continue
            if vegetarian and dish.veg_type.casefold() not in {"veg", "vegetarian"}:
                continue
            safe_dishes.append(dish)
        if not safe_dishes:
            continue
        min_prep = min(dish.prep_minutes for dish in safe_dishes)
        eta = delivery_eta(restaurant, profile, min_prep or 0) if min_prep is not None else None
        if max_eta is not None and (eta is None or eta["eta_minutes"] > max_eta):
            continue
        results.append({"id": restaurant.id, "name": restaurant.name, "city": restaurant.city, "cuisine": restaurant.cuisine, "description": restaurant.description, "rating": restaurant.rating, "is_open": restaurant.is_open, "price_band": restaurant.price_band, "eta_minutes": eta["eta_minutes"] if eta else None, "prep_minutes": eta["prep_minutes"] if eta else None, "travel_minutes": eta["travel_minutes"] if eta else None, "location_basis": eta["location_basis"] if eta else None})
    if sort == "eta":
        results.sort(key=lambda row: row["eta_minutes"] if row["eta_minutes"] is not None else 10**9)
    return {"items": results[offset:offset + limit], "limit": limit, "offset": offset, "total": len(results)}


@router.get("/restaurants/{restaurant_id}/menu")
def restaurant_menu(restaurant_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    restaurant = find_restaurant(db, restaurant_id)
    if restaurant is None:
        raise HTTPException(404, detail={"code": "RESTAURANT_NOT_FOUND", "message": "Restaurant was not found."})
    all_dishes = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)).all()
    dishes = []
    for dish in all_dishes:
        try:
            validate_diet(user.profile, dish)
            validate_allergens(user.profile, dish)
        except CommerceError:
            continue
        if user.profile.default_budget is not None and dish.price > user.profile.default_budget:
            continue
        dishes.append(dish)
    min_prep = min((d.prep_minutes for d in dishes), default=0)
    eta = delivery_eta(restaurant, user.profile, min_prep)
    return {"restaurant": {"id": restaurant.id, "name": restaurant.name, "city": restaurant.city, "cuisine": restaurant.cuisine, "description": restaurant.description, "rating": restaurant.rating, "is_open": restaurant.is_open, "price_band": restaurant.price_band, **eta}, "dishes": [{"id": d.id, "restaurant_id": d.restaurant_id, "name": d.name, "veg_type": d.veg_type, "jain_friendly": d.jain_friendly, "spice_level": d.spice_level, "allergens": d.allergens or [], "price": d.price, "prep_minutes": d.prep_minutes, "rating": d.rating} for d in dishes]}
