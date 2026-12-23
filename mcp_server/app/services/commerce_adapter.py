"""MCP-facing adapters over the shared Twiggy commerce models and services."""
from decimal import Decimal
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Dish, Order, OrderStatusEvent, Restaurant, User
from app.repositories.commerce import find_order_for_user
from app.services.commerce import (
    CommerceError,
    add_cart_item,
    advance_order,
    cart_summary,
    delivery_eta,
    profile_for,
    serialize_order,
    validate_allergens,
    validate_diet,
)
from app.services.confirmation import create_order_preview, place_confirmed_order

from mcp_server.app.auth import ToolFailure
from mcp_server.app.schemas.restaurant import MatchingDish, RestaurantMatch


def _recommendation_reasons(profile, restaurant, eligible, effective_budget, cuisine, search_query, spice_only):
    reasons = []
    reasons.append({"code": "DIET_MATCH", "label": f"Verified {profile.diet}-compatible dishes", "verified": True})
    if profile.allergens:
        reasons.append({"code": "ALLERGEN_MATCH", "label": "Eligible dishes pass your saved allergen restrictions", "verified": True})
    if effective_budget is not None:
        reasons.append({"code": "BUDGET_MATCH", "label": f"Eligible dishes start within your ₹{effective_budget:g} budget", "verified": True})
    if cuisine:
        reasons.append({"code": "CUISINE_MATCH", "label": f"Matches {cuisine} cuisine", "verified": True})
    elif search_query:
        reasons.append({"code": "SEARCH_MATCH", "label": "Matches your requested dish or category", "verified": True})
    if spice_only:
        reasons.append({"code": "SPICE_MATCH", "label": "Includes dishes matching the spice preference", "verified": True})
    if restaurant.rating:
        reasons.append({"code": "RATING", "label": f"Rated {restaurant.rating:.1f}/5", "verified": True})
    eta = delivery_eta(restaurant, profile, min(dish.prep_minutes for dish in eligible))
    if eta["eta_minutes"] < 30:
        reasons.append({"code": "ETA_MATCH", "label": f"Estimated delivery in about {eta['eta_minutes']} minutes", "verified": True})
    return reasons


def _recommendation_score(profile, restaurant, eligible, effective_budget, eta, cuisine):
    score = 30.0
    score += 25.0 if profile.allergens else 20.0
    if effective_budget is not None and min(dish.price for dish in eligible) <= effective_budget:
        score += 20.0
    if cuisine and cuisine.casefold() in restaurant.cuisine.casefold():
        score += 10.0
    score += min(float(restaurant.rating or 0), 5.0) * 2.0
    if eta["eta_minutes"] <= 30:
        score += 5.0
    return round(score, 1)


def _safe_for_profile(profile, dish: Dish) -> bool:
    try:
        validate_diet(profile, dish)
        validate_allergens(profile, dish)
        return True
    except CommerceError:
        return False


