"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException

from backend import db


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.init_db()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


def get_db() -> Iterator[sqlite3.Connection]:
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


Db = Annotated[sqlite3.Connection, Depends(get_db)]


def record(conn: sqlite3.Connection, table: str, key: str, value: str) -> Any:
    """Return the JSON record with this key, or raise a 404."""
    row = conn.execute(
        f"SELECT record FROM {table} WHERE {key} = ?",  # noqa: S608
        (value,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"No {key} {value}")
    return json.loads(row["record"])


def document(conn: sqlite3.Connection, name: str) -> str:
    return conn.execute(
        "SELECT content FROM documents WHERE name = ?", (name,)
    ).fetchone()["content"]


def optional_row(
    conn: sqlite3.Connection, table: str, claim_id: str
) -> dict[str, Any] | None:
    row = conn.execute(
        f"SELECT * FROM {table} WHERE claim_id = ?",  # noqa: S608
        (claim_id,),
    ).fetchone()
    if row is None:
        return None
    fields = dict(row)
    del fields["claim_id"]
    return fields


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims(conn: Db) -> list[dict[str, Any]]:
    """List the claims queue in order, with where each claim stands."""
    rows = conn.execute(
        """SELECT c.claim_id, c.status, c.record, cu.record AS customer,
                  d.decision, d.payout
           FROM claims c
           JOIN customers cu ON cu.customer_id = json_extract(c.record, '$.customer_id')
           LEFT JOIN decisions d ON d.claim_id = c.claim_id
           ORDER BY c.position"""
    ).fetchall()
    queue = []
    for row in rows:
        claim = json.loads(row["record"])
        queue.append(
            {
                "claim_id": row["claim_id"],
                "status": row["status"],
                "claim_type": claim["claim_type"],
                "summary": claim["summary"],
                "customer_name": json.loads(row["customer"])["name"],
                "submitted_on": claim["submitted_on"],
                "amount_claimed": claim["amount_claimed"],
                "decision": row["decision"],
                "payout": row["payout"],
            }
        )
    return queue


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str, conn: Db) -> dict[str, Any]:
    """Get a claim in full, with its decision, sign-off and payment."""
    claim = record(conn, "claims", "claim_id", claim_id)
    customer = record(conn, "customers", "customer_id", claim["customer_id"])
    status = conn.execute(
        "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()["status"]
    return {
        **claim,
        "status": status,
        "customer_name": customer["name"],
        "decision": optional_row(conn, "decisions", claim_id),
        "signoff": optional_row(conn, "signoffs", claim_id),
        "payment": optional_row(conn, "payments", claim_id),
    }


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str, conn: Db) -> dict[str, Any]:
    """Get a policy with its plan's limits and the add-ons it includes."""
    policy = record(conn, "policies", "policy_id", policy_id)
    plans = json.loads(document(conn, "plans"))
    plan = next(p for p in plans["plans"] if p["plan"] == policy["plan"])
    return {
        **policy,
        "plan_limits": plan,
        "deductible_applies_to": plans["deductible_applies_to"],
        "add_on_details": [
            a for a in plans["add_ons"] if a["add_on"] in policy["add_ons"]
        ],
    }


@app.get("/api/customers/{customer_id}/history", operation_id="get_customer_history")
def get_customer_history(customer_id: str, conn: Db) -> dict[str, Any]:
    """Get a customer's earlier claims, without their contact details."""
    customer = record(conn, "customers", "customer_id", customer_id)
    return {
        "customer_id": customer_id,
        "customer_since": customer["customer_since"],
        "previous_claims": customer["previous_claims"],
    }


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording(conn: Db) -> dict[str, str]:
    """Get the policy wording, the contract that decisions follow."""
    company = json.loads(document(conn, "company"))
    return {
        "version": company["policy_wording_version"],
        "text": document(conn, "policy_wording"),
    }


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(conn: Db) -> list[dict[str, Any]]:
    """List the claims handlers."""
    rows = conn.execute("SELECT record FROM handlers ORDER BY handler_id").fetchall()
    return [json.loads(row["record"]) for row in rows]
