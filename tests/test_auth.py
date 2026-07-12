"""
Tests for the authentication API (JWT + registration/login flow).
"""


def test_register_merchant_success(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newmerchant@test.com",
            "password": "StrongPass123!",
            "business_name": "New Merchant Co",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["user"]["email"] == "newmerchant@test.com"
    assert data["user"]["role"] == "MERCHANT"
    assert "access_token" in data["tokens"]
    assert "refresh_token" in data["tokens"]
    assert data["api_key"].startswith("pf_live_")


def test_register_duplicate_email_fails(client, registered_merchant):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "merchant@test.com",
            "password": "AnotherPass123!",
            "business_name": "Duplicate Co",
        },
    )
    assert response.status_code == 409


def test_login_success(client, registered_merchant):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "merchant@test.com", "password": "StrongPass123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data


def test_login_wrong_password_fails(client, registered_merchant):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "merchant@test.com", "password": "WrongPassword!"},
    )
    assert response.status_code == 401


def test_get_profile_requires_auth(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_get_profile_success(client, registered_merchant):
    access_token = registered_merchant["tokens"]["access_token"]
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "merchant@test.com"


def test_refresh_token_success(client, registered_merchant):
    refresh_token = registered_merchant["tokens"]["refresh_token"]
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_refresh_with_access_token_fails(client, registered_merchant):
    access_token = registered_merchant["tokens"]["access_token"]
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": access_token})
    assert response.status_code == 401
