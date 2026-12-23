from __future__ import annotations

from decimal import Decimal


def calculate_cost(usage: dict | None, prices: dict) -> Decimal | None:
    """Calculate estimated USD from reported tokens; missing usage stays unknown."""
    if not usage or usage.get("input_tokens") is None or usage.get("output_tokens") is None:
        return None
    model = usage.get("model")
    rate = prices.get("models", {}).get(model)
    if not rate:
        return None
    input_tokens = Decimal(str(usage["input_tokens"]))
    output_tokens = Decimal(str(usage["output_tokens"]))
    cached = min(input_tokens, Decimal(str(usage.get("cached_tokens", 0))))
    total = ((input_tokens - cached) * Decimal(str(rate["input_usd_per_million"])) + cached * Decimal(str(rate.get("cached_input_usd_per_million", rate["input_usd_per_million"]))) + output_tokens * Decimal(str(rate["output_usd_per_million"]))) / Decimal(1_000_000)
    return total.quantize(Decimal("0.00000001"))
