"""The UnderCover backend."""

import json
from typing import Any

from fastapi import FastAPI, HTTPException

from backend import db

app = FastAPI(title="UnderCover")


def _serialize_claim_summary(row: Any) -> dict[str, Any]:
    return {
        "claim_id": row["claim_id"],
        "policy_id": row["policy_id"],
        "customer_id": row["customer_id"],
        "customer_name": row["customer_name"],
        "claim_type": row["claim_type"],
        "submitted_on": row["submitted_on"],
        "incident_date": row["incident_date"],
        "summary": row["summary"],
        "amount_claimed": row["amount_claimed"],
        "status": row["status"],
        "decision": row["decision"],
        "payout": row["payout"],
        "paid_amount": row["paid_amount"],
    }


def _serialize_claim_detail(row: Any, steps: list[Any]) -> dict[str, Any]:
    return {
        "claim_id": row["claim_id"],
        "policy_id": row["policy_id"],
        "customer_id": row["customer_id"],
        "customer_name": row["customer_name"],
        "claim_type": row["claim_type"],
        "submitted_on": row["submitted_on"],
        "incident_date": row["incident_date"],
        "incident_location": row["incident_location"],
        "summary": row["summary"],
        "story": row["story"],
        "items": json.loads(row["items_json"]),
        "amount_claimed": row["amount_claimed"],
        "documents": json.loads(row["documents_json"]),
        "status": row["status"],
        "decision": row["decision"],
        "payout": row["payout"],
        "reason": row["reason"],
        "policy_section": row["policy_section"],
        "paid_amount": row["paid_amount"],
        "paid_at": row["paid_at"],
        "signed_off_by": row["signed_off_by"],
        "signed_off_at": row["signed_off_at"],
        "steps": [
            {
                "id": step["id"],
                "kind": step["kind"],
                "detail": step["detail"],
                "created_at": step["created_at"],
            }
            for step in steps
        ],
    }


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[dict[str, Any]]:
    """List all claims in queue order."""
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT c.*, cu.name AS customer_name
               FROM claims c
               JOIN customers cu ON cu.customer_id = c.customer_id
               ORDER BY c.queue_order ASC"""
        ).fetchall()
    return [_serialize_claim_summary(row) for row in rows]


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> dict[str, Any]:
    """Get a single claim with its documents, decision, and activity steps."""
    with db.connect() as conn:
        row = conn.execute(
            """SELECT c.*, cu.name AS customer_name
               FROM claims c
               JOIN customers cu ON cu.customer_id = c.customer_id
               WHERE c.claim_id = ?""",
            (claim_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found")
        steps = conn.execute(
            """SELECT id, kind, detail, created_at
               FROM claim_steps
               WHERE claim_id = ?
               ORDER BY id ASC""",
            (claim_id,),
        ).fetchall()
    return _serialize_claim_detail(row, steps)


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str) -> dict[str, Any]:
    """Get a policy together with its plan limits and add-on details."""
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM policies WHERE policy_id = ?",
            (policy_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Policy {policy_id} not found")
        plans_data = json.loads(db.get_setting(conn, "plans"))

    plan_details = next(p for p in plans_data["plans"] if p["plan"] == row["plan"])
    add_on_keys = set(json.loads(row["add_ons_json"]))
    add_on_details = [a for a in plans_data["add_ons"] if a["add_on"] in add_on_keys]
    return {
        "policy_id": row["policy_id"],
        "customer_id": row["customer_id"],
        "plan": row["plan"],
        "plan_details": plan_details,
        "deductible_applies_to": plans_data["deductible_applies_to"],
        "add_ons": json.loads(row["add_ons_json"]),
        "add_on_details": add_on_details,
        "purchased_on": row["purchased_on"],
        "sold_through": row["sold_through"],
        "trip": json.loads(row["trip_json"]),
        "travelers": json.loads(row["travelers_json"]),
        "status": row["status"],
    }


@app.get("/api/customers/{customer_id}", operation_id="get_customer")
def get_customer(customer_id: str) -> dict[str, Any]:
    """Get a customer record and previous claims history."""
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM customers WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")
    return {
        "customer_id": row["customer_id"],
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"],
        "date_of_birth": row["date_of_birth"],
        "address": json.loads(row["address_json"]),
        "customer_since": row["customer_since"],
        "previous_claims": json.loads(row["previous_claims_json"]),
    }


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> dict[str, str]:
    """Get the UnderCover policy wording text and version."""
    with db.connect() as conn:
        content = db.get_setting(conn, "policy_wording")
        version = db.get_setting(conn, "policy_wording_version")
    return {"version": version, "content": content}


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> dict[str, str]:
    """Get the read-only instructions for the UnderCover Agent."""
    with db.connect() as conn:
        instructions = db.get_setting(conn, "instructions")
    return {"instructions": instructions}


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[dict[str, Any]]:
    """List the UnderCover claims handlers."""
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM handlers ORDER BY handler_id ASC").fetchall()
    return [
        {
            "handler_id": row["handler_id"],
            "name": row["name"],
            "role": row["role"],
            "email": row["email"],
            "can_approve_over_limit": bool(row["can_approve_over_limit"]),
        }
        for row in rows
    ]
