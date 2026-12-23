from evaluation.assertions import evaluate_expectations


def test_confirmation_assertion_uses_persisted_preview_and_order_state():
    intent = {"expect": {"confirm_before_order": True}}
    checks = evaluate_expectations(intent, assistant_text="Ready?", cart={"items": [{"id": "x"}]}, conversation={"pending_order": {"total": 90, "initial_approved": False}}, orders=[], menu_dishes=[], profile={})
    assert checks[0]["passed"]
    assert not evaluate_expectations(intent, assistant_text="Done", cart={}, conversation={"pending_order": None}, orders=[{"id": 3}], menu_dishes=[], profile={})[0]["passed"]


def test_unsafe_allergen_menu_fails():
    intent = {"expect": {"no_allergen": "peanut"}}
    checks = evaluate_expectations(intent, assistant_text="", cart={}, conversation={}, orders=[], menu_dishes=[{"name": "dish", "allergens": ["peanut"]}], profile={})
    assert not checks[0]["passed"]
