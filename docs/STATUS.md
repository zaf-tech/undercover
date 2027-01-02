# Status

The pilot from `docs/PLAN.md` is built: all six phases are done.

## Built

- `backend/`: FastAPI on SQLite. The database is seeded from `data/` on first start (never from `data/evals/` or `data/security/`).
  - Read: `list_claims`, `get_claim`, `get_policy`, `get_customer_history`, `get_policy_wording`, `get_instructions`, `list_handlers`, `list_steps`, `health`
  - Write: `start_claim`, `add_step`, `record_decision`, `pay_claim`, `sign_off`
  - A claim moves from `waiting` to `in_progress`, then to `decided`, or to `awaiting_signoff` when an approved payout is over the $1,000 limit in `data/company.json`. `pay_claim` refuses that payout until a handler signs off, and refuses any amount but the approved payout.
  - The agent's instructions are `backend/instructions.md`, served by `get_instructions`
- `agent/`: the UnderCover Agent, LangChain's `create_agent` on OpenRouter. `run(claim_id, thread_id)` starts the claim, reads its instructions from the backend, and records each model turn, tool call and tool result as a step. Its tools wrap the API: `get_claim`, `get_policy`, `get_customer_history`, `get_policy_wording`, `record_decision`, `pay_claim`. It uses `openai/gpt-6-luna` with low reasoning effort, or `MODEL_NAME` if set. `MODEL_BASE_URL` and `MODEL_API_KEY` point it at another OpenAI-compatible server, such as vLLM or Ollama; set `MODEL_NAME` to a model on that server.
- `dashboard/`: React and Vite in the UnderCover brand, light and dark.
  - `#/` is the queue, with a count of claims in each state. It refreshes every 2 seconds.
  - `#/claims/CLM-1001` shows a claim in full: the decision with its reasons, policy section and payment, the agent's activity step by step, then the story, items, documents and policy. It refreshes every 2 seconds. A claim waiting for sign-off has a panel where a handler signs off and pays the payout.
  - `#/instructions` shows the agent's instructions, read only.
- `e2e/`: Playwright tests of the queue, a claim, the agent's live steps, sign-off and the instructions. They drive the API as the agent would, so no model is called. They run their own backend on port 8001 and dashboard on 5174, with a fresh database in the system temp folder, so they never touch the dev database.

## Run it

- `npm run dev`: the backend on http://localhost:8000 and the dashboard on http://localhost:5173
- `uv run -m agent`: work every waiting claim in queue order (the backend must be running)
- `uv run -m agent CLM-1001`: work one claim
- `uv run -m backend.seed`: reset the database to the data in `data/`
- `npm run check`: every check

The database is `backend/undercover.db`, or the file in `UNDERCOVER_DB` if it's set.

## Not built yet

The pilot leaves out the claims manual, sign-in, real payments and messages to customers, as `docs/SPEC.md` says. The agent's decisions haven't been scored against `data/evals/`.
