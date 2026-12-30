# Status

The pilot is being built from `docs/PLAN.md`. Phases 1 to 3 of 6 are done.

## Built

- `backend/`: FastAPI on SQLite. The database is seeded from `data/` on first start (never from `data/evals/` or `data/security/`).
  - Read: `list_claims`, `get_claim`, `get_policy`, `get_customer_history`, `get_policy_wording`, `get_instructions`, `list_handlers`, `list_steps`, `health`
  - Write: `start_claim`, `add_step`, `record_decision`, `pay_claim`, `sign_off`
  - A claim moves from `waiting` to `in_progress`, then to `decided`, or to `awaiting_signoff` when an approved payout is over the $1,000 limit in `data/company.json`. `pay_claim` refuses that payout until a handler signs off, and refuses any amount but the approved payout.
  - The agent's instructions are `backend/instructions.md`, served by `get_instructions`
- `agent/`: the UnderCover Agent, LangChain's `create_agent` on OpenRouter. `run(claim_id, thread_id)` starts the claim, reads its instructions from the backend, and records each model turn, tool call and tool result as a step. Its tools wrap the API: `get_claim`, `get_policy`, `get_customer_history`, `get_policy_wording`, `record_decision`, `pay_claim`. It uses `openai/gpt-6-luna` with low reasoning effort, or `MODEL_NAME` if set.
- `dashboard/`: one page that shows whether the backend is up
- `e2e/`: one test of that page

## Run it

- `npm run dev`: the backend on http://localhost:8000 and the dashboard on http://localhost:5173
- `uv run -m agent`: work every waiting claim in queue order (the backend must be running)
- `uv run -m agent CLM-1001`: work one claim
- `uv run -m backend.seed`: reset the database to the data in `data/`
- `npm run check`: every check

The database is `backend/undercover.db`, or the file in `UNDERCOVER_DB` if it's set.
