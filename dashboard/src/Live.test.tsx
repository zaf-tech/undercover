import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { ClaimPage } from "./ClaimPage";
import { POLL_MS } from "./hooks";
import { claim, handlers, policy, steps, stubApi } from "./testing";

beforeEach(() => {
  window.location.hash = "";
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const approval = {
  decision: "approve" as const,
  payout: 1200,
  reasons: "The bag was lost by the carrier.",
  policy_section: "5. Baggage and Personal Effects",
  decided_at: "2026-12-30T01:12:39+00:00",
};

it("shows the agent's steps one by one while it works", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let current = { claim: claim({ status: "in_progress" }), steps: [steps[0]] };
  stubApi({
    "/api/claims/CLM-1001": () => current.claim,
    "/api/claims/CLM-1001/steps": () => current.steps,
    "/api/policies/POL-2001": policy,
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("get_claim(claim_id=CLM-1001)")).toBeDefined();
  expect(screen.getByText("Tool call")).toBeDefined();
  expect(screen.getByRole("status").textContent).toContain(
    "The agent is working on this claim.",
  );
  expect(screen.queryByText("Decision: Approved. Payout: $420.00.")).toBeNull();

  current = { claim: claim({ status: "decided" }), steps };
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(
    await screen.findByText("Decision: Approved. Payout: $420.00."),
  ).toBeDefined();
  expect(screen.queryByRole("status")).toBeNull();
});

it("shows when the agent has taken no steps", async () => {
  stubApi({
    "/api/claims/CLM-1001": claim(),
    "/api/claims/CLM-1001/steps": [],
    "/api/policies/POL-2001": policy,
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("No steps yet.")).toBeDefined();
});

function stubSignOff(signOffReply: unknown) {
  let current = claim({
    status: "awaiting_signoff",
    decision: approval,
  });
  const calls = stubApi({
    "/api/claims/CLM-1001": () => current,
    "/api/claims/CLM-1001/steps": steps,
    "/api/policies/POL-2001": policy,
    "/api/handlers": handlers,
    "/api/claims/CLM-1001/signoff": () => {
      current = {
        ...current,
        status: "decided",
        signoff: {
          handler_id: "HND-01",
          handler_name: "Dana Whitfield",
          signed_at: "2026-12-30T02:00:00Z",
        },
      };
      return signOffReply;
    },
    "/api/claims/CLM-1001/payment": () => {
      current = {
        ...current,
        payment: { amount: 1200, paid_at: "2026-12-30T02:00:01Z" },
      };
      return {};
    },
  });
  return calls;
}

it("lets a handler sign off a payout over the limit, then pays it", async () => {
  const calls = stubSignOff({ status: "decided" });
  render(<ClaimPage claimId="CLM-1001" />);
  const button = await screen.findByRole("button", {
    name: "Sign off and pay $1,200.00",
  });
  expect((button as HTMLButtonElement).disabled).toBe(true);
  await screen.findByRole("option", {
    name: "Dana Whitfield, Senior Claims Handler",
  });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(button);
  expect(await screen.findByText(/\$1,200\.00 paid/)).toBeDefined();
  expect(screen.queryByRole("region", { name: "Sign-off" })).toBeNull();
  const posts = calls.filter((c) => c.method === "POST");
  expect(posts).toEqual([
    {
      path: "/api/claims/CLM-1001/signoff",
      method: "POST",
      body: { handler_id: "HND-01" },
    },
    {
      path: "/api/claims/CLM-1001/payment",
      method: "POST",
      body: { amount: 1200 },
    },
  ]);
});

it("shows why a sign-off failed", async () => {
  stubApi({
    "/api/claims/CLM-1001": claim({
      status: "awaiting_signoff",
      decision: approval,
    }),
    "/api/claims/CLM-1001/steps": steps,
    "/api/policies/POL-2001": policy,
    "/api/handlers": handlers,
  });
  render(<ClaimPage claimId="CLM-1001" />);
  await screen.findByRole("option", { name: /Marcus Oyelaran/ });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-02" },
  });
  fireEvent.click(screen.getByRole("button", { name: /Sign off and pay/ }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "No route /api/claims/CLM-1001/signoff",
  );
});

it("shows the agent's instructions, read only", async () => {
  stubApi({
    "/api/claims": [],
    "/api/instructions": { text: "You are the UnderCover Agent." },
  });
  render(<App />);
  (await screen.findByRole("link", { name: "Instructions" })).click();
  expect(
    await screen.findByText("You are the UnderCover Agent."),
  ).toBeDefined();
  expect(
    screen
      .getByRole("link", { name: "Instructions" })
      .getAttribute("aria-current"),
  ).toBe("page");
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("shows when the instructions cannot load", async () => {
  window.location.hash = "#/instructions";
  stubApi({});
  render(<App />);
  expect(await screen.findByText("No route /api/instructions")).toBeDefined();
});
