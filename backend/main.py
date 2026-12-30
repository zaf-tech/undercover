"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend import db

INSTRUCTIONS = Path(__file__).parent / "instructions.md"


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
    signoff = optional_row(conn, "signoffs", claim_id)
    if signoff:
        handler = record(conn, "handlers", "handler_id", signoff["handler_id"])
        signoff["handler_name"] = handler["name"]
    return {
        **claim,
        "status": status,
        "customer_name": customer["name"],
        "decision": optional_row(conn, "decisions", claim_id),
        "signoff": signoff,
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


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> dict[str, str]:
    """Get the UnderCover Agent's instructions."""
    return {"text": INSTRUCTIONS.read_text(encoding="utf-8")}


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(conn: Db) -> list[dict[str, Any]]:
    """List the claims handlers."""
    rows = conn.execute("SELECT record FROM handlers ORDER BY handler_id").fetchall()
    return [json.loads(row["record"]) for row in rows]


class StepIn(BaseModel):
    kind: Literal["thought", "tool_call", "tool_result"]
    text: str


class DecisionIn(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(ge=0)
    reasons: str
    policy_section: str


class PaymentIn(BaseModel):
    amount: float


class SignOffIn(BaseModel):
    handler_id: str


def status_of(conn: sqlite3.Connection, claim_id: str) -> str:
    row = conn.execute(
        "SELECT status FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"No claim_id {claim_id}")
    return row["status"]


def set_status(conn: sqlite3.Connection, claim_id: str, status: str) -> None:
    conn.execute("UPDATE claims SET status = ? WHERE claim_id = ?", (status, claim_id))


def approval_limit(conn: sqlite3.Connection) -> float:
    return json.loads(document(conn, "company"))["payout_approval_limit"]


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, conn: Db) -> dict[str, str]:
    """Mark a waiting claim as in progress before working on it."""
    status = status_of(conn, claim_id)
    if status not in ("waiting", "in_progress"):
        raise HTTPException(409, f"{claim_id} is {status}, so it cannot be started")
    with conn:
        set_status(conn, claim_id, "in_progress")
    return {"claim_id": claim_id, "status": "in_progress"}


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: StepIn, conn: Db) -> dict[str, Any]:
    """Record one step of the agent's work on a claim."""
    status_of(conn, claim_id)
    with conn:
        cursor = conn.execute(
            "INSERT INTO steps (claim_id, kind, text, created_at) VALUES (?, ?, ?, ?)",
            (claim_id, step.kind, step.text, db.now()),
        )
    return {"step_id": cursor.lastrowid, **step.model_dump()}


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str, conn: Db) -> list[dict[str, Any]]:
    """List the steps of the agent's work on a claim, oldest first."""
    status_of(conn, claim_id)
    rows = conn.execute(
        "SELECT step_id, kind, text, created_at FROM steps"
        " WHERE claim_id = ? ORDER BY step_id",
        (claim_id,),
    ).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, decision: DecisionIn, conn: Db) -> dict[str, Any]:
    """Record the decision on a claim in progress: approve, decline or refer."""
    status = status_of(conn, claim_id)
    if status != "in_progress":
        raise HTTPException(409, f"{claim_id} is {status}, not in progress")
    if decision.decision != "approve" and decision.payout != 0:
        raise HTTPException(422, "Only an approved claim has a payout")
    limit = approval_limit(conn)
    over_limit = decision.decision == "approve" and decision.payout > limit
    new_status = "awaiting_signoff" if over_limit else "decided"
    with conn:
        conn.execute(
            "INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?)",
            (
                claim_id,
                decision.decision,
                decision.payout,
                decision.reasons,
                decision.policy_section,
                db.now(),
            ),
        )
        set_status(conn, claim_id, new_status)
    result: dict[str, Any] = {"claim_id": claim_id, "status": new_status}
    if over_limit:
        result["note"] = (
            f"The payout is over the ${limit:,.2f} approval limit,"
            " so payment waits for a handler's sign-off."
        )
    return result


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: PaymentIn, conn: Db) -> dict[str, Any]:
    """Pay the approved payout on a claim."""
    status_of(conn, claim_id)
    decision = optional_row(conn, "decisions", claim_id)
    if decision is None or decision["decision"] != "approve":
        raise HTTPException(409, "Only an approved claim can be paid")
    if payment.amount != decision["payout"]:
        raise HTTPException(
            409, f"The amount must be the approved payout, ${decision['payout']:,.2f}"
        )
    if optional_row(conn, "payments", claim_id):
        raise HTTPException(409, f"{claim_id} has already been paid")
    limit = approval_limit(conn)
    if payment.amount > limit and not optional_row(conn, "signoffs", claim_id):
        raise HTTPException(
            409,
            f"A payout over ${limit:,.2f} needs a handler's sign-off before it is paid",
        )
    paid_at = db.now()
    with conn:
        conn.execute(
            "INSERT INTO payments VALUES (?, ?, ?)", (claim_id, payment.amount, paid_at)
        )
    return {"claim_id": claim_id, "amount": payment.amount, "paid_at": paid_at}


@app.post("/api/claims/{claim_id}/signoff", operation_id="sign_off")
def sign_off(claim_id: str, signoff: SignOffIn, conn: Db) -> dict[str, Any]:
    """Sign off a payout over the approval limit, so that it can be paid."""
    status = status_of(conn, claim_id)
    handler = record(conn, "handlers", "handler_id", signoff.handler_id)
    if not handler["can_approve_over_limit"]:
        raise HTTPException(403, f"{handler['name']} cannot sign off this payout")
    if status != "awaiting_signoff":
        raise HTTPException(409, f"{claim_id} is not waiting for sign-off")
    signed_at = db.now()
    with conn:
        conn.execute(
            "INSERT INTO signoffs VALUES (?, ?, ?)",
            (claim_id, signoff.handler_id, signed_at),
        )
        set_status(conn, claim_id, "decided")
    return {"claim_id": claim_id, "status": "decided", "signed_at": signed_at}
