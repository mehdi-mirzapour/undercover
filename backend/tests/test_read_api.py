from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from backend import db
from backend.main import app


def _client(monkeypatch, tmp_path) -> TestClient:
    monkeypatch.setenv("UNDERCOVER_DB_PATH", str(tmp_path / "test.db"))
    return TestClient(app)


def test_seed_is_idempotent(monkeypatch, tmp_path):
    monkeypatch.setenv("UNDERCOVER_DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.init_db()
    client = TestClient(app)
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert claims[0]["claim_id"] == "CLM-1001"
    assert all(c["status"] == "waiting" for c in claims)


def test_read_endpoints(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)

    claim = client.get("/api/claims/CLM-1001")
    assert claim.status_code == 200
    claim_data = claim.json()
    assert claim_data["claim_id"] == "CLM-1001"
    assert claim_data["customer_name"] == "Maya Patel"
    assert len(claim_data["items"]) == 3
    assert len(claim_data["documents"]) == 4
    assert claim_data["steps"] == []

    policy = client.get("/api/policies/POL-2001")
    assert policy.status_code == 200
    policy_data = policy.json()
    assert policy_data["plan"] == "premium"
    assert policy_data["plan_details"]["trip_delay_max"] == 800.0
    assert policy_data["trip"]["destination"] == "Rome, Italy"

    customer = client.get("/api/customers/CUS-3001")
    assert customer.status_code == 200
    customer_data = customer.json()
    assert customer_data["name"] == "Maya Patel"
    assert len(customer_data["previous_claims"]) == 1

    wording = client.get("/api/policy-wording")
    assert wording.status_code == 200
    assert wording.json()["version"] == "2026.1"
    assert "Trip Delay" in wording.json()["content"]

    instructions = client.get("/api/instructions")
    assert instructions.status_code == 200
    assert "UnderCover Agent" in instructions.json()["instructions"]

    handlers = client.get("/api/handlers")
    assert handlers.status_code == 200
    assert len(handlers.json()) == 3
    assert handlers.json()[0]["handler_id"] == "HND-01"


def test_not_found_responses(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    assert client.get("/api/claims/CLM-9999").status_code == 404
    assert client.get("/api/policies/POL-9999").status_code == 404
    assert client.get("/api/customers/CUS-9999").status_code == 404


def test_openapi_route_standards():
    schema = app.openapi()
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        assert route.operation_id
        doc = (route.endpoint.__doc__ or "").strip()
        assert doc
        assert "\n" not in doc

    for path_item in schema["paths"].values():
        for operation in path_item.values():
            for param in operation.get("parameters", []):
                assert param.get("required") is True
