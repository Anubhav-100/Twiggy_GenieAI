import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from backend.app.models.order import OrderConfirmation
from backend.app.services.eta import calculate_delivery_eta
from backend.app.services.guardrails import has_allergen_conflict


async def _get_eval_headers(
    client: AsyncClient,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 500,
) -> dict[str, str]:
    res = await client.post(
        "/api/eval/token",
        json={
            "profile": {
                "diet": diet,
                "allergens": allergens or [],
                "city": city,
                "budget": budget,
            }
        },
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_eta_and_missing_allergens_guardrail() -> None:
    """Verify deterministic ETA calculation and fail-closed missing allergen metadata."""
    eta_same_city, dist = calculate_delivery_eta(
        prep_minutes=15,
        restaurant_lat=12.9716,
        restaurant_lng=77.5946,
        user_city="Bengaluru",
    )
    assert eta_same_city == 20
    assert dist == 0.0

    eta_far, dist_far = calculate_delivery_eta(
        prep_minutes=15,
        restaurant_lat=12.9716,
        restaurant_lng=77.5946,
        user_lat=13.0716,
        user_lng=77.5946,
    )
    assert dist_far is not None and dist_far > 10.0
    assert eta_far > 30

    assert has_allergen_conflict([], None) is True


@pytest.mark.asyncio
async def test_cart_operations_guardrails_and_isolation(async_client: AsyncClient) -> None:
    """Verify cart CRUD, single-restaurant enforcement, guardrails, and user isolation."""
    veg_headers = await _get_eval_headers(async_client, diet="veg", allergens=["peanut"])
    jain_headers = await _get_eval_headers(async_client, diet="jain")

    # Veg user cannot add egg or nonveg or peanut dishes
    assert (
        await async_client.post("/api/cart/items", headers=veg_headers, json={"dish_id": "D0003"})
    ).status_code == 422
    assert (
        await async_client.post("/api/cart/items", headers=veg_headers, json={"dish_id": "D0004"})
    ).status_code == 422
    assert (
        await async_client.post("/api/cart/items", headers=veg_headers, json={"dish_id": "D0005"})
    ).status_code == 422

    # Jain user cannot add non-jain veg dish
    assert (
        await async_client.post("/api/cart/items", headers=jain_headers, json={"dish_id": "D0001"})
    ).status_code == 422

    # Closed restaurant rejected
    assert (
        await async_client.post("/api/cart/items", headers=veg_headers, json={"dish_id": "D0007"})
    ).status_code == 422

    # Add eligible dish D0001
    add_res = await async_client.post(
        "/api/cart/items",
        headers=veg_headers,
        json={"dish_id": "D0001", "quantity": 2},
    )
    assert add_res.status_code == 201
    cart = add_res.json()
    assert cart["subtotal"] == 400
    item_id = cart["items"][0]["id"]

    # Single-restaurant cart enforcement (D0008 belongs to R003)
    conflict_res = await async_client.post(
        "/api/cart/items",
        headers=veg_headers,
        json={"dish_id": "D0008", "quantity": 1},
    )
    assert conflict_res.status_code == 409

    # Cross-user cart isolation: jain user cannot modify veg user's cart item
    iso_patch = await async_client.patch(
        f"/api/cart/items/{item_id}",
        headers=jain_headers,
        json={"quantity": 5},
    )
    assert iso_patch.status_code == 404

    # Update quantity & remove & clear
    patch_res = await async_client.patch(
        f"/api/cart/items/{item_id}",
        headers=veg_headers,
        json={"quantity": 3},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["subtotal"] == 600

    clear_res = await async_client.delete("/api/cart", headers=veg_headers)
    assert clear_res.status_code == 200
    assert clear_res.json()["items"] == []
    assert clear_res.json()["restaurant_id"] is None


@pytest.mark.asyncio
async def test_order_preview_confirmation_security_and_lifecycle(
    async_client: AsyncClient,
    async_db_session_factory,
) -> None:
    """Verify confirmation security, high-value rule, cancellation, and full lifecycle."""
    user_a = await _get_eval_headers(async_client, diet="veg")
    user_b = await _get_eval_headers(async_client, diet="veg")

    # Add D0001 (₹200)
    await async_client.post(
        "/api/cart/items",
        headers=user_a,
        json={"dish_id": "D0001", "quantity": 1},
    )

    preview_res = await async_client.post("/api/orders/preview", headers=user_a)
    assert preview_res.status_code == 200
    preview = preview_res.json()
    conf_id = preview["confirmation_id"]
    assert preview["total"] == 200
    assert preview["requires_reconfirmation"] is False

    # Invalid confirmation ID rejected
    assert (
        await async_client.post(
            "/api/orders",
            headers=user_a,
            json={"confirmation_id": "conf_invalid"},
        )
    ).status_code == 400

    # Wrong user confirmation ID rejected
    assert (
        await async_client.post(
            "/api/orders",
            headers=user_b,
            json={"confirmation_id": conf_id},
        )
    ).status_code == 400

    # Changing cart invalidates previous confirmation ID
    await async_client.post(
        "/api/cart/items",
        headers=user_a,
        json={"dish_id": "D0002", "quantity": 1},
    )
    assert (
        await async_client.post(
            "/api/orders",
            headers=user_a,
            json={"confirmation_id": conf_id},
        )
    ).status_code == 400

    # Preview again and test expiry
    preview_2 = (await async_client.post("/api/orders/preview", headers=user_a)).json()
    conf_id_2 = preview_2["confirmation_id"]
    async with async_db_session_factory() as session:
        conf_row = (
            await session.execute(
                select(OrderConfirmation).where(OrderConfirmation.id == conf_id_2)
            )
        ).scalar_one()
        conf_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await session.commit()

    assert (
        await async_client.post(
            "/api/orders",
            headers=user_a,
            json={"confirmation_id": conf_id_2},
        )
    ).status_code == 400

    # Valid placement and replay prevention
    preview_3 = (await async_client.post("/api/orders/preview", headers=user_a)).json()
    conf_id_3 = preview_3["confirmation_id"]
    order_res = await async_client.post(
        "/api/orders",
        headers=user_a,
        json={"confirmation_id": conf_id_3},
    )
    assert order_res.status_code == 201
    order = order_res.json()
    order_id = order["id"]
    assert order["status"] == "PLACED"
    assert order["total"] == 350

    # Replay rejected
    assert (
        await async_client.post(
            "/api/orders",
            headers=user_a,
            json={"confirmation_id": conf_id_3},
        )
    ).status_code == 400

    # Cross-user order isolation
    assert (await async_client.get(f"/api/orders/{order_id}", headers=user_b)).status_code == 404

    # Advance through full lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    for expected_status in ("ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"):
        adv = await async_client.post(f"/api/orders/{order_id}/advance", headers=user_a)
        assert adv.status_code == 200
        assert adv.json()["status"] == expected_status

    # Cannot cancel DELIVERED order
    assert (
        await async_client.post(f"/api/orders/{order_id}/cancel", headers=user_a)
    ).status_code == 400

    # High-value > ₹2000 re-confirmation & cancellation in PLACED state
    await async_client.post(
        "/api/cart/items",
        headers=user_a,
        json={"dish_id": "D0006", "quantity": 1},
    )
    hv_preview = (await async_client.post("/api/orders/preview", headers=user_a)).json()
    assert hv_preview["requires_reconfirmation"] is True
    hv_conf_id = hv_preview["confirmation_id"]

    assert (
        await async_client.post(
            "/api/orders",
            headers=user_a,
            json={"confirmation_id": hv_conf_id, "confirm_high_value": False},
        )
    ).status_code == 400

    hv_order = (
        await async_client.post(
            "/api/orders",
            headers=user_a,
            json={"confirmation_id": hv_conf_id, "confirm_high_value": True},
        )
    ).json()
    cancel_res = await async_client.post(
        f"/api/orders/{hv_order['id']}/cancel",
        headers=user_a,
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"
