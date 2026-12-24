from __future__ import annotations

from typing import Literal

from fastmcp import FastMCP

from mcp_server.auth.bearer import get_request_bearer_token
from mcp_server.client import CommerceApiClient
from mcp_server.schemas.tools import (
    CancelOrderOutput,
    CartOutput,
    GetMenuOutput,
    PlaceOrderOutput,
    PreviewOrderOutput,
    SearchRestaurantsOutput,
    TrackOrderOutput,
)

DietLiteral = Literal["veg", "jain", "eggetarian", "nonveg"]
VegTypeLiteral = Literal["veg", "egg", "nonveg"]


def register_commerce_tools(mcp: FastMCP, client: CommerceApiClient) -> None:
    """Register the eight required Twiggy commerce tools on the FastMCP server."""

    @mcp.tool(
        name="search_restaurants",
        description=(
            "Search restaurants by city, cuisine, minimum rating, open status, "
            "price band (1-4), text query, or max delivery ETA in minutes."
        ),
    )
    async def search_restaurants(
        city: str | None = None,
        cuisine: str | None = None,
        min_rating: float | None = None,
        is_open: bool | None = True,
        max_price_band: int | None = None,
        q: str | None = None,
        max_eta: int | None = None,
    ) -> SearchRestaurantsOutput:
        token = get_request_bearer_token()
        data = await client.request(
            "GET",
            "/api/restaurants",
            token=token,
            params={
                "city": city,
                "cuisine": cuisine,
                "min_rating": min_rating,
                "is_open": is_open,
                "max_price_band": max_price_band,
                "q": q,
                "max_eta": max_eta,
            },
        )
        return SearchRestaurantsOutput.model_validate(data)

    @mcp.tool(
        name="get_menu",
        description=(
            "Retrieve a restaurant's menu dishes by restaurant_id (e.g. R001), "
            "with optional filters for veg_type, diet, jain_friendly, max_spice_level, "
            "price range, minimum rating, and excluded allergens."
        ),
    )
    async def get_menu(
        restaurant_id: str,
        veg_type: VegTypeLiteral | None = None,
        diet: DietLiteral | None = None,
        jain_friendly: bool | None = None,
        max_spice_level: int | None = None,
        min_price: int | None = None,
        max_price: int | None = None,
        min_rating: float | None = None,
        exclude_allergens: list[str] | None = None,
    ) -> GetMenuOutput:
        token = get_request_bearer_token()
        data = await client.request(
            "GET",
            f"/api/restaurants/{restaurant_id}/menu",
            token=token,
            params={
                "veg_type": veg_type,
                "diet": diet,
                "jain_friendly": jain_friendly,
                "max_spice_level": max_spice_level,
                "min_price": min_price,
                "max_price": max_price,
                "min_rating": min_rating,
                "exclude_allergens": exclude_allergens,
            },
        )
        return GetMenuOutput.model_validate(data)

    @mcp.tool(
        name="add_to_cart",
        description=(
            "Add an eligible dish (by dataset dish_id such as D0001) and positive quantity "
            "to the authenticated user's single-restaurant cart."
        ),
    )
    async def add_to_cart(
        dish_id: str,
        quantity: int = 1,
    ) -> CartOutput:
        token = get_request_bearer_token()
        data = await client.request(
            "POST",
            "/api/cart/items",
            token=token,
            json_body={"dish_id": dish_id, "quantity": quantity},
        )
        return CartOutput.model_validate(data)

    @mcp.tool(
        name="view_cart",
        description="View the authenticated user's active cart, items, quantities, and subtotal.",
    )
    async def view_cart() -> CartOutput:
        token = get_request_bearer_token()
        data = await client.request("GET", "/api/cart", token=token)
        return CartOutput.model_validate(data)

    @mcp.tool(
        name="preview_order",
        description=(
            "Revalidate the authenticated user's cart, calculate totals and delivery ETA, "
            "and return a single-use, expiring confirmation_id required by place_order."
        ),
    )
    async def preview_order() -> PreviewOrderOutput:
        token = get_request_bearer_token()
        data = await client.request("POST", "/api/orders/preview", token=token)
        return PreviewOrderOutput.model_validate(data)

    @mcp.tool(
        name="place_order",
        description=(
            "Place an order using the valid, unexpired confirmation_id returned by preview_order. "
            "Set confirm_high_value=true only after explicit user re-confirmation when total exceeds ₹2,000."
        ),
    )
    async def place_order(
        confirmation_id: str,
        confirm_high_value: bool = False,
    ) -> PlaceOrderOutput:
        token = get_request_bearer_token()
        data = await client.request(
            "POST",
            "/api/orders",
            token=token,
            json_body={
                "confirmation_id": confirmation_id,
                "confirm_high_value": confirm_high_value,
            },
        )
        return PlaceOrderOutput.model_validate(data)

    @mcp.tool(
        name="track_order",
        description="Track the current status and details of an order owned by the authenticated user.",
    )
    async def track_order(order_id: str) -> TrackOrderOutput:
        token = get_request_bearer_token()
        data = await client.request("GET", f"/api/orders/{order_id}", token=token)
        return TrackOrderOutput.model_validate(data)

    @mcp.tool(
        name="cancel_order",
        description=(
            "Cancel an eligible order (in PLACED or ACCEPTED status) owned by the authenticated user."
        ),
    )
    async def cancel_order(order_id: str) -> CancelOrderOutput:
        token = get_request_bearer_token()
        data = await client.request("POST", f"/api/orders/{order_id}/cancel", token=token)
        return CancelOrderOutput.model_validate(data)
