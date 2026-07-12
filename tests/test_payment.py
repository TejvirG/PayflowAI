"""
Tests for the Payments API (X-API-Key authenticated).
"""


def _api_key_headers(registered_merchant):
    return {"X-API-Key": registered_merchant["api_key"]}


def test_create_payment_requires_api_key(client):
    response = client.post("/api/v1/payments/", json={"amount": 500, "currency": "INR"})
    assert response.status_code == 401


def test_create_payment_success_or_failed(client, registered_merchant):
    response = client.post(
        "/api/v1/payments/",
        json={"amount": 500, "currency": "INR", "description": "Test order"},
        headers=_api_key_headers(registered_merchant),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] in ("SUCCESS", "FAILED")
    assert data["gateway_used"] in ("Alpha", "Beta", "Gamma")
    assert data["reference_id"].startswith("pay_")


def test_get_payment_by_id(client, registered_merchant):
    create_resp = client.post(
        "/api/v1/payments/", json={"amount": 250}, headers=_api_key_headers(registered_merchant)
    )
    payment_id = create_resp.json()["id"]

    get_resp = client.get(f"/api/v1/payments/{payment_id}", headers=_api_key_headers(registered_merchant))
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == payment_id


def test_get_nonexistent_payment_returns_404(client, registered_merchant):
    response = client.get("/api/v1/payments/99999", headers=_api_key_headers(registered_merchant))
    assert response.status_code == 404


def test_list_payments(client, registered_merchant):
    for amount in (100, 200, 300):
        client.post("/api/v1/payments/", json={"amount": amount}, headers=_api_key_headers(registered_merchant))

    response = client.get("/api/v1/payments/", headers=_api_key_headers(registered_merchant))
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["payments"]) == 3


def test_cancel_pending_payment(client, registered_merchant, monkeypatch):
    # Force a pending-like state by cancelling immediately is only valid while PENDING,
    # but our flow resolves synchronously to SUCCESS/FAILED. We simulate by asserting
    # that cancelling an already-resolved payment is rejected (business rule check).
    create_resp = client.post(
        "/api/v1/payments/", json={"amount": 150}, headers=_api_key_headers(registered_merchant)
    )
    payment_id = create_resp.json()["id"]

    cancel_resp = client.post(
        f"/api/v1/payments/{payment_id}/cancel", headers=_api_key_headers(registered_merchant)
    )
    # Payment has already resolved to SUCCESS/FAILED synchronously, so cancellation
    # of a non-PENDING payment should be rejected with 403.
    assert cancel_resp.status_code == 403


def test_refund_requires_successful_payment(client, registered_merchant):
    create_resp = client.post(
        "/api/v1/payments/", json={"amount": 150}, headers=_api_key_headers(registered_merchant)
    )
    payment = create_resp.json()
    payment_id = payment["id"]

    refund_resp = client.post(
        f"/api/v1/payments/{payment_id}/refund", headers=_api_key_headers(registered_merchant)
    )
    if payment["status"] == "SUCCESS":
        assert refund_resp.status_code == 200
        assert refund_resp.json()["payment"]["status"] == "REFUNDED"
    else:
        assert refund_resp.status_code == 403


def test_high_amount_payment_rejected_by_fraud_engine(client, registered_merchant):
    response = client.post(
        "/api/v1/payments/",
        json={"amount": 150000, "currency": "INR"},
        headers=_api_key_headers(registered_merchant),
    )
    assert response.status_code == 403
    assert "fraud" in response.json()["message"].lower()
