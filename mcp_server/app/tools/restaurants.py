from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field

from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from mcp_server.app.schemas.restaurant import RestaurantSearchOutput
from mcp_server.app.services.commerce_adapter import search_restaurants
from .common import execute_tool


def register_restaurant_tools(server: MCPServer) -> None:
    @server.tool(
        name="search_restaurants",
        description="Find open restaurants and safe matching dishes using the authenticated user's city, diet, allergens, budget, and delivery ETA.",
        structured_output=True,
    )
    def search_restaurants_tool(
        ctx: Context,
        city: Annotated[str | None, Field(max_length=80)] = None,
        cuisine: Annotated[str | None, Field(max_length=80)] = None,
        min_rating: Annotated[float | None, Field(ge=0, le=5)] = None,
        max_budget: Annotated[Decimal | None, Field(gt=0, max_digits=10, decimal_places=2)] = None,
        max_eta_minutes: Annotated[int | None, Field(gt=0, le=360)] = None,
        vegetarian_only: bool = False,
        search_query: Annotated[str | None, Field(max_length=120)] = None,
        sort_by: Literal["rating", "price", "eta"] = "rating",
        page: Annotated[int, Field(ge=1, le=100000)] = 1,
        page_size: Annotated[int, Field(ge=1, le=25)] = 10,
    ) -> RestaurantSearchOutput:
        """Search open restaurants. The user profile's restrictions and budget remain authoritative."""
        def operation(db, user):
            return search_restaurants(db, user, city=city, cuisine=cuisine, min_rating=min_rating, max_budget=max_budget,
                                      max_eta_minutes=max_eta_minutes, vegetarian_only=vegetarian_only,
                                      search_query=search_query, sort_by=sort_by, page=page, page_size=page_size)
        return execute_tool(ctx, RestaurantSearchOutput, operation)
