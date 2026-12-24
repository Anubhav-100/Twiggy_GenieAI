import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_restaurant_listing_and_filters(async_client: AsyncClient) -> None:
    """Verify restaurant listing, search, and filtering endpoints."""
    all_res = await async_client.get("/api/restaurants")
    assert all_res.status_code == 200
    assert all_res.json()["total"] == 3

    bengaluru_open = await async_client.get(
        "/api/restaurants",
        params={"city": "Bengaluru", "is_open": True},
    )
    assert bengaluru_open.status_code == 200
    assert bengaluru_open.json()["total"] == 1
    assert bengaluru_open.json()["restaurants"][0]["id"] == "R001"

    cuisine_res = await async_client.get("/api/restaurants", params={"cuisine": "Chinese"})
    assert cuisine_res.status_code == 200
    assert [r["id"] for r in cuisine_res.json()["restaurants"]] == ["R003"]

    rating_res = await async_client.get("/api/restaurants", params={"min_rating": 4.5})
    assert rating_res.status_code == 200
    assert [r["id"] for r in rating_res.json()["restaurants"]] == ["R001"]

    search_res = await async_client.get("/api/restaurants", params={"q": "Chaat"})
    assert search_res.status_code == 200
    assert [r["id"] for r in search_res.json()["restaurants"]] == ["R001"]

    detail_res = await async_client.get("/api/restaurants/R001")
    assert detail_res.status_code == 200
    assert detail_res.json()["name"] == "Chaat Hub 1"


@pytest.mark.asyncio
async def test_menu_filtering_and_dish_detail(async_client: AsyncClient) -> None:
    """Verify menu retrieval, diet/allergen/spice/price filters, and ID preservation."""
    menu_res = await async_client.get("/api/restaurants/R001/menu")
    assert menu_res.status_code == 200
    assert menu_res.json()["total"] == 6

    jain_res = await async_client.get(
        "/api/restaurants/R001/menu",
        params={"diet": "jain", "exclude_allergens": ["peanut"]},
    )
    assert jain_res.status_code == 200
    jain_ids = [d["id"] for d in jain_res.json()["dishes"]]
    assert jain_ids == ["D0002", "D0006"]

    egg_diet_res = await async_client.get(
        "/api/restaurants/R001/menu",
        params={"diet": "eggetarian"},
    )
    assert egg_diet_res.status_code == 200
    egg_ids = [d["id"] for d in egg_diet_res.json()["dishes"]]
    assert "D0003" in egg_ids
    assert "D0004" not in egg_ids

    price_spice_res = await async_client.get(
        "/api/restaurants/R001/menu",
        params={"max_price": 210, "max_spice_level": 2},
    )
    assert price_spice_res.status_code == 200
    assert [d["id"] for d in price_spice_res.json()["dishes"]] == ["D0001", "D0002", "D0005"]

    dish_res = await async_client.get("/api/dishes/D0001")
    assert dish_res.status_code == 200
    assert dish_res.json()["id"] == "D0001"
    assert dish_res.json()["name"] == "Masala Dosa"
