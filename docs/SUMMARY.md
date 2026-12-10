# Document Summary Index

Every documentation file in the repo, summarized. The repo contains **no PDF, PPTX, or DOCX** anywhere; the documents below are the entire written record of the project.

## product/ — what the app is

| File | Summary |
|---|---|
| `PRD.md` | Product requirements, the closest thing to an official "what the app is" document. Defines the product: Admin creates attendance sessions with a venue boundary; Member checks in with GPS + live photo; Excel export. Contains FR-1..FR-113 across 4 phases (auth, sessions, GPS check-in, presence monitoring, activities, evidence, review, filtering, notifications, offline sync, audit, anti-spoofing, backups, deployment). Cites an external "pitch deck" and "Working Book" that are **not present in the repo**. |
| `PROJECT_OVERVIEW.md` | High-level introduction and scope of the system: problem statement, roles (Admin/Member), capabilities per phase, non-goals. |
| `system_architecture.md` | The architecture reference: frontend (React SPA) / backend (FastAPI) / PostgreSQL, layering (routes → services → models), geofence + evidence pipeline, module responsibilities. |
| `development_roadmap.md` | Phase plan derived from the missing pitch deck: Phase 1 milestones 0-5 (scaffolding, auth, sessions, check-in, reporting, polish), Phase 2 milestones (presence, leave/return, check-out), Phase 3 (activity layer), Phase 4 (offline, audit, backup, deployment), each with exit criteria. |
| `API_contract.md` (182 KB) | The authoritative API specification all code must implement. Endpoint definitions, request/response schemas, status codes. Per project rules it must not be edited by implementers. |

## backend/ — backend specifications

| File | Summary |
|---|---|
| `rules_backend.md` (79 KB) | The backend "rule book": backend is single source of truth, server-controlled decisions, server time, data integrity, service-layer-only business logic, immutability of history, API-contract compliance, security by default, plus detailed per-domain rules (auth, sessions, attendance, presence, activities, review, sync, audit, spoofing, backups). |
| `backend_architecture.md` | Backend design: app layout, dependency flow, database access patterns, error-handling conventions. |
| `backend_api_implementation.md` | How the API contract is realized: route modules, auth flow (JWT), upload handling, response envelopes. |
| `backend_authentication.md` | Auth design: password hashing, token creation/validation, role guards, account lock/revoke. |
| `backend_database_schema.md` | Table-by-table schema documentation (~20 tables) with relationships and column meanings. |
| `backend_environment.md` | Environment variables and configuration for the backend service. |
| `backend_services.md` | Service-layer reference: what each service owns and its invariants. |
| `backend_testing.md` | Test strategy: unit/integration, fixtures, SQLite-vs-PostgreSQL test engine notes. |
| `backend_todo.md` | Outstanding backend work items. |

## frontend/ — frontend specifications

| File | Summary |
|---|---|
| `rules_frontend.md` (46 KB) | The frontend rule book: approved stack, no new libraries without approval, backend is authoritative (frontend never recomputes business decisions), single shared API client, TanStack Query for all fetching, accessibility mandatory, API-contract compliance, plus Phase-3 activity-layer rules (immutability, NEEDS_CHANGES/VERIFIED review states, evidence limits 10 photos / 2 videos / 60 s, offline evidence states). |
| `frontend_ui_spec.md` | Page-by-page UI specification: screens, layouts, states. |
| `frontend_design_system.md` | Design tokens, typography, spacing, color, accessibility standards. |
| `frontend_component_guidelines.md` | Component conventions, shadcn/ui usage, composition patterns. |
| `frontend_routing.md` | Route map and guarded-route conventions. |
| `frontend_state_management.md` | Server state (TanStack Query) vs client state patterns. |
| `frontend_todo.md` | Outstanding frontend work items. |

## guides/

| File | Summary |
|---|---|
| `GETTING_STARTED.md` | Local setup: prerequisites, npm install, backend venv, Alembic migrations, starting both servers. |
| `deployment_guide.md` | Deployment instructions (note: deployment tooling in the repo actually covers only the frontend Docker/nginx build). |
| `COLLABORATION_GUIDE.md` | How contributors/agents work together: branches, commits, doc-first workflow, change approval. |

## history/ — process records (claims not always reliable)

| File | Summary |
|---|---|
| `progress.md` | Phase/milestone progress log. **Caution:** claims "1,052/1,052 tests passing, production ready" — contradicted by actual runs (655 passed, ~400 fixture/collection errors, missing pinned deps). Treat as aspirational. |
| `changelog.md` | Dated change history across milestones. |
| `issues.md` | Audit-derived issue list. **Caution:** describes a *different* repo path (D:\ith-volunteering, frontend-only, 0 commits) — not this codebase. |
| `enhancements.md` | Approved-proposal parking lot for future improvements (per rules, ideas go here before implementation). |
| `github_push.md` | Notes on pushing the project to GitHub. |
| `context.md` | Working notes / project context snapshot. |
| `M25_FINAL_RECONCILIATION.md`, `M25_FINAL_RECONCILIATION_TASK_22.md` | Milestone-25 reconciliation narratives claiming production readiness. Same caution as progress.md. |
| `README_PHASE_2_REMEDIATION.md` | Notes from the Phase 2 remediation round. |

## Related locations

- `.agents/tasks/app-assessment-report.md` — verified code-level assessment (feature completeness, docs-vs-reality discrepancies).
- `README.md` (repo root) — the honest current status document; its caution notes match the verified state of the code.
- `_archive/` — removed junk: old test-run output dumps, 7 leftover 15-byte placeholder media files.

## Known documentation gaps

- The "pitch deck", "Working Book", and "Rulebook" cited by PRD.md are external and absent.
- `frontend_design_system.md` is referenced by rules_frontend.md and present under docs/frontend/.
- `backend/M25_FINAL_VERIFICATION_REPORT.md` is referenced by progress.md but does not exist in the repo.
- The `frontend/` directory that used to sit at the repo root (docs only, no code) was dissolved into `docs/frontend/`. The React source has always lived in `src/`.
