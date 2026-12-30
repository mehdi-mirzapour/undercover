# Status

Pilot implementation in progress (Phases 1 and 2 complete):

- `backend/`: SQLite database (`data/undercover.db`) seeded idempotently from `data/`, read-only endpoints for claims, policies, customers, policy wording, agent instructions, and handlers, plus lifecycle endpoints (`start`, `steps`, `decision`, guarded `pay` enforcing the $1,000 sign-off limit, and `sign-off`).
- `agent/`: skeleton entry point `run(claim_id, thread_id)`.
- `dashboard/`: skeleton health page.
- `e2e/`: skeleton health test.

## Commands

- `npm run dev` — start the backend and dashboard.
- `npm run check` — run all Python, TypeScript, and Playwright checks.
