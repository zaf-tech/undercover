import json
import runpy
import sqlite3

from backend import db

QUEUE_IDS = [claim["claim_id"] for claim in db.load("claims.json")]


def test_queue_in_order_and_waiting(client):
    claims = client.get("/api/claims").json()
    assert [c["claim_id"] for c in claims] == QUEUE_IDS
    assert len(claims) == 25
    assert {c["status"] for c in claims} == {"waiting"}
    assert claims[0]["customer_name"] == "Maya Patel"
    assert claims[0]["decision"] is None


def test_only_the_queue_reaches_the_database(client, tmp_path):
    client.get("/api/health")
    conn = sqlite3.connect(tmp_path / "test.db")
    ids = [r[0] for r in conn.execute("SELECT claim_id FROM claims ORDER BY position")]
    conn.close()
    assert ids == QUEUE_IDS
    assert "CLM-1901" not in ids
    assert all("/" not in name for name in db.SEED_FILES)


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["amount_claimed"] == 420.0
    assert claim["status"] == "waiting"
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert claim["documents"][0]["type"] == "carrier_report"
    assert claim["decision"] is None
    assert claim["signoff"] is None
    assert claim["payment"] is None


def test_unknown_claim(client):
    response = client.get("/api/claims/CLM-0000")
    assert response.status_code == 404
    assert response.json()["detail"] == "No claim_id CLM-0000"


def test_get_policy(client):
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"] == "premium"
    assert policy["plan_limits"]["trip_delay_max"] == 800.0
    assert policy["deductible_applies_to"] == ["baggage", "emergency_medical"]
    assert policy["add_on_details"] == []


def test_policy_add_ons(client):
    with_add_ons = next(p for p in db.load("policies.json") if p["add_ons"])
    policy = client.get(f"/api/policies/{with_add_ons['policy_id']}").json()
    assert [a["add_on"] for a in policy["add_on_details"]] == with_add_ons["add_ons"]


def test_customer_history_has_no_contact_details(client):
    history = client.get("/api/customers/CUS-3001/history").json()
    assert history["previous_claims"][0]["claim_id"] == "CLM-0412"
    assert "email" not in json.dumps(history)
    assert "phone" not in history


def test_policy_wording(client):
    wording = client.get("/api/policy-wording").json()
    assert wording["version"] == "2026.1"
    for section in range(1, 13):
        assert f"\n## {section}. " in wording["text"]


def test_handlers(client):
    handlers = client.get("/api/handlers").json()
    assert [h["name"] for h in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
        "Priya Raman",
    ]


def test_every_operation_is_documented_with_no_optional_inputs(client):
    spec = client.get("/openapi.json").json()
    schemas = spec["components"]["schemas"]
    for path in spec["paths"].values():
        for operation in path.values():
            assert operation["operationId"]
            assert operation["summary"]
            assert "\n" not in operation["description"].strip()
            assert all(p["required"] for p in operation.get("parameters", []))
            body = operation.get("requestBody")
            if body:
                assert body["required"]
                ref = body["content"]["application/json"]["schema"]["$ref"]
                schema = schemas[ref.split("/")[-1]]
                assert set(schema["properties"]) == set(schema["required"])


def test_seed_resets_the_database(client, capsys):
    conn = db.connect()
    with conn:
        conn.execute("UPDATE claims SET status = 'decided'")
    conn.close()
    runpy.run_module("backend.seed", run_name="__main__")
    assert "Reset" in capsys.readouterr().out
    assert {c["status"] for c in client.get("/api/claims").json()} == {"waiting"}


def test_instructions(client):
    text = client.get("/api/instructions").json()["text"]
    assert text.startswith("You are the UnderCover Agent.")
    assert "record_decision" in text
