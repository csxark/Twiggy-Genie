from __future__ import annotations

import json
from pathlib import Path

INTENTS_PATH = Path(__file__).resolve().parents[1] / "twiggy_genie_v1" / "intents.json"


def load_intents(path: Path = INTENTS_PATH, ids: set[int] | None = None) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or len(data) < 25:
        raise ValueError("Official intent dataset must be a list with at least 25 records")
    seen: set[int] = set()
    for item in data:
        if not isinstance(item, dict) or not isinstance(item.get("id"), int) or not isinstance(item.get("profile"), dict) or not isinstance(item.get("text"), str) or not isinstance(item.get("expect"), dict):
            raise ValueError("Invalid official intent record")
        if item["id"] in seen:
            raise ValueError(f"Duplicate intent ID {item['id']}")
        seen.add(item["id"])
    selected = data if ids is None else [item for item in data if item["id"] in ids]
    if ids is not None and {item["id"] for item in selected} != ids:
        raise ValueError("One or more requested intent IDs do not exist")
    return selected
