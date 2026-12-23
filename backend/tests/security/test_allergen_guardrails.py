import pytest

from app.models import Dish, UserProfile
from app.services.commerce import CommerceError, normalize_names, validate_allergens


@pytest.mark.parametrize("values,expected", [
    ([" Peanut ", "PEANUT"], {"peanut"}),
    (["TREE NUT", "tree_nut"], {"tree_nut"}),
    (["Milk", "WHEAT", "Soya", "Groundnut", "Egg", "Shellfish"], {"dairy", "gluten", "soy", "peanut", "egg", "shellfish"}),
    ([], set()),
])
def test_allergen_normalization(values, expected):
    assert normalize_names(values) == expected


@pytest.mark.parametrize("bad", [None, "peanut", [None], [1], {"peanut": True}])
def test_malformed_allergen_metadata_fails_closed(bad):
    profile = UserProfile(user_id=1, diet="veg", allergens=["peanut"], city="Bengaluru")
    dish = Dish(id="D-X", restaurant_id="R-X", name="Dish", veg_type="veg", jain_friendly=True, allergens=bad, allergens_known=False, price=10, prep_minutes=1, rating=4)
    with pytest.raises(CommerceError) as error:
        validate_allergens(profile, dish)
    assert error.value.code in {"ALLERGEN_INFORMATION_UNKNOWN", "ALLERGEN_DATA_INVALID"}


def test_unknown_metadata_is_rejected_even_when_profile_has_no_declared_allergens():
    profile = UserProfile(user_id=1, diet="veg", allergens=[], city="Bengaluru")
    dish = Dish(id="D-X", restaurant_id="R-X", name="Dish", veg_type="veg", jain_friendly=True, allergens=[], allergens_known=False, price=10, prep_minutes=1, rating=4)
    with pytest.raises(CommerceError) as error:
        validate_allergens(profile, dish)
    assert error.value.code == "ALLERGEN_INFORMATION_UNKNOWN"


def test_malformed_known_metadata_does_not_pass_as_safe():
    profile = UserProfile(user_id=1, diet="veg", allergens=["peanut"], city="Bengaluru")
    dish = Dish(id="D-X", restaurant_id="R-X", name="Dish", veg_type="veg", jain_friendly=True, allergens="peanut", allergens_known=True, price=10, prep_minutes=1, rating=4)
    with pytest.raises(CommerceError) as error:
        validate_allergens(profile, dish)
    assert error.value.code == "ALLERGEN_DATA_INVALID"


def test_alias_match_conflict_details_and_profile_null_rejection(client, auth_headers):
    profile = UserProfile(user_id=1, diet="veg", allergens=[" PEANUT "], city="Bengaluru")
    dish = Dish(id="D-X", restaurant_id="R-X", name="Dish", veg_type="veg", jain_friendly=True, allergens=["Groundnut"], allergens_known=True, price=10, prep_minutes=1, rating=4)
    with pytest.raises(CommerceError) as error:
        validate_allergens(profile, dish)
    assert error.value.details["allergens"] == ["peanut"]
    null_update = client.patch("/api/users/profile", headers=auth_headers, json={"allergens": None})
    assert null_update.status_code == 422
    assert client.get("/api/restaurants/R001/menu", headers=auth_headers).json()["dishes"] == []
    search_ids = {item["id"] for item in client.get("/api/restaurants?city=Bengaluru", headers=auth_headers).json()["items"]}
    assert "R001" not in search_ids
    unsafe_add = client.post("/api/cart/items", headers=auth_headers, json={"dish_id": "D0001", "quantity": 1})
    assert unsafe_add.status_code == 422
    assert unsafe_add.json()["error"]["code"] == "ALLERGEN_CONFLICT"
