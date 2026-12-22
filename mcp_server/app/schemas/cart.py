from decimal import Decimal
from pydantic import BaseModel, Field

from .common import ToolOutput


class CartItemInput(BaseModel):
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(ge=1, le=99)


class CartLine(BaseModel):
    id: int | None = None
    dish_id: str
    name: str
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class CartOutput(ToolOutput):
    cart_id: int | None = None
    restaurant: dict[str, object] | None = None
    items: list[CartLine] = Field(default_factory=list)
    item_subtotal: Decimal = Decimal("0.00")
    delivery_fee: Decimal = Decimal("0.00")
    total: Decimal = Decimal("0.00")
    eta: dict[str, object] | None = None
    validation_status: str = "valid"
