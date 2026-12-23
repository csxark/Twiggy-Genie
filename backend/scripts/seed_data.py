"""Validate and idempotently load the supplied Twiggy dataset directory."""
import argparse
import csv
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.db.session import SessionLocal
from app.models import Dish, IntentSample, Restaurant

CITIES = {"Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"}
RESTAURANT_FIELDS = {"id", "name", "city", "cuisine", "description", "lat", "lng", "rating", "open_hours", "is_open", "price_band"}
DISH_FIELDS = {"id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level", "price", "prep_minutes", "rating"}


def records(path: Path, kind: str) -> list[dict]:
    json_path, csv_path = path / f"{kind}.json", path / f"{kind}.csv"
    if json_path.exists():
        payload = json.loads(json_path.read_text(encoding="utf-8-sig"))
        if isinstance(payload, dict):
            payload = payload.get(kind, payload.get("data", []))
        if not isinstance(payload, list):
            raise ValueError(f"{json_path.name} must contain a JSON array")
        return payload
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))
    raise FileNotFoundError(f"Neither {json_path.name} nor {csv_path.name} exists")


def boolean(value) -> bool:
    if isinstance(value, bool):
        return value
    if str(value).strip().casefold() in {"true", "1", "yes", "y"}:
        return True
    if str(value).strip().casefold() in {"false", "0", "no", "n"}:
        return False
    raise ValueError(f"invalid boolean: {value!r}")


def string_array(value) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item).strip().casefold() for item in value if str(item).strip()]
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(item).strip().casefold() for item in parsed if str(item).strip()]
        except json.JSONDecodeError:
            if "," in value or ";" in value:
                return [item.strip().casefold() for item in value.replace(";", ",").split(",") if item.strip()]
            raise ValueError("allergens must be a JSON array or delimited list")
    raise ValueError(f"expected allergen array, got {type(value).__name__}")


def normalize(path: Path) -> tuple[list[dict], list[dict], list[dict], list[str]]:
    if not (path / "README.md").is_file():
        raise FileNotFoundError("Dataset README.md is required and must be reviewed before ingestion")
    # Read the source documentation before processing any data files.
    source_readme = (path / "README.md").read_text(encoding="utf-8-sig")
    if not source_readme.strip():
        raise ValueError("Dataset README.md is empty")
    restaurants_raw = records(path, "restaurants")
    dishes_raw = records(path, "dishes")
    intents_raw = records(path, "intents")
    errors: list[str] = []
    restaurants: list[dict] = []
    dishes: list[dict] = []
    restaurant_ids: set[str] = set()
    dish_ids: set[str] = set()
    for index, row in enumerate(restaurants_raw, 1):
        missing = RESTAURANT_FIELDS - row.keys()
        if missing:
            errors.append(f"restaurant row {index}: missing fields {sorted(missing)}")
            continue
        try:
            item = {**row, "id": str(row["id"]), "lat": float(row["lat"]), "lng": float(row["lng"]), "rating": float(row["rating"]), "is_open": boolean(row["is_open"]), "description": str(row["description"] or ""), "open_hours": str(row["open_hours"] or ""), "price_band": int(row["price_band"])}
            if item["city"] not in CITIES:
                raise ValueError(f"unsupported city {item['city']!r}")
            if item["price_band"] not in {1, 2, 3, 4}:
                raise ValueError(f"price_band must be between 1 and 4, got {item['price_band']}")
            if item["id"] in restaurant_ids:
                raise ValueError(f"duplicate restaurant ID {item['id']}")
            if not -90 <= item["lat"] <= 90 or not -180 <= item["lng"] <= 180 or not 0 <= item["rating"] <= 5:
                raise ValueError("latitude, longitude, or rating out of range")
            restaurant_ids.add(item["id"])
            restaurants.append(item)
        except (TypeError, ValueError) as exc:
            errors.append(f"restaurant row {index}: {exc}")
    for index, row in enumerate(dishes_raw, 1):
        missing = DISH_FIELDS - row.keys()
        if missing:
            errors.append(f"dish row {index}: missing fields {sorted(missing)}")
            continue
        try:
            raw_allergens = row.get("allergens")
            known_allergens = isinstance(raw_allergens, list) or (isinstance(raw_allergens, str) and bool(raw_allergens.strip()))
            item = {**row, "id": str(row["id"]), "restaurant_id": str(row["restaurant_id"]), "veg_type": str(row["veg_type"]), "jain_friendly": boolean(row["jain_friendly"]), "spice_level": int(row["spice_level"]), "allergens": string_array(raw_allergens), "allergens_known": known_allergens, "price": Decimal(str(row["price"])), "prep_minutes": int(row["prep_minutes"]), "rating": float(row["rating"])}
            if item["id"] in dish_ids:
                raise ValueError(f"duplicate dish ID {item['id']}")
            if item["restaurant_id"] not in restaurant_ids:
                raise ValueError(f"missing restaurant reference {item['restaurant_id']}")
            if not item["price"] >= 0 or item["prep_minutes"] < 0 or not 0 <= item["rating"] <= 5:
                raise ValueError("price, prep time, or rating out of range")
            if item["spice_level"] not in {0, 1, 2, 3, 4, 5}:
                raise ValueError(f"spice_level must be between 0 and 5, got {item['spice_level']}")
            item["price"] = item["price"].quantize(Decimal("0.01"))
            dish_ids.add(item["id"])
            dishes.append(item)
        except (TypeError, ValueError, InvalidOperation) as exc:
            errors.append(f"dish row {index}: {exc}")
    return restaurants, dishes, intents_raw, errors


