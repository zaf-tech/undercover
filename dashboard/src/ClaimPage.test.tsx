import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ClaimPage } from "./ClaimPage";
import { POLL_MS } from "./hooks";
import { claim, policy, stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const decided = claim({
  status: "decided",
  decision: {
    decision: "approve",
    payout: 420,
    reasons: "The delay is covered.",
    policy_section: "3. Trip Delay",
    decided_at: "2026-12-30T01:12:39+00:00",
  },
  payment: { amount: 420, paid_at: "2026-12-30T01:12:42+00:00" },
});

it("shows a claim in full before it is decided", async () => {
  stubApi({
    "/api/claims/CLM-1001": claim(),
    "/api/claims/CLM-1001/steps": [],
    "/api/policies/POL-2001": policy,
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(
    await screen.findByText("The agent has not decided this claim yet."),
  ).toBeDefined();
  expect(screen.getByText("Waiting")).toBeDefined();
  expect(screen.getByText("Airport hotel, one night")).toBeDefined();
  expect(screen.getByText("Accommodation")).toBeDefined();
  expect(screen.getByText("Total claimed")).toBeDefined();
  expect(screen.getByText("Meridian Air cancellation notice")).toBeDefined();
  expect(screen.getByText("Flight MA 611 was canceled.")).toBeDefined();
  expect(screen.getByText("UnderCover Premium")).toBeDefined();
  expect(screen.getByText("None")).toBeDefined();
  expect(
    screen.getByText("Rome, Italy, Jun 10, 2026 to Jun 18, 2026"),
  ).toBeDefined();
});

it("shows the decision, its reasons and the payment", async () => {
  stubApi({
    "/api/claims/CLM-1001": decided,
    "/api/claims/CLM-1001/steps": [],
    "/api/policies/POL-2001": policy,
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("Approved")).toBeDefined();
  expect(screen.getByText("The delay is covered.")).toBeDefined();
  expect(screen.getByText("3. Trip Delay")).toBeDefined();
  expect(screen.getByText(/\$420\.00 paid/)).toBeDefined();
});

it("shows a sign-off and an unpaid approval", async () => {
  stubApi({
    "/api/claims/CLM-1001": {
      ...decided,
      signoff: {
        handler_id: "HND-01",
        handler_name: "Dana Whitfield",
        signed_at: "2026-12-30T02:00:00+00:00",
      },
      payment: null,
    },
    "/api/claims/CLM-1001/steps": [],
    "/api/policies/POL-2001": {
      ...policy,
      add_on_details: [
        { add_on: "electronics_plus", name: "Electronics Plus" },
      ],
    },
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText(/Dana Whitfield/)).toBeDefined();
  expect(screen.getByText("Not paid")).toBeDefined();
  expect(screen.getByText("Electronics Plus")).toBeDefined();
});

it("shows a declined claim with no payout", async () => {
  stubApi({
    "/api/claims/CLM-1001": claim({
      status: "decided",
      decision: {
        decision: "decline",
        payout: 0,
        reasons: "Not covered.",
        policy_section: "9. General exclusions",
        decided_at: "2026-12-30T01:12:39+00:00",
      },
    }),
    "/api/claims/CLM-1001/steps": [],
    "/api/policies/POL-2001": policy,
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("Declined")).toBeDefined();
  expect(screen.queryByText("Payment")).toBeNull();
});

it("keeps polling after the decision, to show the payment that follows", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let current = claim({ status: "in_progress" });
  const calls = stubApi({
    "/api/claims/CLM-1001": () => current,
    "/api/claims/CLM-1001/steps": [],
    "/api/policies/POL-2001": policy,
  });
  render(<ClaimPage claimId="CLM-1001" />);
  expect(await screen.findByText("In progress")).toBeDefined();
  current = { ...decided, payment: null };
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(await screen.findByText("Not paid")).toBeDefined();
  current = decided;
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(await screen.findByText(/\$420\.00 paid/)).toBeDefined();
  expect(
    calls.filter((c) => c.path === "/api/claims/CLM-1001").length,
  ).toBeGreaterThanOrEqual(3);
});

it("shows an unknown claim", async () => {
  stubApi({});
  render(<ClaimPage claimId="CLM-0000" />);
  expect(
    await screen.findByText("No route /api/claims/CLM-0000"),
  ).toBeDefined();
});
