"""
Tests for API Key management endpoints.
"""


def _auth_headers(registered_merchant):
    return {"Authorization": f"Bearer {registered_merchant['tokens']['access_token']}"}


def test_default_api_key_created_on_register(registered_merchant):
    assert registered_merchant["api_key"].startswith("pf_live_")


def test_list_api_keys(client, registered_merchant):
    response = client.get("/api/v1/api-keys/", headers=_auth_headers(registered_merchant))
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["api_keys"][0]["is_active"] is True


def test_create_new_api_key(client, registered_merchant):
    response = client.post(
        "/api/v1/api-keys/", json={"label": "Secondary key"}, headers=_auth_headers(registered_merchant)
    )
    assert response.status_code == 201
    data = response.json()
    assert data["api_key"].startswith("pf_live_")

    list_response = client.get("/api/v1/api-keys/", headers=_auth_headers(registered_merchant))
    assert list_response.json()["total"] == 2


def test_revoke_api_key(client, registered_merchant):
    list_response = client.get("/api/v1/api-keys/", headers=_auth_headers(registered_merchant))
    key_id = list_response.json()["api_keys"][0]["id"]

    revoke_response = client.delete(f"/api/v1/api-keys/{key_id}", headers=_auth_headers(registered_merchant))
    assert revoke_response.status_code == 200
    assert revoke_response.json()["is_active"] is False


def test_revoked_key_cannot_authenticate_payment(client, registered_merchant):
    api_key = registered_merchant["api_key"]
    list_response = client.get("/api/v1/api-keys/", headers=_auth_headers(registered_merchant))
    key_id = list_response.json()["api_keys"][0]["id"]
    client.delete(f"/api/v1/api-keys/{key_id}", headers=_auth_headers(registered_merchant))

    payment_response = client.post(
        "/api/v1/payments/", json={"amount": 100, "currency": "INR"}, headers={"X-API-Key": api_key}
    )
    assert payment_response.status_code == 401


def test_regenerate_api_key(client, registered_merchant):
    list_response = client.get("/api/v1/api-keys/", headers=_auth_headers(registered_merchant))
    key_id = list_response.json()["api_keys"][0]["id"]

    response = client.post(
        f"/api/v1/api-keys/{key_id}/regenerate", headers=_auth_headers(registered_merchant)
    )
    assert response.status_code == 200
    new_key = response.json()["api_key"]
    assert new_key.startswith("pf_live_")
    assert new_key != registered_merchant["api_key"]
