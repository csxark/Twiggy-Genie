from decimal import Decimal
import logging
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver import Context, Elicit, Resolve
from pydantic import BaseModel, Field

from app.services.commerce import CommerceError, serialize_order
from app.services.confirmation import confirmation_for_approval, requires_additional_approval
from mcp_server.app.auth import ToolFailure, authenticated_session
from mcp_server.app.schemas.order import OrderOutput, OrderPreviewOutput
from mcp_server.app.services.commerce_adapter import cancel_order, place_order, preview_order, track_order
from .common import execute_tool, failure

logger = logging.getLogger(__name__)


class ConfirmationDetails(BaseModel):
    ok: bool
    error_code: str | None = None
    error_message: str | None = None
    total: Decimal | None = None
    delivery_address: str | None = None
    requires_additional_approval: bool = False


class ApprovalAnswer(BaseModel):
    approved: bool = Field(description="Select true only if the user explicitly approves this exact order.")


def register_order_tools(server: MCPServer) -> None:
    @server.tool(
        name="preview_order",
        description="Validate the current cart, calculate exact price and ETA, and create a short-lived one-use confirmation ID. The user must then approve placement when place_order asks.",
        structured_output=True,
    )
    def preview_order_tool(
        ctx: Context,
        delivery_address: str | None = None,
        special_instructions: str | None = None,
    ) -> OrderPreviewOutput:
        """Persist a confirmation bound to this user's cart, prices, address, and total."""
        return execute_tool(ctx, OrderPreviewOutput, lambda db, user: preview_order(db, user, delivery_address, special_instructions))

    def resolve_confirmation(confirmation_id: str, ctx: Context) -> ConfirmationDetails:
        try:
            with authenticated_session(ctx) as (db, user):
                summary = confirmation_for_approval(db, user, confirmation_id)
                return ConfirmationDetails(ok=True, total=summary["total"], delivery_address=summary["delivery_address"], requires_additional_approval=requires_additional_approval(summary["total"]))
        except ToolFailure as exc:
            return ConfirmationDetails(ok=False, error_code=exc.code, error_message=exc.message)
        except CommerceError as exc:
            from .common import CODE_MAP
            return ConfirmationDetails(ok=False, error_code=CODE_MAP.get(exc.code, exc.code), error_message=exc.message)
        except Exception as exc:
            logger.error("MCP confirmation validation failed (%s)", type(exc).__name__)
            return ConfirmationDetails(ok=False, error_code="INTERNAL_ERROR", error_message="The confirmation could not be validated.")

    async def resolve_initial_approval(
        confirmation: Annotated[ConfirmationDetails, Resolve(resolve_confirmation)],
        ctx: Context,
    ) -> ApprovalAnswer | Elicit[ApprovalAnswer]:
        if not confirmation.ok:
            return ApprovalAnswer(approved=False)
        return Elicit(
            f"Approve placing the reviewed order for ₹{confirmation.total:.2f} to {confirmation.delivery_address}? This approval applies only to this preview.",
            ApprovalAnswer,
        )

    async def resolve_additional_approval(
        confirmation: Annotated[ConfirmationDetails, Resolve(resolve_confirmation)],
        initial: Annotated[ApprovalAnswer, Resolve(resolve_initial_approval)],
        ctx: Context,
    ) -> ApprovalAnswer | Elicit[ApprovalAnswer]:
        if not confirmation.ok or not initial.approved:
            return ApprovalAnswer(approved=False)
        if not confirmation.requires_additional_approval:
            return ApprovalAnswer(approved=True)
        return Elicit(
            f"The order total is above ₹2,000. Give a separate additional approval to place this exact ₹{confirmation.total:.2f} order?",
            ApprovalAnswer,
        )

    @server.tool(
        name="place_order",
        description="Place an order only from a valid, unexpired preview_order confirmation. The server asks the user for explicit approval; totals above ₹2,000 require a second separate approval.",
        structured_output=True,
    )
    def place_order_tool(
        ctx: Context,
        confirmation_id: Annotated[str, Field(min_length=32, max_length=128)],
        confirmation: Annotated[ConfirmationDetails, Resolve(resolve_confirmation)],
        initial_approval: Annotated[ApprovalAnswer, Resolve(resolve_initial_approval)],
        additional_approval: Annotated[ApprovalAnswer, Resolve(resolve_additional_approval)],
    ) -> OrderOutput:
        """Consume a confirmation atomically with order creation; resolved approval fields are hidden from the model schema."""
        if not confirmation.ok:
            return failure(OrderOutput, confirmation.error_code or "CONFIRMATION_NOT_FOUND", confirmation.error_message or "Confirmation could not be validated.")
        if not initial_approval.approved:
            return failure(OrderOutput, "CONFIRMATION_REQUIRED", "The user did not approve this order.")
        if confirmation.requires_additional_approval and not additional_approval.approved:
            return failure(OrderOutput, "ADDITIONAL_APPROVAL_REQUIRED", "The user did not provide the separate approval required above ₹2,000.")

        def operation(db, user):
            order, _eta = place_order(db, user, confirmation_id, approved=True, additional_approval=additional_approval.approved)
            payload = serialize_order(order)
            return {"order_id": payload["id"], "status": payload["status"], "total": payload["total"], "items": payload["items"], "delivery_address": payload["delivery_address"], "eta_minutes": payload["eta_minutes"], "created_at": payload["created_at"], "status_history": payload["events"]}
        return execute_tool(ctx, OrderOutput, operation)

    @server.tool(
        name="track_order",
        description="Track an order owned by the authenticated user, including current status, status history, delivery address, and estimated delivery time.",
        structured_output=True,
    )
    def track_order_tool(ctx: Context, order_id: Annotated[int, Field(gt=0)]) -> OrderOutput:
        """Return tracking information for the caller's order only."""
        return execute_tool(ctx, OrderOutput, lambda db, user: track_order(db, user, order_id))

    @server.tool(
        name="cancel_order",
        description="Cancel an order owned by the authenticated user when its current state is PLACED or ACCEPTED.",
        structured_output=True,
    )
    def cancel_order_tool(ctx: Context, order_id: Annotated[int, Field(gt=0)], reason: Annotated[str | None, Field(max_length=300)] = None) -> OrderOutput:
        """Persist a cancellation if the order remains eligible."""
        return execute_tool(ctx, OrderOutput, lambda db, user: cancel_order(db, user, order_id, reason))
