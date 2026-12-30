"""SQLite storage and seed loader for UnderCover."""

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_DB_PATH = DATA_DIR / "undercover.db"

DEFAULT_INSTRUCTIONS = """You are the UnderCover Agent for UnderCover Travel Insurance.

For each claim assigned to you:
1. Read the claim using get_claim, the policy using get_policy, the customer's
   record and claim history using get_customer, and the policy wording using
   get_policy_wording.
2. Check the claim against the policy, its plan limits, add-ons, dates, and the
   policy wording.
3. Decide whether to approve, decline, or refer the claim:
   - Approve when the claim is covered and documented under the policy wording,
     and calculate the exact payout in US dollars (applying per-item limits,
     carrier or supplier deductions, deductibles, and plan maximums).
   - Decline when the claim is excluded or not covered by the policy wording
     (payout 0).
   - Refer when the claim needs human judgment or missing information before a
     final decision can be made (payout 0).
4. Record your decision with record_decision, including a clear explanation in
   two or three sentences and the relevant section of the policy wording.
5. If you approve the claim and the payout is $1,000.00 or less, pay it with
   pay_claim. If the payout is over $1,000.00, leave it waiting for a handler's
   sign-off.

All amounts are in US dollars. Base your decision only on the claim, policy,
customer record, and policy wording."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS handlers (
    handler_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    email TEXT NOT NULL,
    can_approve_over_limit INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    date_of_birth TEXT NOT NULL,
    address_json TEXT NOT NULL,
    customer_since TEXT NOT NULL,
    previous_claims_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policies (
    policy_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    plan TEXT NOT NULL,
    add_ons_json TEXT NOT NULL,
    purchased_on TEXT NOT NULL,
    sold_through TEXT NOT NULL,
    trip_json TEXT NOT NULL,
    travelers_json TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
    claim_id TEXT PRIMARY KEY,
    queue_order INTEGER NOT NULL,
    policy_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    claim_type TEXT NOT NULL,
    submitted_on TEXT NOT NULL,
    incident_date TEXT NOT NULL,
    incident_location TEXT NOT NULL,
    summary TEXT NOT NULL,
    story TEXT NOT NULL,
    items_json TEXT NOT NULL,
    amount_claimed REAL NOT NULL,
    documents_json TEXT NOT NULL,
    status TEXT NOT NULL,
    decision TEXT,
    payout REAL,
    reason TEXT,
    policy_section TEXT,
    paid_amount REAL,
    paid_at TEXT,
    signed_off_by TEXT,
    signed_off_at TEXT
);

CREATE TABLE IF NOT EXISTS claim_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def db_path() -> Path:
    """Return the active SQLite database path."""
    override = os.getenv("UNDERCOVER_DB_PATH")
    return Path(override) if override else DEFAULT_DB_PATH


def _load_json(filename: str) -> Any:
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


def _seed_data(conn: sqlite3.Connection) -> None:
    company = _load_json("company.json")
    plans = _load_json("plans.json")
    policy_wording = (DATA_DIR / "policy_wording.md").read_text(encoding="utf-8")

    settings_rows = [
        ("company", json.dumps(company)),
        ("plans", json.dumps(plans)),
        ("policy_wording", policy_wording),
        ("policy_wording_version", str(company["policy_wording_version"])),
        ("instructions", DEFAULT_INSTRUCTIONS),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
        settings_rows,
    )

    handlers = _load_json("handlers.json")
    conn.executemany(
        """INSERT OR IGNORE INTO handlers
           (handler_id, name, role, email, can_approve_over_limit)
           VALUES (?, ?, ?, ?, ?)""",
        [
            (
                h["handler_id"],
                h["name"],
                h["role"],
                h["email"],
                int(h["can_approve_over_limit"]),
            )
            for h in handlers
        ],
    )

    customers = _load_json("customers.json")
    conn.executemany(
        """INSERT OR IGNORE INTO customers
           (customer_id, name, email, phone, date_of_birth,
            address_json, customer_since, previous_claims_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                c["customer_id"],
                c["name"],
                c["email"],
                c["phone"],
                c["date_of_birth"],
                json.dumps(c["address"]),
                c["customer_since"],
                json.dumps(c["previous_claims"]),
            )
            for c in customers
        ],
    )

    policies = _load_json("policies.json")
    conn.executemany(
        """INSERT OR IGNORE INTO policies
           (policy_id, customer_id, plan, add_ons_json, purchased_on,
            sold_through, trip_json, travelers_json, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                p["policy_id"],
                p["customer_id"],
                p["plan"],
                json.dumps(p["add_ons"]),
                p["purchased_on"],
                p["sold_through"],
                json.dumps(p["trip"]),
                json.dumps(p["travelers"]),
                p["status"],
            )
            for p in policies
        ],
    )

    claims = _load_json("claims.json")
    conn.executemany(
        """INSERT OR IGNORE INTO claims
           (claim_id, queue_order, policy_id, customer_id, claim_type,
            submitted_on, incident_date, incident_location, summary, story,
            items_json, amount_claimed, documents_json, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                cl["claim_id"],
                idx,
                cl["policy_id"],
                cl["customer_id"],
                cl["claim_type"],
                cl["submitted_on"],
                cl["incident_date"],
                cl["incident_location"],
                cl["summary"],
                cl["story"],
                json.dumps(cl["items"]),
                float(cl["amount_claimed"]),
                json.dumps(cl["documents"]),
                "waiting",
            )
            for idx, cl in enumerate(claims)
        ],
    )


def init_db() -> None:
    """Create tables and seed UnderCover data idempotently."""
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)
        _seed_data(conn)
        conn.commit()


def connect() -> sqlite3.Connection:
    """Return a SQLite connection, initializing and seeding if needed."""
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='claims'"
    ).fetchone()
    if exists is None:
        conn.executescript(SCHEMA)
        _seed_data(conn)
        conn.commit()
    return conn


def get_setting(conn: sqlite3.Connection, key: str) -> str:
    """Fetch a required setting value by key."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row is None:
        raise KeyError(f"Setting not found: {key}")
    return str(row["value"])


def get_payout_approval_limit(conn: sqlite3.Connection) -> float:
    """Return the company payout approval limit in US dollars."""
    company = json.loads(get_setting(conn, "company"))
    return float(company["payout_approval_limit"])
