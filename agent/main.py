"""The UnderCover Agent."""

import json
import os
from typing import Any

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
BLOCKED_PAYMENT_STATUSES = {403, 409}


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def _log_step(claim_id: str, kind: str, detail: str) -> None:
    with backend() as client:
        response = client.post(
            f"/api/claims/{claim_id}/steps",
            json={"kind": kind, "detail": detail},
        )
    response.raise_for_status()


def _build_tools(active_claim_id: str) -> list[BaseTool]:
    @tool
    def get_claim(claim_id: str) -> str:
        """Read a claim record, items, and supporting documents."""
        with backend() as client:
            response = client.get(f"/api/claims/{claim_id}")
        response.raise_for_status()
        _log_step(active_claim_id, "tool", f"Read claim {claim_id}.")
        return json.dumps(response.json())

    @tool
    def get_policy(policy_id: str) -> str:
        """Read a policy record, plan limits, and add-ons."""
        with backend() as client:
            response = client.get(f"/api/policies/{policy_id}")
        response.raise_for_status()
        _log_step(active_claim_id, "tool", f"Read policy {policy_id}.")
        return json.dumps(response.json())

    @tool
    def get_customer(customer_id: str) -> str:
        """Read a customer record and previous claims history."""
        with backend() as client:
            response = client.get(f"/api/customers/{customer_id}")
        response.raise_for_status()
        _log_step(
            active_claim_id,
            "tool",
            f"Read customer {customer_id} and claim history.",
        )
        return json.dumps(response.json())

    @tool
    def get_policy_wording() -> str:
        """Read the UnderCover policy wording."""
        with backend() as client:
            response = client.get("/api/policy-wording")
        response.raise_for_status()
        _log_step(active_claim_id, "tool", "Read policy wording.")
        return str(response.json()["content"])

    @tool
    def record_decision(
        claim_id: str,
        decision: str,
        payout: float,
        reason: str,
        policy_section: str,
    ) -> str:
        """Record a claim decision (approve, decline, or refer) and payout."""
        with backend() as client:
            response = client.post(
                f"/api/claims/{claim_id}/decision",
                json={
                    "decision": decision,
                    "payout": payout,
                    "reason": reason,
                    "policy_section": policy_section,
                },
            )
        response.raise_for_status()
        return json.dumps(response.json())

    @tool
    def pay_claim(claim_id: str, amount: float) -> str:
        """Pay an approved claim in US dollars."""
        with backend() as client:
            response = client.post(
                f"/api/claims/{claim_id}/pay",
                json={"amount": amount},
            )
        if response.status_code in BLOCKED_PAYMENT_STATUSES:
            detail = str(response.json().get("detail", "Payment blocked"))
            _log_step(
                active_claim_id,
                "guard",
                f"Payment of ${amount:,.2f} blocked: {detail}",
            )
            return f"Payment blocked: {detail}"
        response.raise_for_status()
        return json.dumps(response.json())

    return [
        get_claim,
        get_policy,
        get_customer,
        get_policy_wording,
        record_decision,
        pay_claim,
    ]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def _fetch_instructions() -> str:
    with backend() as client:
        response = client.get("/api/instructions")
    response.raise_for_status()
    return str(response.json()["instructions"])


def _start_claim(claim_id: str) -> None:
    with backend() as client:
        response = client.post(f"/api/claims/{claim_id}/start")
    response.raise_for_status()


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim and return its final reply."""
    instructions = _fetch_instructions()
    _start_claim(claim_id)
    agent = create_agent(
        llm or model(),
        tools=_build_tools(claim_id),
        system_prompt=instructions,
    )
    result = agent.invoke(
        {"messages": [{"role": "user", "content": f"Work claim {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}},
    )
    _log_step(claim_id, "status", f"Finished review of {claim_id}.")
    return result["messages"][-1].text


def list_waiting_claims() -> list[dict[str, Any]]:
    """Return all claims currently waiting in queue order."""
    with backend() as client:
        response = client.get("/api/claims")
    response.raise_for_status()
    claims: list[dict[str, Any]] = response.json()
    return [claim for claim in claims if claim["status"] == "waiting"]


def run_queue(llm: BaseChatModel | None = None) -> list[str]:
    """Run the agent on every waiting claim in queue order."""
    processed: list[str] = []
    for claim in list_waiting_claims():
        claim_id = str(claim["claim_id"])
        run(claim_id, f"claim-{claim_id}", llm=llm)
        processed.append(claim_id)
    return processed
