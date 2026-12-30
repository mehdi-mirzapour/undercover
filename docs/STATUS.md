# Status

Pilot implementation in progress (Phase 1 complete):

- `backend/`: SQLite database (`data/undercover.db`) seeded idempotently from `data/` (excluding `data/evals/` and `data/claims_manual.md`), plus read-only endpoints for claims, policies, customers, policy wording, agent instructions, and handlers.
- `agent/`: skeleton entry point `run(claim_id, thread_id)`.
- `dashboard/`: skeleton health page.
- `e2e/`: skeleton health test.

## Commands

- `npm run dev` — start the backend and dashboard.
- `npm run check` — run all Python, TypeScript, and Playwright checks.
