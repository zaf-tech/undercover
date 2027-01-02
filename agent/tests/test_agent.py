import inspect
import runpy
import sys

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import SecretStr

import agent.__main__ as cli
from agent import main
from backend import db
from backend.main import app


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture(autouse=True)
def fresh_backend(tmp_path, monkeypatch):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "test.db"))
    db.init_db()
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    monkeypatch.setattr(cli, "backend", lambda: TestClient(app))


def tool_call(name, args, call_id):
    return {"name": name, "args": args, "id": call_id}


def script(claim_id, payout, final):
    return [
        AIMessage(
            content="I'll read the claim, the policy and the wording.",
            tool_calls=[
                tool_call("get_claim", {"claim_id": claim_id}, "1"),
                tool_call("get_policy", {"policy_id": "POL-2001"}, "2"),
                tool_call("get_customer_history", {"customer_id": "CUS-3001"}, "3"),
                tool_call("get_policy_wording", {}, "4"),
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                tool_call(
                    "record_decision",
                    {
                        "claim_id": claim_id,
                        "decision": "approve",
                        "payout": payout,
                        "reasons": "The delay is covered.",
                        "policy_section": "3. Trip Delay",
                    },
                    "5",
                )
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                tool_call("pay_claim", {"claim_id": claim_id, "amount": payout}, "6")
            ],
        ),
        AIMessage(content=final),
    ]


def claim(claim_id):
    return TestClient(app).get(f"/api/claims/{claim_id}").json()


def steps(claim_id):
    return TestClient(app).get(f"/api/claims/{claim_id}/steps").json()


def test_run_decides_and_pays_a_claim():
    stub = StubModel(messages=iter(script("CLM-1001", 420.0, "Approved, $420.00.")))
    assert main.run("CLM-1001", "thread-1", stub) == "Approved, $420.00."
    result = claim("CLM-1001")
    assert result["status"] == "decided"
    assert result["decision"]["payout"] == 420.0
    assert result["payment"]["amount"] == 420.0
    kinds = [s["kind"] for s in steps("CLM-1001")]
    assert kinds[:5] == ["thought", "tool_call", "tool_call", "tool_call", "tool_call"]
    assert "tool_result" in kinds
    texts = [s["text"] for s in steps("CLM-1001")]
    assert "get_claim(claim_id=CLM-1001)" in texts
    assert texts[-1] == "Approved, $420.00."


def test_payment_over_the_limit_is_refused_until_sign_off():
    stub = StubModel(messages=iter(script("CLM-1001", 1500.0, "Waiting for sign-off.")))
    main.run("CLM-1001", "thread-2", stub)
    result = claim("CLM-1001")
    assert result["status"] == "awaiting_signoff"
    assert result["payment"] is None
    assert any(
        "needs a handler's sign-off" in s["text"]
        for s in steps("CLM-1001")
        if s["kind"] == "tool_result"
    )


def test_tools_return_errors_as_text():
    assert main.get_claim.invoke({"claim_id": "CLM-0000"}) == (
        "Error 404: No claim_id CLM-0000"
    )


def test_policy_wording_is_plain_text():
    assert main.get_policy_wording.invoke({}).startswith("# UnderCover Travel")


def test_long_tool_results_are_shortened():
    message = ToolMessage(
        content="x" * 500, name="get_policy_wording", tool_call_id="1"
    )
    [(kind, text)] = main.describe(message)
    assert kind == "tool_result"
    assert text == "get_policy_wording: " + "x" * main.RESULT_PREVIEW + "..."


def test_the_agent_reaches_nothing_but_the_backend():
    assert [t.name for t in main.TOOLS] == [
        "get_claim",
        "get_policy",
        "get_customer_history",
        "get_policy_wording",
        "record_decision",
        "pay_claim",
    ]
    source = inspect.getsource(main) + inspect.getsource(cli)
    for reach in ["data/", "evals", "open(", "Path(", "sqlite"]:
        assert reach not in source


def test_cli_works_waiting_claims_in_queue_order(monkeypatch, capsys):
    worked = []
    monkeypatch.setattr(cli, "run", lambda claim_id, thread_id: worked.append(claim_id))
    TestClient(app).post("/api/claims/CLM-1002/start")
    stub = StubModel(messages=iter(script("CLM-1001", 420.0, "Approved.")))
    main.run("CLM-1001", "thread-3", stub)
    cli.main([])
    assert worked == [f"CLM-{n}" for n in range(1003, 1026)]
    assert "23 claims waiting" in capsys.readouterr().out


def test_cli_works_one_claim_and_skips_decided_ones(monkeypatch, capsys):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    stub = StubModel(messages=iter(script("CLM-1001", 420.0, "Approved, $420.00.")))
    monkeypatch.setattr(main, "model", lambda: stub)
    cli.main(["CLM-1001"])
    cli.main(["CLM-1001", "CLM-0000"])
    out = capsys.readouterr().out
    assert "CLM-1001: Approved, $420.00." in out
    assert "CLM-1001: decided, so skipped" in out
    assert "CLM-0000: not found, so skipped" in out


def test_cli_entry_point(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["agent", "CLM-0000"])
    monkeypatch.delitem(sys.modules, "agent.__main__")
    monkeypatch.setattr("agent.main.backend", lambda: TestClient(app))
    runpy.run_module("agent", run_name="__main__")
    assert "CLM-0000: not found, so skipped" in capsys.readouterr().out


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.delenv("MODEL_BASE_URL", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"


def test_model_on_another_server(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-key")
    monkeypatch.setenv("MODEL_NAME", "Qwen/Qwen3.8-27B-FP8")
    monkeypatch.setenv("MODEL_BASE_URL", "http://localhost:9000/v1")
    monkeypatch.setenv("MODEL_API_KEY", "server-key")
    llm = main.model()
    assert llm.openai_api_base == "http://localhost:9000/v1"
    assert isinstance(llm.openai_api_key, SecretStr)
    assert llm.openai_api_key.get_secret_value() == "server-key"
