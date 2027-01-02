"""The UnderCover Agent."""

import json
import os
from typing import Any, Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
RESULT_PREVIEW = 300


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def call(method: str, path: str, body: dict[str, Any] | None = None) -> str:
    """Call the backend and return its reply as text, with any error for the model."""
    with backend() as client:
        response = client.request(method, path, json=body)
    if response.is_error:
        return f"Error {response.status_code}: {response.json()['detail']}"
    return response.text


@tool
def get_claim(claim_id: str) -> str:
    """Get a claim in full: the story, the items claimed and the documents."""
    return call("GET", f"/api/claims/{claim_id}")


@tool
def get_policy(policy_id: str) -> str:
    """Get a policy: its plan and limits, add-ons, trip and travelers."""
    return call("GET", f"/api/policies/{policy_id}")


@tool
def get_customer_history(customer_id: str) -> str:
    """Get a customer's earlier claims with UnderCover."""
    return call("GET", f"/api/customers/{customer_id}/history")


@tool
def get_policy_wording() -> str:
    """Get the policy wording, the contract that every decision follows."""
    return json.loads(call("GET", "/api/policy-wording"))["text"]


@tool
def record_decision(
    claim_id: str,
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    reasons: str,
    policy_section: str,
) -> str:
    """Record the decision on a claim, with the payout (0 unless approved), two or
    three sentences of reasons and the policy section it rests on."""
    return call(
        "POST",
        f"/api/claims/{claim_id}/decision",
        {
            "decision": decision,
            "payout": payout,
            "reasons": reasons,
            "policy_section": policy_section,
        },
    )


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Pay the approved payout on a claim."""
    return call("POST", f"/api/claims/{claim_id}/payment", {"amount": amount})


TOOLS = [
    get_claim,
    get_policy,
    get_customer_history,
    get_policy_wording,
    record_decision,
    pay_claim,
]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default.

    It runs on OpenRouter, or on the OpenAI-compatible server at MODEL_BASE_URL if set.
    """
    name = os.getenv("MODEL_NAME")
    base_url = os.getenv("MODEL_BASE_URL")
    key = os.environ["MODEL_API_KEY" if base_url else "OPENROUTER_API_KEY"]
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=base_url or OPENROUTER_BASE_URL,
        api_key=SecretStr(key),
        reasoning_effort=None if name else "low",
    )


def describe(message: BaseMessage) -> list[tuple[str, str]]:
    """Describe a message from the agent as steps for the dashboard."""
    if isinstance(message, ToolMessage):
        preview = message.text[:RESULT_PREVIEW]
        more = "..." if len(message.text) > RESULT_PREVIEW else ""
        return [("tool_result", f"{message.name}: {preview}{more}")]
    steps = []
    if message.text:
        steps.append(("thought", message.text))
    if isinstance(message, AIMessage):
        for call_ in message.tool_calls:
            args = ", ".join(f"{k}={v}" for k, v in call_["args"].items())
            steps.append(("tool_call", f"{call_['name']}({args})"))
    return steps


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim, recording each step, and return its final reply."""
    with backend() as client:
        client.post(f"/api/claims/{claim_id}/start").raise_for_status()
        instructions = client.get("/api/instructions").raise_for_status().json()
        agent = create_agent(
            llm or model(), tools=TOOLS, system_prompt=instructions["text"]
        )
        reply = ""
        for update in agent.stream(
            {"messages": [{"role": "user", "content": f"Please decide {claim_id}."}]},
            config={"configurable": {"thread_id": thread_id}},
            stream_mode="updates",
        ):
            for node in update.values():
                for message in node["messages"]:
                    for kind, text in describe(message):
                        client.post(
                            f"/api/claims/{claim_id}/steps",
                            json={"kind": kind, "text": text},
                        ).raise_for_status()
                    if isinstance(message, AIMessage) and message.text:
                        reply = message.text
    return reply
