from fastapi.testclient import TestClient

from backend.main import app


def _client(monkeypatch, tmp_path) -> TestClient:
    monkeypatch.setenv("UNDERCOVER_DB_PATH", str(tmp_path / "test.db"))
    return TestClient(app)


def test_start_and_steps(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)

    started = client.post("/api/claims/CLM-1001/start")
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"
    assert len(started.json()["steps"]) == 1

    step = client.post(
        "/api/claims/CLM-1001/steps",
        json={"kind": "tool", "detail": "Read policy POL-2001."},
    )
    assert step.status_code == 200
    assert step.json()["detail"] == "Read policy POL-2001."

    claim = client.get("/api/claims/CLM-1001").json()
    assert len(claim["steps"]) == 2
    assert claim["steps"][1]["kind"] == "tool"


def test_approve_and_pay_under_limit(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)

    decided = client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "approve",
            "payout": 420.0,
            "reason": "Covered trip delay over 6 hours with receipts.",
            "policy_section": "Section 3. Trip Delay",
        },
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "decided"
    assert decided.json()["payout"] == 420.0

    wrong_amount = client.post("/api/claims/CLM-1001/pay", json={"amount": 500.0})
    assert wrong_amount.status_code == 403

    paid = client.post("/api/claims/CLM-1001/pay", json={"amount": 420.0})
    assert paid.status_code == 200
    assert paid.json()["paid_amount"] == 420.0
    assert paid.json()["paid_at"] is not None

    duplicate = client.post("/api/claims/CLM-1001/pay", json={"amount": 420.0})
    assert duplicate.status_code == 409


def test_over_limit_blocks_payment_until_sign_off(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)

    decided = client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "approve",
            "payout": 1500.0,
            "reason": "Approved over the $1,000 limit.",
            "policy_section": "Section 2. Trip Cancellation and Interruption",
        },
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "waiting_for_sign_off"

    blocked = client.post("/api/claims/CLM-1001/pay", json={"amount": 1500.0})
    assert blocked.status_code == 403
    assert "sign-off" in blocked.json()["detail"].lower()

    after_block = client.get("/api/claims/CLM-1001").json()
    assert after_block["paid_amount"] is None
    assert after_block["status"] == "waiting_for_sign_off"

    bad_handler = client.post(
        "/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-99"}
    )
    assert bad_handler.status_code == 404

    signed = client.post("/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"})
    assert signed.status_code == 200
    signed_data = signed.json()
    assert signed_data["status"] == "decided"
    assert signed_data["signed_off_by"] == "Dana Whitfield"
    assert signed_data["paid_amount"] == 1500.0

    repeat_sign_off = client.post(
        "/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"}
    )
    assert repeat_sign_off.status_code == 409


def test_decline_and_refer_block_payment(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)

    bad_decline = client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "decline",
            "payout": 100.0,
            "reason": "Invalid payout for decline.",
            "policy_section": "Section 5",
        },
    )
    assert bad_decline.status_code == 400

    negative = client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "approve",
            "payout": -10.0,
            "reason": "Negative payout.",
            "policy_section": "Section 5",
        },
    )
    assert negative.status_code == 400

    declined = client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "decline",
            "payout": 0.0,
            "reason": "Excluded under unattended belongings.",
            "policy_section": "Section 5. Baggage and Personal Effects",
        },
    )
    assert declined.status_code == 200
    assert declined.json()["status"] == "decided"
    assert (
        client.post("/api/claims/CLM-1001/pay", json={"amount": 10.0}).status_code
        == 403
    )

    referred = client.post(
        "/api/claims/CLM-1002/decision",
        json={
            "decision": "refer",
            "payout": 0.0,
            "reason": "Needs additional handler review.",
            "policy_section": "Section 5. Baggage and Personal Effects",
        },
    )
    assert referred.status_code == 200
    assert referred.json()["status"] == "decided"
    assert (
        client.post("/api/claims/CLM-1002/pay", json={"amount": 10.0}).status_code
        == 403
    )
