from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from mcp_server.app.schemas.cart import CartItemInput, CartOutput
from mcp_server.app.services.commerce_adapter import add_to_cart, view_cart
from .common import execute_tool


def register_cart_tools(server: MCPServer) -> None:
    @server.tool(
        name="add_to_cart",
        description="Atomically add dishes from one open restaurant to the authenticated user's cart. All profile restrictions and saved budget are enforced.",
        structured_output=True,
    )
    def add_to_cart_tool(ctx: Context, restaurant_id: str, items: list[CartItemInput]) -> CartOutput:
        """Add all requested items or none of them."""
        def operation(db, user):
            if not items:
                from mcp_server.app.auth import ToolFailure
                raise ToolFailure("INVALID_QUANTITY", "At least one cart item is required.")
            result = add_to_cart(db, user, restaurant_id, [item.model_dump() for item in items])
            result["cart_id"] = result.pop("id")
            return result
        return execute_tool(ctx, CartOutput, operation)

    @server.tool(
        name="view_cart",
        description="View only the authenticated user's active cart with current prices, totals, delivery fee, and ETA.",
        structured_output=True,
    )
    def view_cart_tool(ctx: Context) -> CartOutput:
        """Return the caller's cart; no user ID is accepted."""
        def operation(db, user):
            result = view_cart(db, user)
            result["cart_id"] = result.pop("id")
            return result
        return execute_tool(ctx, CartOutput, operation)
