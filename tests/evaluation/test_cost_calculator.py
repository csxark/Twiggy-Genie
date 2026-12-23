from decimal import Decimal

from evaluation.cost_calculator import calculate_cost


def test_cost_uses_reported_cached_and_uncached_tokens():
    prices = {"models": {"m": {"input_usd_per_million": "1", "cached_input_usd_per_million": "0.1", "output_usd_per_million": "2"}}}
    assert calculate_cost({"model": "m", "input_tokens": 1000000, "cached_tokens": 100000, "output_tokens": 1000000}, prices) == Decimal("2.91000000")


def test_missing_usage_remains_unknown():
    assert calculate_cost(None, {"models": {}}) is None
