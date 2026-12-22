from mcp.server import MCPServer

from .cart import register_cart_tools
from .menus import register_menu_tools
from .orders import register_order_tools
from .restaurants import register_restaurant_tools


def register_tools(server: MCPServer) -> None:
    register_restaurant_tools(server)
    register_menu_tools(server)
    register_cart_tools(server)
    register_order_tools(server)
