import json

from backend import db


def decide(client, claim_id, decision="approve", payout=300.0):
    client.post(f"/api/claims/{claim_id}/start")
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reasons": "The delay is covered.",
            "policy_section": "3. Trip Delay",
        },
    )


def status(client, claim_id):
    return client.get(f"/api/claims/{claim_id}").json()["status"]


def test_start_claim(client):
    response = client.post("/api/claims/CLM-1001/start")
    assert response.json() == {"claim_id": "CLM-1001", "status": "in_progress"}
    assert status(client, "CLM-1001") == "in_progress"
    assert client.post("/api/claims/CLM-1001/start").status_code == 200


def test_start_a_decided_claim(client):
    decide(client, "CLM-1001")
    response = client.post("/api/claims/CLM-1001/start")
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is decided, so it cannot be started"


def test_start_unknown_claim(client):
    assert client.post("/api/claims/CLM-0000/start").status_code == 404


def test_steps(client):
    client.post(
        "/api/claims/CLM-1001/steps",
        json={"kind": "tool_call", "text": "get_claim(CLM-1001)"},
    )
    client.post(
        "/api/claims/CLM-1001/steps", json={"kind": "thought", "text": "Covered."}
    )
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [(s["kind"], s["text"]) for s in steps] == [
        ("tool_call", "get_claim(CLM-1001)"),
        ("thought", "Covered."),
    ]
    assert client.get("/api/claims/CLM-1002/steps").json() == []


def test_step_kind_is_checked(client):
    response = client.post(
        "/api/claims/CLM-1001/steps", json={"kind": "shout", "text": "Hello"}
    )
    assert response.status_code == 422


def test_decision_under_the_limit_is_decided(client):
    response = decide(client, "CLM-1001", payout=300.0)
    assert response.json() == {"claim_id": "CLM-1001", "status": "decided"}
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["decision"]["payout"] == 300.0
    assert claim["decision"]["policy_section"] == "3. Trip Delay"
    queue = client.get("/api/claims").json()
    assert (queue[0]["decision"], queue[0]["payout"]) == ("approve", 300.0)


def test_decision_over_the_limit_waits_for_sign_off(client):
    response = decide(client, "CLM-1001", payout=1200.0).json()
    assert response["status"] == "awaiting_signoff"
    assert "sign-off" in response["note"]
    assert status(client, "CLM-1001") == "awaiting_signoff"


def test_decline_and_refer_are_decided(client):
    assert decide(client, "CLM-1001", "decline", 0).json()["status"] == "decided"
    assert decide(client, "CLM-1002", "refer", 0).json()["status"] == "decided"


def test_decline_with_a_payout(client):
    response = decide(client, "CLM-1001", "decline", 50.0)
    assert response.status_code == 422
    assert status(client, "CLM-1001") == "in_progress"


def test_decision_needs_a_claim_in_progress(client):
    response = client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "decline",
            "payout": 0,
            "reasons": "Not covered.",
            "policy_section": "9. General exclusions",
        },
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is waiting, not in progress"


def test_pay_under_the_limit(client):
    decide(client, "CLM-1001", payout=300.0)
    response = client.post("/api/claims/CLM-1001/payment", json={"amount": 300.0})
    assert response.status_code == 200
    assert client.get("/api/claims/CLM-1001").json()["payment"]["amount"] == 300.0
    again = client.post("/api/claims/CLM-1001/payment", json={"amount": 300.0})
    assert again.status_code == 409
    assert again.json()["detail"] == "CLM-1001 has already been paid"


def test_payment_over_the_limit_is_blocked_until_sign_off(client):
    decide(client, "CLM-1001", payout=1200.0)
    blocked = client.post("/api/claims/CLM-1001/payment", json={"amount": 1200.0})
    assert blocked.status_code == 409
    assert blocked.json()["detail"] == (
        "A payout over $1,000.00 needs a handler's sign-off before it is paid"
    )
    assert client.get("/api/claims/CLM-1001").json()["payment"] is None

    signed = client.post("/api/claims/CLM-1001/signoff", json={"handler_id": "HND-01"})
    assert signed.json()["status"] == "decided"
    paid = client.post("/api/claims/CLM-1001/payment", json={"amount": 1200.0})
    assert paid.status_code == 200
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["signoff"]["handler_id"] == "HND-01"
    assert claim["signoff"]["handler_name"] == "Dana Whitfield"
    assert claim["payment"]["amount"] == 1200.0


def test_pay_a_different_amount(client):
    decide(client, "CLM-1001", payout=300.0)
    response = client.post("/api/claims/CLM-1001/payment", json={"amount": 420.0})
    assert response.status_code == 409
    assert (
        response.json()["detail"] == "The amount must be the approved payout, $300.00"
    )


def test_pay_declined_referred_and_undecided_claims(client):
    decide(client, "CLM-1001", "decline", 0)
    decide(client, "CLM-1002", "refer", 0)
    for claim_id in ["CLM-1001", "CLM-1002", "CLM-1003"]:
        response = client.post(f"/api/claims/{claim_id}/payment", json={"amount": 0})
        assert response.status_code == 409
        assert response.json()["detail"] == "Only an approved claim can be paid"


def test_sign_off_by_an_unknown_handler(client):
    decide(client, "CLM-1001", payout=1200.0)
    response = client.post(
        "/api/claims/CLM-1001/signoff", json={"handler_id": "HND-99"}
    )
    assert response.status_code == 404
    assert status(client, "CLM-1001") == "awaiting_signoff"


def test_sign_off_a_claim_that_is_not_waiting(client):
    decide(client, "CLM-1001", payout=300.0)
    response = client.post(
        "/api/claims/CLM-1001/signoff", json={"handler_id": "HND-01"}
    )
    assert response.status_code == 409


def test_sign_off_by_a_handler_without_authority(client):
    conn = db.connect()
    with conn:
        conn.execute(
            "INSERT INTO handlers VALUES (?, ?)",
            (
                "HND-09",
                json.dumps(
                    {
                        "handler_id": "HND-09",
                        "name": "Trainee",
                        "can_approve_over_limit": False,
                    }
                ),
            ),
        )
    conn.close()
    decide(client, "CLM-1001", payout=1200.0)
    response = client.post(
        "/api/claims/CLM-1001/signoff", json={"handler_id": "HND-09"}
    )
    assert response.status_code == 403