def search_restaurants(
    db: Session,
    user: User,
    *,
    city: str | None,
    cuisine: str | None,
    min_rating: float | None,
    max_budget: Decimal | None,
    max_eta_minutes: int | None,
    vegetarian_only: bool,
    search_query: str | None,
    sort_by: str,
    page: int,
    page_size: int,
) -> dict:
    profile = profile_for(db, user)
    effective_budget = max_budget
    if profile.default_budget is not None:
        effective_budget = min(effective_budget, profile.default_budget) if effective_budget is not None else profile.default_budget
    selected_city = city or profile.city
    query = select(Restaurant).where(Restaurant.city == selected_city, Restaurant.is_open.is_(True))
    if cuisine:
        query = query.where(func.lower(Restaurant.cuisine).contains(cuisine.casefold()))
    if min_rating is not None:
        query = query.where(Restaurant.rating >= min_rating)
    if search_query:
        term = f"%{search_query.casefold()}%"
        query = query.where(func.lower(Restaurant.name).like(term) | func.lower(Restaurant.cuisine).like(term))
    restaurants = db.scalars(query.order_by(Restaurant.id)).all()
    matches: list[RestaurantMatch] = []
    normalized_query = (search_query or "").casefold()
    spicy_only = "spicy" in normalized_query
    generic_terms = {"spicy", "food", "meal", "meals", "dish", "dishes", "find", "show", "under", "without", "peanuts", "vegetarian", "veg", "jain"}
    meaningful_terms = [
        word for word in re.findall(r"[a-z0-9]+", normalized_query)
        if word not in generic_terms
    ]
    meaningful_query = " ".join(meaningful_terms).strip()
    for restaurant in restaurants:
        dishes = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant.id).order_by(Dish.rating.desc(), Dish.id)).all()
        eligible = [
            dish for dish in dishes
            if _safe_for_profile(profile, dish)
            and (not vegetarian_only or dish.veg_type.casefold() in {"veg", "vegetarian"})
            and (effective_budget is None or dish.price <= effective_budget)
            and (not spicy_only or dish.spice_level >= 4)
            and (not meaningful_query or meaningful_query in dish.name.casefold() or meaningful_query in restaurant.name.casefold() or meaningful_query in restaurant.cuisine.casefold())
        ]
        if not eligible:
            continue
        eta = delivery_eta(restaurant, profile, min(dish.prep_minutes for dish in eligible))
        if max_eta_minutes is not None and eta["eta_minutes"] > max_eta_minutes:
            continue
        reasons = _recommendation_reasons(profile, restaurant, eligible, effective_budget, cuisine, search_query if search_query and not spicy_only else None, spicy_only)
        score = _recommendation_score(profile, restaurant, eligible, effective_budget, eta, cuisine)
        matches.append(RestaurantMatch(
            id=restaurant.id,
            name=restaurant.name,
            cuisine=restaurant.cuisine,
            rating=restaurant.rating,
            city=restaurant.city,
            is_open=restaurant.is_open,
            eta_minutes=eta["eta_minutes"],
            price_from=min(dish.price for dish in eligible),
            matching_dishes=[MatchingDish(
                id=d.id,
                name=d.name,
                price=d.price,
                veg_type=d.veg_type,
                jain_friendly=d.jain_friendly,
                allergens=d.allergens or [],
                prep_minutes=d.prep_minutes,
                spice_level=d.spice_level,
                allergens_known=d.allergens_known,
            ) for d in eligible[:5]],
            recommendation_reasons=reasons,
            eligible_dish_count=len(eligible),
            score=score,
        ))
    if sort_by == "rating":
        matches.sort(key=lambda result: (-result.rating, result.id))
    elif sort_by == "price":
        matches.sort(key=lambda result: (result.price_from, result.id))
    else:
        matches.sort(key=lambda result: (result.eta_minutes, result.id))
    total = len(matches)
    start = (page - 1) * page_size
    alternatives = None
    if not matches:
        alternatives_payload = {
            "has_results": False,
            "reason_code": "NO_ELIGIBLE_RESULTS",
            "explanation": "No verified eligible dishes were found for the selected city and restrictions.",
            "protected_constraints": ["diet", "allergens", "city"],
            "alternatives": [],
        }
        if effective_budget is not None:
            alternatives_payload["reason_code"] = "BUDGET_TOO_LOW"
            alternatives_payload["explanation"] = "No verified eligible dishes were found within the requested budget."
            for amount in (effective_budget + 50, effective_budget + 100):
                alternatives_payload["alternatives"].append({
                    "id": f"budget_{int(amount)}",
                    "label": f"Try a ₹{int(amount)} search budget",
                    "type": "TEMPORARY_BUDGET",
                    "proposed_value": int(amount),
                })
        alternatives = alternatives_payload
    return {"restaurants": matches[start:start + page_size], "total": total, "page": page, "page_size": page_size, "alternatives": alternatives}


