from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field

from .common import ToolOutput
from .cart import CartLine


class OrderPreviewOutput(ToolOutput):
    confirmation_id: str | None = None
    cart_id: int | None = None
    items: list[CartLine] = Field(default_factory=list)
    restaurant: dict[str, object] | None = None
    item_subtotal: Decimal | None = None
    delivery_fee: Decimal | None = None
    total: Decimal | None = None
    delivery_address: str | None = None
    special_instructions: str | None = None
    eta: dict[str, object] | None = None
    expires_at: datetime | None = None
    requires_additional_approval: bool = False


class OrderOutput(ToolOutput):
    order_id: int | None = None
    status: str | None = None
    total: Decimal | None = None
    items: list[CartLine] = Field(default_factory=list)
    delivery_address: str | None = None
    eta_minutes: int | None = None
    created_at: datetime | None = None
    status_history: list[dict[str, object]] = Field(default_factory=list)
