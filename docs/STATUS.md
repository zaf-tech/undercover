# Status

The pilot is being built from `docs/PLAN.md`. Phase 1 of 6 is done.

## Built

- `backend/`: FastAPI on SQLite. The database is seeded from `data/` on first start (never from `data/evals/` or `data/security/`). Read operations: `list_claims`, `get_claim`, `get_policy`, `get_customer_history`, `get_policy_wording`, `list_handlers`, `health`.
- `agent/`: the skeleton's entry point `run(claim_id, thread_id)`, with one tool that calls the health route
- `dashboard/`: one page that shows whether the backend is up
- `e2e/`: one test of that page

## Run it

- `npm run dev`: the backend on http://localhost:8000 and the dashboard on http://localhost:5173
- `uv run -m backend.seed`: reset the database to the data in `data/`
- `npm run check`: every check

The database is `backend/undercover.db`, or the file in `UNDERCOVER_DB` if it's set.
