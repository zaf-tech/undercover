import { act, cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { POLL_MS } from "./hooks";
import { claim, policy, queueItem, stubApi } from "./testing";

beforeEach(() => {
  window.location.hash = "";
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const queue = [
  queueItem(),
  queueItem({
    claim_id: "CLM-1002",
    status: "decided",
    decision: "approve",
    payout: 1250,
    customer_name: "Tom Becker",
  }),
  queueItem({
    claim_id: "CLM-1003",
    status: "decided",
    decision: "decline",
    payout: 0,
  }),
  queueItem({ claim_id: "CLM-1004", status: "awaiting_signoff" }),
];

it("shows the queue with where each claim stands", async () => {
  stubApi({ "/api/claims": queue });
  render(<App />);
  expect(
    await screen.findByRole("heading", { name: "Claims queue" }),
  ).toBeDefined();
  const rows = screen.getAllByRole("row");
  expect(rows).toHaveLength(5);
  expect(within(rows[1]).getByText("CLM-1001")).toBeDefined();
  expect(within(rows[1]).getByText("$420.00")).toBeDefined();
  expect(within(rows[1]).getByText("Trip delay")).toBeDefined();
  expect(within(rows[1]).getByText("Jun 24, 2026")).toBeDefined();
  expect(within(rows[2]).getByText("Approved")).toBeDefined();
  expect(within(rows[2]).getByText("$1,250.00")).toBeDefined();
  expect(within(rows[3]).getByText("Declined")).toBeDefined();
  expect(within(rows[4]).getByText("Waiting for sign-off")).toBeDefined();
  const tiles = screen.getByRole("region", { name: "Claims by status" });
  expect(within(tiles).getByText("Decided").previousSibling?.textContent).toBe(
    "2",
  );
});

it("polls the queue for changes", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let current = [queueItem()];
  stubApi({ "/api/claims": () => current });
  render(<App />);
  expect(
    await screen.findByText("Waiting", { selector: ".chip" }),
  ).toBeDefined();
  current = [queueItem({ status: "in_progress" })];
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(
    await screen.findByText("In progress", { selector: ".chip" }),
  ).toBeDefined();
});

it("shows an error when the backend is down", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockRejectedValue(new Error("Failed to fetch")),
  );
  render(<App />);
  expect(await screen.findByText("Failed to fetch")).toBeDefined();
});

it("opens a claim from the queue", async () => {
  stubApi({
    "/api/claims": queue,
    "/api/claims/CLM-1001": claim(),
    "/api/claims/CLM-1001/steps": [],
    "/api/policies/POL-2001": policy,
  });
  render(<App />);
  (await screen.findByRole("link", { name: "CLM-1001" })).click();
  expect(
    await screen.findByRole("heading", { name: /Flight home canceled/ }),
  ).toBeDefined();
  expect(
    screen.getByText("My flight home from Rome was canceled."),
  ).toBeDefined();
});
