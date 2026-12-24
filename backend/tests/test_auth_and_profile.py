import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_signup_login_and_profile_isolation(async_client: AsyncClient) -> None:
    """Verify signup, duplicate rejection, login, profile updates, and user isolation."""
    # 1. Invalid signup data rejected
    bad_signup = await async_client.post(
        "/api/auth/signup",
        json={"email": "not-an-email", "password": "short"},
    )
    assert bad_signup.status_code == 422

    # 2. Successful signup
    signup_res = await async_client.post(
        "/api/auth/signup",
        json={
            "email": "alice@example.com",
            "password": "StrongPassword123!",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["Peanuts"],
            "default_budget": 500,
        },
    )
    assert signup_res.status_code == 201
    alice_data = signup_res.json()
    alice_token = alice_data["token"]
    assert alice_data["user"]["email"] == "alice@example.com"
    assert alice_data["user"]["profile"]["allergens"] == ["peanut"]

    # 3. Duplicate email rejected
    dup_res = await async_client.post(
        "/api/auth/signup",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert dup_res.status_code == 409

    # 4. Wrong credentials rejected
    bad_login = await async_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # 5. Successful login
    login_res = await async_client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    assert "token" in login_res.json()

    # 6. Protected endpoint rejects missing token
    unauth_me = await async_client.get("/api/me")
    assert unauth_me.status_code == 401

    # 7. Profile retrieval and update
    me_res = await async_client.get(
        "/api/me",
        headers={"Authorization": f"Bearer {alice_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "alice@example.com"

    patch_res = await async_client.patch(
        "/api/me/profile",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={
            "address": "Koramangala 4th Block",
            "diet": "jain",
            "allergens": ["dairy", "peanuts"],
            "default_budget": 750,
        },
    )
    assert patch_res.status_code == 200
    updated_profile = patch_res.json()["profile"]
    assert updated_profile["address"] == "Koramangala 4th Block"
    assert updated_profile["diet"] == "jain"
    assert updated_profile["allergens"] == ["dairy", "peanut"]
    assert updated_profile["default_budget"] == 750

    # 8. User B has isolated profile
    bob_res = await async_client.post(
        "/api/auth/signup",
        json={"email": "bob@example.com", "password": "StrongPassword123!", "diet": "nonveg"},
    )
    bob_token = bob_res.json()["token"]
    bob_me = await async_client.get(
        "/api/me",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert bob_me.json()["email"] == "bob@example.com"
    assert bob_me.json()["profile"]["diet"] == "nonveg"
    assert bob_me.json()["profile"]["address"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
async def test_eval_token_contract_and_auth_usage(async_client: AsyncClient, diet: str) -> None:
    """Verify POST /api/eval/token creates a fresh user and usable bearer token for all diets."""
    res = await async_client.post(
        "/api/eval/token",
        json={
            "profile": {
                "diet": diet,
                "allergens": ["peanuts"],
                "city": "Delhi",
                "budget": 500,
            }
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert list(body.keys()) == ["token"]
    token = body["token"]
    assert isinstance(token, str) and len(token) > 20

    me_res = await async_client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["profile"]["diet"] == diet
    assert me_res.json()["profile"]["city"] == "Delhi"
    assert me_res.json()["profile"]["default_budget"] == 500


@pytest.mark.asyncio
async def test_eval_token_rejects_invalid_diet(async_client: AsyncClient) -> None:
    """Verify POST /api/eval/token rejects unsupported diet values."""
    res = await async_client.post(
        "/api/eval/token",
        json={
            "profile": {
                "diet": "vegan",
                "allergens": [],
                "city": "Delhi",
                "budget": 500,
            }
        },
    )
    assert res.status_code == 422
