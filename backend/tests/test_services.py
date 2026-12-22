from app.models import Dish, Restaurant, UserProfile
from app.models import Order
from app.services.commerce import delivery_eta, haversine_km, validate_diet
from app.services.commerce import advance_order
from app.models import utcnow
from datetime import timedelta


def test_haversine_and_eta_fallback():
    assert haversine_km(0, 0, 0, 0) == 0
    restaurant = Restaurant(id="R", name="R", city="Bengaluru", cuisine="Indian", description="", lat=12.9716, lng=77.5946, rating=4, open_hours="", is_open=True, price_band=1)
    profile = UserProfile(user_id=1, diet="veg", city="Bengaluru", allergens=[])
    eta = delivery_eta(restaurant, profile, prep_minutes=12)
    assert eta["eta_minutes"] == 12
    assert eta["location_basis"] == "city_center_fallback"
    profile.delivery_lat, profile.delivery_lng = 13.0, 77.6
    assert delivery_eta(restaurant, profile, 12)["location_basis"] == "saved_coordinates"


def test_diet_compatibility():
    veg = Dish(id="x", restaurant_id="x", name="x", veg_type="veg", jain_friendly=True, spice_level=1, allergens=[], price=1, prep_minutes=1, rating=1)
    egg = Dish(id="y", restaurant_id="x", name="y", veg_type="egg", jain_friendly=False, spice_level=1, allergens=[], price=1, prep_minutes=1, rating=1)
    jain = UserProfile(user_id=1, diet="jain", city="Bengaluru", allergens=[])
    assert validate_diet(jain, veg) is None
    try:
        validate_diet(jain, egg)
    except Exception as exc:
        assert getattr(exc, "code", None) == "DIETARY_RESTRICTION"
    else:
        raise AssertionError("Jain profile accepted egg dish")


def test_order_simulator_is_deterministic_and_persistable():
    order = Order(id=1, user_id=1, restaurant_id="R001", status="PLACED", item_subtotal=10, delivery_fee=0, total=10, created_at=utcnow() - timedelta(seconds=130))
    advanced = advance_order(None, order)
    assert advanced.status == "PREPARING"
    assert [event.status for event in advanced.events] == ["ACCEPTED", "PREPARING"]