def get_menu(db: Session, user: User, restaurant_id: str, *, veg_only: bool, max_price: Decimal | None, max_spice_level: int | None) -> dict:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise ToolFailure("RESTAURANT_NOT_FOUND", "Restaurant was not found.")
    profile = profile_for(db, user)
    effective_max = max_price
    if profile.default_budget is not None:
        effective_max = min(effective_max, profile.default_budget) if effective_max is not None else profile.default_budget
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)).all()
    results = [
        {"id": dish.id, "restaurant_id": dish.restaurant_id, "name": dish.name, "price": dish.price, "veg_type": dish.veg_type,
         "jain_friendly": dish.jain_friendly, "spice_level": dish.spice_level, "allergens": dish.allergens or [],
         "prep_minutes": dish.prep_minutes, "rating": dish.rating, "allergens_known": dish.allergens_known}
        for dish in dishes
        if _safe_for_profile(profile, dish)
        and (not veg_only or dish.veg_type.casefold() in {"veg", "vegetarian"})
        and (effective_max is None or dish.price <= effective_max)
        and (max_spice_level is None or dish.spice_level <= max_spice_level)
    ]
    return {"restaurant": {"id": restaurant.id, "name": restaurant.name, "city": restaurant.city, "cuisine": restaurant.cuisine, "description": restaurant.description, "is_open": restaurant.is_open, "rating": restaurant.rating, "price_band": restaurant.price_band}, "dishes": results}


def add_to_cart(db: Session, user: User, restaurant_id: str, items: list[dict]) -> dict:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise ToolFailure("RESTAURANT_NOT_FOUND", "Restaurant was not found.")
    if not restaurant.is_open:
        raise ToolFailure("RESTAURANT_CLOSED", "Restaurant is closed and cannot accept orders.")
    for request_item in items:
        dish = db.get(Dish, request_item["dish_id"])
        if dish is None:
            raise ToolFailure("DISH_NOT_FOUND", f"Dish {request_item['dish_id']} was not found.")
        if dish.restaurant_id != restaurant_id:
            raise ToolFailure("DISH_RESTAURANT_MISMATCH", "Every dish must belong to the specified restaurant.", {"dish_id": dish.id})
        if request_item["quantity"] < 1 or request_item["quantity"] > 99:
            raise ToolFailure("INVALID_QUANTITY", "Quantity must be between 1 and 99.", {"dish_id": dish.id})
        add_cart_item(db, user, dish.id, request_item["quantity"])
    result = cart_summary(db, user)
    profile = profile_for(db, user)
    if profile.default_budget is not None and result["total"] > profile.default_budget:
        raise ToolFailure("BUDGET_EXCEEDED", "Cart total exceeds the user's saved budget.", {"budget": str(profile.default_budget), "total": str(result["total"])})
    return result


def view_cart(db: Session, user: User) -> dict:
    return cart_summary(db, user)


def preview_order(db: Session, user: User, delivery_address: str | None, special_instructions: str | None) -> dict:
    return create_order_preview(db, user, delivery_address, special_instructions)


def place_order(db: Session, user: User, confirmation_id: str, *, approved: bool, additional_approval: bool) -> tuple[Order, dict]:
    return place_confirmed_order(db, user, confirmation_id, explicit_user_approval=approved, additional_high_value_approval=additional_approval)


def track_order(db: Session, user: User, order_id: int) -> dict:
    order = find_order_for_user(db, user.id, order_id)
    if order is None:
        raise ToolFailure("ORDER_NOT_FOUND", "Order was not found for this user.")
    advance_order(db, order)
    db.flush()
    payload = serialize_order(order)
    return {"order_id": payload["id"], "status": payload["status"], "total": payload["total"], "items": payload["items"], "delivery_address": payload["delivery_address"], "eta_minutes": payload["eta_minutes"], "created_at": payload["created_at"], "status_history": payload["events"]}


def cancel_order(db: Session, user: User, order_id: int, reason: str | None) -> dict:
    order = find_order_for_user(db, user.id, order_id)
    if order is None:
        raise ToolFailure("ORDER_NOT_FOUND", "Order was not found for this user.")
    advance_order(db, order)
    if order.status not in {"PLACED", "ACCEPTED"}:
        raise ToolFailure("ORDER_CANNOT_BE_CANCELLED", f"Orders in {order.status} state cannot be cancelled.")
    order.status = "CANCELLED"
    safe_reason = (reason or "User requested cancellation").strip()[:300]
    order.events.append(OrderStatusEvent(status="CANCELLED", details=safe_reason))
    db.flush()
    payload = serialize_order(order)
    return {"order_id": payload["id"], "status": payload["status"], "total": payload["total"], "items": payload["items"], "delivery_address": payload["delivery_address"], "eta_minutes": payload["eta_minutes"], "created_at": payload["created_at"], "status_history": payload["events"]}
