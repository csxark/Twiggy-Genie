import pytest

from app.models import Dish, UserProfile
from app.services.commerce import CommerceError, validate_diet


@pytest.mark.parametrize("diet,allowed", [
    ("veg", {"veg"}),
    ("jain", {"veg"}),
    ("eggetarian", {"veg", "egg"}),
    ("nonveg", {"veg", "egg", "nonveg"}),
])
@pytest.mark.parametrize("kind", ["veg", "egg", "nonveg"])
def test_every_profile_is_checked_against_every_dish_classification(diet, allowed, kind):
    profile = UserProfile(user_id=1, diet=diet, allergens=[], city="Bengaluru")
    dish = Dish(id="D-X", restaurant_id="R-X", name="Dish", veg_type=kind, jain_friendly=(kind == "veg"), allergens=[], allergens_known=True, price=10, prep_minutes=1, rating=4)
    if kind in allowed:
        assert validate_diet(profile, dish) is None
    else:
        with pytest.raises(CommerceError) as error:
            validate_diet(profile, dish)
        assert error.value.code == "DIETARY_RESTRICTION"


def test_jain_requires_explicit_jain_friendly_flag_and_unknown_classification_fails_closed():
    profile = UserProfile(user_id=1, diet="jain", allergens=[], city="Bengaluru")
    non_jain_veg = Dish(id="D-X", restaurant_id="R-X", name="Dish", veg_type="veg", jain_friendly=False, allergens=[], allergens_known=True, price=10, prep_minutes=1, rating=4)
    with pytest.raises(CommerceError, match="dietary"):
        validate_diet(profile, non_jain_veg)
    unknown = Dish(id="D-Y", restaurant_id="R-X", name="Dish", veg_type="uncategorized", jain_friendly=False, allergens=[], allergens_known=True, price=10, prep_minutes=1, rating=4)
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        with pytest.raises(CommerceError):
            validate_diet(UserProfile(user_id=1, diet=diet, allergens=[], city="Bengaluru"), unknown)
