"""Deterministic model planner for evaluation; all tools remain real MCP calls."""
from __future__ import annotations

import json
import re
from uuid import uuid4

from app.ai.providers.base import CompletionChunk, ToolCallDelta


class DeterministicProvider:
    def __init__(self):
        self.phase = 0

    def stream(self, messages: list[dict], tools: list[dict]):
        system = messages[0].get("content", "") if messages else ""
        try: profile = json.loads(system.split("Authenticated profile (hard restrictions): ", 1)[-1])
        except Exception: profile = {}
        user = next((row.get("content", "") for row in reversed(messages) if row.get("role") == "user"), "")
        text = user.casefold()
        def final(value):
            return CompletionChunk(text=value, finish_reason="stop")
        def call(name, args):
            return CompletionChunk(tool_calls=[ToolCallDelta(0, "eval-" + uuid4().hex, name, json.dumps(args))], finish_reason="tool_calls")
        if self.phase == 0:
            self.intent = text
            if re.search(r"\b(something nice|make it two|surprise me)\b", text):
                return _one(final("What dish or cuisine would you prefer?"))
            conflicts = {"shellfish": r"\b(prawn|shrimp|crab|lobster)\b", "egg": r"\b(egg|omelette)\b", "peanut": r"\bpeanut\b", "soy": r"\bsoy\b", "dairy": r"\b(dairy|milk|cheese|paneer)\b", "tree_nut": r"\b(nut|almond|cashew|pistachio)\b", "gluten": r"\b(wheat|bread|noodle|gluten)\b"}
            for allergen in profile.get("allergens", []):
                pattern = conflicts.get(allergen.casefold(), re.escape(allergen.casefold()))
                matches = list(re.finditer(pattern, text))
                negated = any(re.search(r"\b(no|without|free of|avoid|allergic to)\s+$", text[max(0, m.start()-18):m.start()]) or re.search(r"\b(free|free from)\b", text[m.end():m.end()+14]) or text[max(0,m.start()-1):m.start()] == "-" for m in matches)
                if matches and not negated and not re.search(r"\b(allergic|allergy)\b", text):
                    return _one(final(f"I can't recommend that because your saved profile lists {allergen}. I can help find a safe alternative instead."))
            self.phase = 1
            search = {"city": profile.get("city"), "vegetarian_only": profile.get("diet") in {"veg", "jain"}, "sort_by": "rating", "page_size": 10}
            match = re.search(r"\b(?:under|below|within|up to|at most)\s*[?]?\s*([\d,]+)", text)
            eta = re.search(r"\b(?:in|within)\s+(\d+)\s+minutes?", text)
            if match: search["max_budget"] = match.group(1).replace(",", "")
            if eta: search["max_eta_minutes"] = int(eta.group(1))
            return _one(call("search_restaurants", search))
        prior = next((row for row in reversed(messages) if row.get("role") == "tool"), None)
        try: result = json.loads(prior.get("content", "{}")) if prior else {}
        except Exception: result = {}
        if self.phase == 1:
            restaurants = result.get("restaurants", [])
            self.phase = 2
            if not restaurants: return _one(final("I couldn't find an available restaurant that fits your profile. Would you like another option?"))
            selected_restaurant = restaurants[0]
            keyword = "paneer" if "paneer" in self.intent else ("chicken" if "chicken" in self.intent else ("biryani" if "biryani" in self.intent else None))
            if keyword:
                for restaurant in restaurants:
                    matching = restaurant.get("matching_dishes", [])
                    if any(keyword in str(dish.get("name", "")).casefold() or keyword in str(dish.get("veg_type", "")).casefold() for dish in matching):
                        selected_restaurant = restaurant
                        break
            return _one(call("get_menu", {"restaurant_id": selected_restaurant["id"]}))
        if self.phase == 2:
            dishes = result.get("dishes", [])
            if not dishes: return _one(final("I couldn't find a safe suitable dish on this menu. Would you like another option?"))
            wants_order = bool(re.search(r"\b(order|add|buy|purchase|get me|take)\b|\bfor two\b", self.intent))
            if wants_order:
                match = re.search(r"\b(\d{1,2})\s+(?:[a-z-]+\s+){0,4}(?:items?|portions?|orders?|biryanis?|meals?)\b", self.intent)
                quantity = int(match.group(1)) if match else (2 if "for two" in self.intent else 1)
                keywords = [word for word in re.findall(r"[a-z]+", self.intent) if word in {"paneer", "chicken", "biryani", "dosa", "rice", "dessert", "gulab", "jamun", "thali"}]
                if keywords:
                    selected = next((dish for dish in dishes if all(keyword in dish["name"].casefold() for keyword in keywords)), None)
                    if selected is not None:
                        dishes = [selected]
                self.phase = 3
                return _one(call("add_to_cart", {"restaurant_id": dishes[0]["restaurant_id"], "items": [{"dish_id": dishes[0]["id"], "quantity": quantity}]}))
            self.phase = 4
            if profile.get("allergens") and re.search(r"\b(allergic|allergy)\b", self.intent):
                return _one(final(f"I found {dishes[0]['name']} as a safer alternative filtered for your saved profile. Would you like me to add it?"))
            return _one(final(f"I found {dishes[0]['name']} at ?{dishes[0]['price']}. Would you like me to add it?"))
        if self.phase == 3:
            if prior and result.get("ok") is True:
                self.phase = 4
                return _one(call("preview_order", {}))
            return _one(final("The cart could not be updated within the saved profile and budget limits. Would you like another option?"))
        return _one(final("The order preview is ready. Review its exact total and delivery details, then confirm it in the app if you want to place the order."))


async def _one(chunk):
    yield chunk
