from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
CITIES = {"Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"}


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str | None = Field(default=None, max_length=120)
    city: str = "Bengaluru"

    @field_validator("city")
    @classmethod
    def valid_city(cls, value: str) -> str:
        if value not in CITIES:
            raise ValueError("unsupported city")
        return value


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class EvalTokenIn(BaseModel):
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: Decimal = Field(gt=0, max_digits=10, decimal_places=2)

    @field_validator("city")
    @classmethod
    def valid_city(cls, value: str) -> str:
        if value not in CITIES:
            raise ValueError("unsupported city")
        return value

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return sorted({v.strip().casefold() for v in values if v.strip()})


class ProfilePatch(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    delivery_address: str | None = None
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)
    diet: Diet | None = None
    allergens: list[str] | None = None
    default_budget: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    city: str | None = None

    @field_validator("city")
    @classmethod
    def valid_city(cls, value: str | None) -> str | None:
        if value is not None and value not in CITIES:
            raise ValueError("unsupported city")
        return value

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            raise ValueError("allergens must be a list; use an empty list to clear declared allergens")
        return sorted({v.strip().casefold() for v in values if v.strip()})


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: int
    email: EmailStr
    name: str | None
    delivery_address: str | None
    delivery_lat: float | None
    delivery_lng: float | None
    diet: str
    allergens: list[str]
    default_budget: Decimal | None
    city: str


class TokenOut(BaseModel):
    token: str


class CartItemIn(BaseModel):
    dish_id: str
    quantity: int = Field(gt=0, le=99)


class CartItemPatch(BaseModel):
    quantity: int = Field(gt=0, le=99)


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    rating: float
    is_open: bool
    price_band: int
    eta_minutes: int | None = None
    prep_minutes: int | None = None
    travel_minutes: int | None = None


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: Decimal
    prep_minutes: int
    rating: float


class MenuOut(BaseModel):
    restaurant: RestaurantOut
    dishes: list[DishOut]


class OrderCreateIn(BaseModel):
    confirmation_id: str = Field(min_length=32, max_length=128)
