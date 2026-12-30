import { vi } from "vitest";
import type { Claim, Handler, Policy, QueueItem, Step } from "./api";

export interface Call {
  path: string;
  method: string;
  body: unknown;
}

/** Stub fetch with a JSON reply for each path, and record every call. */
export function stubApi(routes: Record<string, unknown>) {
  const calls: Call[] = [];
  const fetchStub = vi.fn((path: string, init?: RequestInit) => {
    calls.push({
      path,
      method: init?.method ?? "GET",
      body: init?.body ? (JSON.parse(init.body as string) as unknown) : null,
    });
    const route = routes[path];
    if (route === undefined) {
      return Promise.resolve(
        new Response(JSON.stringify({ detail: `No route ${path}` }), {
          status: 404,
        }),
      );
    }
    const body =
      typeof route === "function" ? (route as () => unknown)() : route;
    return Promise.resolve(new Response(JSON.stringify(body)));
  });
  vi.stubGlobal("fetch", fetchStub);
  return calls;
}

export const queueItem = (overrides: Partial<QueueItem> = {}): QueueItem => ({
  claim_id: "CLM-1001",
  status: "waiting",
  claim_type: "trip_delay",
  summary: "Flight home canceled by the airline",
  customer_name: "Maya Patel",
  submitted_on: "2026-06-24",
  amount_claimed: 420,
  decision: null,
  payout: null,
  ...overrides,
});

export const claim = (overrides: Partial<Claim> = {}): Claim => ({
  claim_id: "CLM-1001",
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight home canceled by the airline",
  story: "My flight home from Rome was canceled.",
  items: [
    {
      description: "Airport hotel, one night",
      category: "accommodation",
      amount: 245,
    },
    { description: "Dinner and breakfast", category: "meals", amount: 175 },
  ],
  amount_claimed: 420,
  documents: [
    {
      name: "Meridian Air cancellation notice",
      type: "carrier_report",
      content: "Flight MA 611 was canceled.",
    },
  ],
  status: "waiting",
  decision: null,
  signoff: null,
  payment: null,
  ...overrides,
});

export const policy: Policy = {
  policy_id: "POL-2001",
  plan: "premium",
  purchased_on: "2026-04-22",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
  plan_limits: { name: "UnderCover Premium" },
  add_on_details: [],
};

export const steps: Step[] = [
  {
    step_id: 1,
    kind: "tool_call",
    text: "get_claim(claim_id=CLM-1001)",
    created_at: "2026-12-30T01:12:20+00:00",
  },
  {
    step_id: 2,
    kind: "thought",
    text: "Decision: Approved. Payout: $420.00.",
    created_at: "2026-12-30T01:12:40+00:00",
  },
];

export const handlers: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
  },
  { handler_id: "HND-02", name: "Marcus Oyelaran", role: "Claims Handler" },
];
