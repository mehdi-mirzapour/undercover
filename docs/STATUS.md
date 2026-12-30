# Status

The UnderCover claims pilot is complete:

- `backend/`: FastAPI and SQLite (`data/undercover.db`), seeded idempotently from `data/` (excluding `data/evals/` and `data/claims_manual.md`), with read-only endpoints for claims, policies, customers, policy wording, agent instructions, and handlers, plus lifecycle endpoints (`start`, `steps`, `decision`, guarded `pay` enforcing the $1,000 sign-off limit, and `sign-off`).
- `agent/`: LangChain `create_agent` on OpenRouter (`openai/gpt-6-luna` with low reasoning effort by default, or `MODEL_NAME`), reading instructions and operating strictly through the backend API with step-by-step logging and CLI runner.
- `dashboard/`: Branded UnderCover React + TypeScript dashboard with live-refreshing claims queue, status counts and filters, full claim detail view (story, items, documents, policy, customer history, decision, live step-by-step agent activity, and handler sign-off for payouts over $1,000), and read-only agent instructions view.
- `e2e/`: Playwright end-to-end tests covering the claims queue, claim detail, read-only instructions, over-limit payment guard, and handler sign-off flow.

## Commands

- `npm run dev` — start the backend and dashboard.
- `npm run check` — run all Python, TypeScript, and Playwright checks.
- `uv run -m agent` — work every waiting claim in queue order.
- `uv run -m agent CLM-1001` — work one claim.
