# Plan: the claims pilot

The pilot builds the backend, the agent and the dashboard in six phases, each on top of the last, all from the existing skeleton.

Choices that run through every phase:
- SQLite, seeded from `data/` when the backend starts if the database is empty: plans, company, policies, customers, handlers, claims and the policy wording. The seed reads named files only, so `data/evals/` and `data/security/` are never loaded. The database file is `backend/undercover.db` (gitignored), or the path in `UNDERCOVER_DB` so tests and e2e get a fresh copy.
- Claim status in data is `open`. We store it as `waiting`, and the other states are `in_progress`, `awaiting_signoff` and `decided`.
- The backend enforces the $1,000 rule, not the agent's instructions. `pay_claim` refuses an amount over `payout_approval_limit` until a handler has signed off, and refuses any amount that isn't the approved payout.
- The agent's instructions live in the backend (`backend/instructions.md`) and come to the agent through `get_instructions`, so the dashboard shows exactly what the agent reads.
- Live activity is simple. `run()` streams the agent's updates and posts each model turn and tool call to the backend as a step, and the dashboard polls for steps every 2 seconds. No harness middleware yet, because that's Week 1 Day 5.
- Tests use a stub chat model that makes scripted tool calls, and an httpx client wired to the FastAPI app. No test calls a model.

## Phase 1: Data and the read API
Builds the schema, the seed and the read operations: `list_claims`, `get_claim`, `get_policy` (with its plan's limits and add-ons), `get_customer_history` (earlier claims only, with no contact details), `get_policy_wording`, `list_handlers`.
- [x] `uv run pytest backend` passes, including a test that no claim id or file from `data/evals/` or `data/security/` reaches the database
- [x] `GET /api/claims` returns 25 claims in queue order, all `waiting`
- [x] `GET /api/claims/CLM-1001` returns the story, the items, the documents and `amount_claimed` 420.0
- [x] `GET /api/policies/POL-2001` returns plan `premium` with `trip_delay_max` 800.0
- [x] `GET /api/policy-wording` returns sections 1 to 12
- [x] Every route in `/openapi.json` has an `operation_id`, a one-line docstring and no optional inputs (checked by a test)

## Phase 2: Decisions, payments and sign-off
Builds `start_claim`, `add_step`, `list_steps`, `record_decision` (approve, decline or refer, with the payout, two or three sentences of reasons and the policy section), `pay_claim(amount)` and `sign_off(handler_id)`, which unblocks the held payment so that `pay_claim` can pay it. Paying stays a separate operation, as `docs/TECH_STACK.md` asks.
- [x] Tests cover every status change: waiting to in progress to decided, or to awaiting sign-off when an approved payout is over $1,000
- [x] `pay_claim` for $1,200 before sign-off returns 409 and records no payment, and the same call after `sign_off` succeeds
- [x] `pay_claim` with an amount other than the approved payout, or on a declined or referred claim, returns 409
- [x] `sign_off` from an unknown handler returns 404
- [x] `npm run check:python` passes at 80% coverage or more

## Phase 3: The UnderCover Agent
Builds the instructions, and tools that wrap the API: read the claim, policy, history and wording, record the decision, pay. It also builds `run(claim_id, thread_id)` with step logging, and `agent/__main__.py`.
- [x] Stub model tests: one claim runs from waiting to decided with its steps recorded, and a stubbed attempt to pay $1,500 before sign-off is refused and the claim waits for sign-off
- [x] A test shows the agent has no tool or path that reaches `data/`
- [x] `uv run -m agent CLM-1001` (live model) prints a decision with a payout and a policy section, and `GET /api/claims/CLM-1001` shows it decided, with its steps
- [x] `uv run -m agent` works the waiting claims in queue order and skips decided ones

## Phase 4: Dashboard, queue and claim
Builds the brand fonts and colors, light and dark mode, and hash routes with no router library. The queue shows status chips: Sea Green, Marigold, Coral and Cerulean. The claim page shows the claim in full: story, items, documents, policy, the decision with its reasons and section, and the payment.
- [x] vitest covers the queue and the claim page with mocked fetches, and `npm run check:ts` passes at 80% or more
- [x] In the browser, the queue lists 25 claims with their status, and clicking CLM-1001 opens its full page

## Phase 5: Live activity, sign-off and instructions
Builds the step timeline, which polls every 2 seconds. It keeps polling after the decision, because the agent pays the claim and finishes after it decides. It adds a sign-off panel on claims awaiting sign-off, where a handler is picked from the list, and a read-only instructions page.
- [x] vitest covers polling, sign-off and the instructions page
- [x] In the browser, steps appear one by one during `uv run -m agent CLM-1002`, and signing off a claim over the limit moves it to decided with the payment shown

## Phase 6: End-to-end, docs and the full run
Builds Playwright tests against a fresh database. They drive the API as the agent would, so no model is called: the queue, a claim, the steps, sign-off and instructions.
- [x] `npm run e2e` passes
- [x] `docs/STATUS.md` lists what's built and every command: `npm run dev`, `uv run -m agent`, `uv run -m agent CLM-1001`, `npm run check`
- [x] A live `uv run -m agent` over the queue leaves no claim waiting or in progress
- [x] `npm run check` passes in full

Note: the Playwright MCP server didn't connect in this session. Browser checks need it reconnected, or I'll use Claude in Chrome instead.
