"""The UnderCover backend."""

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend import db

app = FastAPI(title="UnderCover")
PAYOUT_TOLERANCE = 0.01


class StepRequest(BaseModel):
    kind: str
    detail: str


class DecisionRequest(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float
    reason: str
    policy_section: str


class PayRequest(BaseModel):
    amount: float


class SignOffRequest(BaseModel):
    handler_id: str


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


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


def _fetch_claim_row(conn: sqlite3.Connection, claim_id: str) -> Any:
    row = conn.execute(
        """SELECT c.*, cu.name AS customer_name
           FROM claims c
           JOIN customers cu ON cu.customer_id = c.customer_id
           WHERE c.claim_id = ?""",
        (claim_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found")
    return row


def _fetch_claim_detail(conn: sqlite3.Connection, claim_id: str) -> dict[str, Any]:
    row = _fetch_claim_row(conn, claim_id)
    steps = conn.execute(
        """SELECT id, kind, detail, created_at
           FROM claim_steps
           WHERE claim_id = ?
           ORDER BY id ASC""",
        (claim_id,),
    ).fetchall()
    return _serialize_claim_detail(row, steps)


def _insert_step(
    conn: sqlite3.Connection, claim_id: str, kind: str, detail: str
) -> dict[str, Any]:
    created_at = _now_iso()
    cursor = conn.execute(
        """INSERT INTO claim_steps (claim_id, kind, detail, created_at)
           VALUES (?, ?, ?, ?)""",
        (claim_id, kind, detail, created_at),
    )
    return {
        "id": cursor.lastrowid,
        "kind": kind,
        "detail": detail,
        "created_at": created_at,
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
        return _fetch_claim_detail(conn, claim_id)


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str) -> dict[str, Any]:
    """Mark a claim as in progress and log the start step."""
    with db.connect() as conn:
        _fetch_claim_row(conn, claim_id)
        conn.execute(
            "UPDATE claims SET status = 'in_progress' WHERE claim_id = ?",
            (claim_id,),
        )
        _insert_step(conn, claim_id, "status", "Started working on claim.")
        conn.commit()
        return _fetch_claim_detail(conn, claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="add_claim_step")
def add_claim_step(claim_id: str, body: StepRequest) -> dict[str, Any]:
    """Append a step to a claim's activity log."""
    with db.connect() as conn:
        _fetch_claim_row(conn, claim_id)
        step = _insert_step(conn, claim_id, body.kind, body.detail)
        conn.commit()
        return step


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, body: DecisionRequest) -> dict[str, Any]:
    """Record the agent's decision, payout, explanation, and policy section."""
    if body.payout < 0:
        raise HTTPException(status_code=400, detail="Payout cannot be negative")
    if body.decision != "approve" and body.payout != 0:
        raise HTTPException(
            status_code=400,
            detail="Only approved claims can have a non-zero payout",
        )

    with db.connect() as conn:
        _fetch_claim_row(conn, claim_id)
        limit = db.get_payout_approval_limit(conn)
        needs_sign_off = body.decision == "approve" and body.payout > limit
        status = "waiting_for_sign_off" if needs_sign_off else "decided"
        conn.execute(
            """UPDATE claims
               SET status = ?, decision = ?, payout = ?, reason = ?,
                   policy_section = ?, paid_amount = NULL, paid_at = NULL,
                   signed_off_by = NULL, signed_off_at = NULL
               WHERE claim_id = ?""",
            (
                status,
                body.decision,
                body.payout,
                body.reason,
                body.policy_section,
                claim_id,
            ),
        )
        detail = f"Recorded decision: {body.decision} (${body.payout:,.2f}). " + (
            "Waiting for handler sign-off." if needs_sign_off else "Ready to settle."
        )
        _insert_step(conn, claim_id, "decision", detail)
        conn.commit()
        return _fetch_claim_detail(conn, claim_id)


@app.post("/api/claims/{claim_id}/pay", operation_id="pay_claim")
def pay_claim(claim_id: str, body: PayRequest) -> dict[str, Any]:
    """Pay an approved claim, blocking payouts over the limit without sign-off."""
    with db.connect() as conn:
        row = _fetch_claim_row(conn, claim_id)
        if row["decision"] != "approve":
            raise HTTPException(
                status_code=403, detail="Only approved claims can be paid"
            )
        approved_payout = float(row["payout"] or 0.0)
        if body.amount <= 0 or abs(body.amount - approved_payout) > PAYOUT_TOLERANCE:
            raise HTTPException(
                status_code=403,
                detail="Payment amount must match the approved payout",
            )
        limit = db.get_payout_approval_limit(conn)
        if body.amount > limit and not row["signed_off_by"]:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Payouts over ${limit:,.2f} require handler sign-off "
                    "before payment"
                ),
            )
        if row["paid_amount"] is not None:
            raise HTTPException(status_code=409, detail="Claim has already been paid")

        paid_at = _now_iso()
        conn.execute(
            """UPDATE claims
               SET paid_amount = ?, paid_at = ?, status = 'decided'
               WHERE claim_id = ?""",
            (body.amount, paid_at, claim_id),
        )
        _insert_step(conn, claim_id, "payment", f"Paid ${body.amount:,.2f}.")
        conn.commit()
        return _fetch_claim_detail(conn, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, body: SignOffRequest) -> dict[str, Any]:
    """Record a handler's sign-off on an over-limit claim and release payment."""
    with db.connect() as conn:
        row = _fetch_claim_row(conn, claim_id)
        if row["status"] != "waiting_for_sign_off":
            raise HTTPException(
                status_code=409,
                detail="Claim is not waiting for sign-off",
            )
        handler = conn.execute(
            """SELECT name FROM handlers
               WHERE handler_id = ? AND can_approve_over_limit = 1""",
            (body.handler_id,),
        ).fetchone()
        if handler is None:
            raise HTTPException(
                status_code=404,
                detail=f"Handler {body.handler_id} not found",
            )

        now = _now_iso()
        payout = float(row["payout"])
        handler_name = str(handler["name"])
        conn.execute(
            """UPDATE claims
               SET signed_off_by = ?, signed_off_at = ?,
                   paid_amount = ?, paid_at = ?, status = 'decided'
               WHERE claim_id = ?""",
            (handler_name, now, payout, now, claim_id),
        )
        _insert_step(
            conn,
            claim_id,
            "sign_off",
            f"Signed off by {handler_name} and paid ${payout:,.2f}.",
        )
        conn.commit()
        return _fetch_claim_detail(conn, claim_id)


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
