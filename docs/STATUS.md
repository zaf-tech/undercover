# Status

The pilot is being built from `docs/PLAN.md`. Phases 1 and 2 of 6 are done.

## Built

- `backend/`: FastAPI on SQLite. The database is seeded from `data/` on first start (never from `data/evals/` or `data/security/`).
  - Read: `list_claims`, `get_claim`, `get_policy`, `get_customer_history`, `get_policy_wording`, `list_handlers`, `list_steps`, `health`
  - Write: `start_claim`, `add_step`, `record_decision`, `pay_claim`, `sign_off`
  - A claim moves from `waiting` to `in_progress`, then to `decided`, or to `awaiting_signoff` when an approved payout is over the $1,000 limit in `data/company.json`. `pay_claim` refuses that payout until a handler signs off, and refuses any amount but the approved payout.
- `agent/`: the skeleton's entry point `run(claim_id, thread_id)`, with one tool that calls the health route
- `dashboard/`: one page that shows whether the backend is up
- `e2e/`: one test of that page

## Run it

- `npm run dev`: the backend on http://localhost:8000 and the dashboard on http://localhost:5173
- `uv run -m backend.seed`: reset the database to the data in `data/`
- `npm run check`: every check

The database is `backend/undercover.db`, or the file in `UNDERCOVER_DB` if it's set.
