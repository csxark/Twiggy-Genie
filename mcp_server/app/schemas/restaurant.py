from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from .common import ToolOutput


class RestaurantSearchInput(BaseModel):
    city: str | None = None
    cuisine: str | None = None
    min_rating: float | None = Field(default=None, ge=0, le=5)
    max_budget: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    max_eta_minutes: int | None = Field(default=None, gt=0, le=360)
    vegetarian_only: bool = False
    search_query: str | None = Field(default=None, max_length=120)
    sort_by: Literal["rating", "price", "eta"] = "rating"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=25)


class MatchingDish(BaseModel):
    id: str
    name: str
    price: Decimal
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    prep_minutes: int

    spice_level: int | None = None
    allergens_known: bool = True


class RecommendationReason(BaseModel):
    code: str
    label: str
    verified: bool = True


class SearchAlternative(BaseModel):
    id: str
    label: str
    type: str
    proposed_value: str | int | float | None = None


class AlternativeResult(BaseModel):
    has_results: bool
    reason_code: str | None = None
    explanation: str | None = None
    protected_constraints: list[str] = Field(default_factory=list)
    alternatives: list[SearchAlternative] = Field(default_factory=list)


class RestaurantMatch(BaseModel):
    id: str
    name: str
    cuisine: str
    rating: float
    city: str
    is_open: bool
    eta_minutes: int
    price_from: Decimal
    matching_dishes: list[MatchingDish]
    recommendation_reasons: list[RecommendationReason] = Field(default_factory=list)
    eligible_dish_count: int = 0
    score: float = 0


class RestaurantSearchOutput(ToolOutput):
    restaurants: list[RestaurantMatch] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 10
    alternatives: AlternativeResult | None = None


class MenuDish(BaseModel):
    id: str
    restaurant_id: str
    name: str
    price: Decimal
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    prep_minutes: int
    rating: float
    allergens_known: bool = True


class MenuOutput(ToolOutput):
    restaurant: dict[str, object] | None = None
    dishes: list[MenuDish] = Field(default_factory=list)