def validate_dataset(path: Path) -> tuple[int, int, int]:
    restaurants, dishes, intents, errors = normalize(path)
    if len(restaurants) != 120:
        errors.append(f"expected 120 restaurants, found {len(restaurants)}")
    if len(dishes) != 3000:
        errors.append(f"expected 3000 dishes, found {len(dishes)}")
    expected_r = {f"R{i:03d}" for i in range(1, 121)}
    expected_d = {f"D{i:04d}" for i in range(1, 3001)}
    if {r["id"] for r in restaurants} != expected_r:
        errors.append("restaurant IDs do not match R001-R120")
    if {d["id"] for d in dishes} != expected_d:
        errors.append("dish IDs do not match D0001-D3000")
    if len(intents) != 40:
        errors.append(f"expected 40 sample intents, found {len(intents)}")
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        restaurant_failures = sum(error.startswith("restaurant row ") for error in errors)
        dish_failures = sum(error.startswith("dish row ") for error in errors)
        raise ValueError(f"dataset validation failed: restaurants_failed={restaurant_failures}, dishes_failed={dish_failures}, other_issues={len(errors) - restaurant_failures - dish_failures}")
    zero_spice = sum(dish["spice_level"] == 0 for dish in dishes)
    if zero_spice:
        print(f"WARNING: {zero_spice} dishes use spice_level=0; README lists 1-5. Source values are preserved.")
    return len(restaurants), len(dishes), len(intents)


def seed(path: Path) -> dict:
    validate_dataset(path)
    restaurants, dishes, intents, errors = normalize(path)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        restaurant_failures = sum(error.startswith("restaurant row ") for error in errors)
        dish_failures = sum(error.startswith("dish row ") for error in errors)
        raise ValueError(f"dataset validation failed: restaurants_failed={restaurant_failures}, dishes_failed={dish_failures}, other_issues={len(errors) - restaurant_failures - dish_failures}")
    result = {"restaurants_imported": 0, "restaurants_skipped": 0, "restaurants_failed": 0, "dishes_imported": 0, "dishes_skipped": 0, "dishes_failed": 0, "intents_imported": 0, "intents_skipped": 0, "intents_failed": 0}
    with SessionLocal.begin() as db:
        for values in restaurants:
            if db.get(Restaurant, values["id"]):
                result["restaurants_skipped"] += 1
            else:
                db.add(Restaurant(**values))
                result["restaurants_imported"] += 1
        db.flush()
        for values in dishes:
            existing = db.get(Dish, values["id"])
            if existing:
                existing.allergens = values["allergens"]
                existing.allergens_known = values["allergens_known"]
                result["dishes_skipped"] += 1
            else:
                db.add(Dish(**values))
                result["dishes_imported"] += 1
        for index, payload in enumerate(intents, 1):
            source_id = str(payload.get("id", payload.get("intent_id", index))) if isinstance(payload, dict) else str(index)
            existing = db.scalar(select(IntentSample).where(IntentSample.source_id == source_id))
            if existing:
                result["intents_skipped"] += 1
            else:
                db.add(IntentSample(source_id=source_id, payload=payload if isinstance(payload, dict) else {"value": payload}))
                result["intents_imported"] += 1
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_dir", type=Path, help="Directory containing README.md and restaurant/dish/intent JSON or CSV files")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.validate_only:
            counts = validate_dataset(args.dataset_dir)
            print(f"Valid dataset: restaurants={counts[0]} dishes={counts[1]} intents={counts[2]}")
        else:
            print(seed(args.dataset_dir))
    except Exception as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
