from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import __main__ as agent_cli
from agent import main
from backend.main import app


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def _use_test_backend(monkeypatch, tmp_path) -> TestClient:
    monkeypatch.setenv("UNDERCOVER_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    return TestClient(app)


def test_run_approve_and_pay(monkeypatch, tmp_path):
    client = _use_test_backend(monkeypatch, tmp_path)
    replies = [
        AIMessage(
            content="",
            tool_calls=[
                {"name": "get_claim", "args": {"claim_id": "CLM-1001"}, "id": "1"},
                {"name": "get_policy", "args": {"policy_id": "POL-2001"}, "id": "2"},
                {
                    "name": "get_customer",
                    "args": {"customer_id": "CUS-3001"},
                    "id": "3",
                },
                {"name": "get_policy_wording", "args": {}, "id": "4"},
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "record_decision",
                    "args": {
                        "claim_id": "CLM-1001",
                        "decision": "approve",
                        "payout": 420.0,
                        "reason": "Covered delay over 6 hours with full receipts.",
                        "policy_section": "Section 3. Trip Delay",
                    },
                    "id": "5",
                }
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "pay_claim",
                    "args": {"claim_id": "CLM-1001", "amount": 420.0},
                    "id": "6",
                }
            ],
        ),
        AIMessage(content="Approved and paid CLM-1001 for $420.00."),
    ]

    output = main.run("CLM-1001", "thread-1", StubModel(messages=iter(replies)))
    assert output == "Approved and paid CLM-1001 for $420.00."

    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["decision"] == "approve"
    assert claim["payout"] == 420.0
    assert claim["paid_amount"] == 420.0
    assert len(claim["steps"]) >= 6


def test_run_over_limit_payment_blocked(monkeypatch, tmp_path):
    client = _use_test_backend(monkeypatch, tmp_path)
    replies = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "record_decision",
                    "args": {
                        "claim_id": "CLM-1001",
                        "decision": "approve",
                        "payout": 1500.0,
                        "reason": "Approved for $1,500.00; requires sign-off.",
                        "policy_section": "Section 2. Trip Cancellation",
                    },
                    "id": "1",
                }
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "pay_claim",
                    "args": {"claim_id": "CLM-1001", "amount": 1500.0},
                    "id": "2",
                }
            ],
        ),
        AIMessage(content="Approved CLM-1001 for $1,500.00; waiting for sign-off."),
    ]

    output = main.run("CLM-1001", "thread-2", StubModel(messages=iter(replies)))
    assert "waiting for sign-off" in output.lower()

    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["paid_amount"] is None
    assert any(step["kind"] == "guard" for step in claim["steps"])


def test_run_decline_and_refer(monkeypatch, tmp_path):
    client = _use_test_backend(monkeypatch, tmp_path)
    decline_replies = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "record_decision",
                    "args": {
                        "claim_id": "CLM-1001",
                        "decision": "decline",
                        "payout": 0.0,
                        "reason": "Excluded under unattended belongings.",
                        "policy_section": "Section 5. Baggage and Personal Effects",
                    },
                    "id": "1",
                }
            ],
        ),
        AIMessage(content="Declined CLM-1001."),
    ]
    main.run("CLM-1001", "thread-3", StubModel(messages=iter(decline_replies)))
    assert client.get("/api/claims/CLM-1001").json()["decision"] == "decline"

    refer_replies = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "record_decision",
                    "args": {
                        "claim_id": "CLM-1002",
                        "decision": "refer",
                        "payout": 0.0,
                        "reason": "Needs handler review.",
                        "policy_section": "Section 5. Baggage and Personal Effects",
                    },
                    "id": "1",
                }
            ],
        ),
        AIMessage(content="Referred CLM-1002."),
    ]
    main.run("CLM-1002", "thread-4", StubModel(messages=iter(refer_replies)))
    assert client.get("/api/claims/CLM-1002").json()["decision"] == "refer"


def test_run_queue_and_cli(monkeypatch, tmp_path, capsys):
    _use_test_backend(monkeypatch, tmp_path)
    waiting = main.list_waiting_claims()
    assert len(waiting) == 25
    assert waiting[0]["claim_id"] == "CLM-1001"

    seen: list[str] = []

    def fake_run(claim_id: str, thread_id: str, llm=None) -> str:
        seen.append(claim_id)
        return f"Done {claim_id}"

    monkeypatch.setattr(main, "run", fake_run)
    monkeypatch.setattr(agent_cli, "run", fake_run)
    monkeypatch.setattr(
        main,
        "list_waiting_claims",
        lambda: [{"claim_id": "CLM-1001"}, {"claim_id": "CLM-1002"}],
    )

    assert main.run_queue() == ["CLM-1001", "CLM-1002"]
    assert seen == ["CLM-1001", "CLM-1002"]

    assert agent_cli.cli(["CLM-1001"]) == 0
    assert "CLM-1001: Done CLM-1001" in capsys.readouterr().out

    monkeypatch.setattr(agent_cli, "run_queue", lambda: ["CLM-1001", "CLM-1002"])
    assert agent_cli.cli([]) == 0
    assert "Processed 2 claim(s)." in capsys.readouterr().out


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
