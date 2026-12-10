# InnoTech Hub Attendance & Activity Tracking System — Verified Assessment

Read-only investigation of the repo at `D:\ITHub\InnoTech-Hub-Attendance-System-main\InnoTech-Hub-Attendance-System-main`. All verdicts below are grounded in code actually read (paths + symbols cited). No source files were modified; no full test suites were run (per instructions). One cheap sanity check was run: `backend/venv/Scripts/python.exe -c "import app.main"` succeeds and the FastAPI app registers **86 routes**.

---

## 1. WHAT THE APP IS

**Purpose.** A web application that replaces manual attendance sheets at InnoTech Hub (a volunteer/community hub) with GPS-verified check-ins, mandatory live photo evidence, volunteer activity management, and admin monitoring/reporting. Stated in `README.md` ("A full-stack attendance and activity management system designed to replace manual attendance sheets with GPS-verified check-ins, live photo evidence, volunteer activity management, and administrative monitoring") and `PRD.md` §1 ("Admin creates attendance sessions … Member checks in … submitting their GPS location and a live-captured photo … Excel export").

**How it works (main workflows).**
1. Admin logs in, creates an "event/session" with a geographic boundary (GeoJSON polygon or captured map points — no radius; `backend/app/schemas/session.py` `SessionCreate.boundary_type`), opens it, and later closes it (`POST /sessions`, `PATCH /sessions/{id}/close`).
2. Member logs in, opens the session page, checks in with GPS coordinates + a camera-captured photo (`POST /attendance/check-in`, requires `photo: UploadFile`); server validates the point is inside the polygon (`backend/app/services/boundary_service.point_in_geojson`), blocks duplicates (409 `DUPLICATE_CHECK_IN` in `attendance_service.check_in`), and marks PRESENT / LATE / PENDING_VERIFICATION.
3. During the event the member's device periodically posts location (`POST /presence/location`), generating LEFT / location-update presence events; admin watches a live monitoring dashboard (`GET /sessions/{id}/live-status`, `src/pages/admin/AdminMonitoringPage.tsx`).
4. Member checks out (`POST /attendance/check-out`); duration is computed server-side (`duration_service.calculate_attendance_duration`).
5. Admin assigns activities to members; members start them, post progress, attach photo/video evidence (capped at 10 photos / 2 videos / 60 s video), and submit for review; admin verifies or requests changes (remarks mandatory) via `backend/app/api/reviews.py`.
6. Admin exports Excel reports via openpyxl (`GET /reports/attendance.xlsx`, `/reports/activities.xlsx`, etc.).
7. Offline: the frontend queues operations and evidence in IndexedDB (`src/lib/db/offline-db.ts`, `src/services/sync-service.ts`) and replays them through `POST /sync` with idempotency keys; check-in photos can be pre-uploaded (`POST /attendance/photos`) and referenced at sync time.

**User roles.** Exactly two, per `backend/app/models/user.py` `UserRole`: `ADMIN` and `MEMBER` (the PRD's Coordinator/Auditor/SysAdmin roles were never implemented). Route guards: `require_admin` / `require_member` in `backend/app/core/security.py`; frontend mirrors this with `RoleRoute`, `RequirePermission`, `usePermissions`.

**Explanatory non-.md documents: NONE.** A recursive search for `*.pdf`, `*.pptx`, `*.docx`, `*.ppt` (excluding `node_modules`/`venv`) returned **zero files**. There is no pitch deck, no PDF manual, no slide deck in the repo. The PRD repeatedly cites an external "pitch deck" / "Working Book" / "Rulebook" that are **not present** — only the .md corpus (PRD.md, README.md, PROJECT_OVERVIEW.md, system_architecture.md, API_contract.md, development_roadmap.md, rules_backend.md / rules_frontend.md under backend/ and frontend/, progress.md, issues.md, enhancements.md, changelog.md, context.md, M25 reconciliation docs, .kiro/specs/*) exists. `issues.md` notably describes a *different* repo ("D:\ith-volunteering — frontend-only … git has 0 commits"), i.e. borrowed audit notes, not this codebase.

---

## 2. DATABASE

- **Production: PostgreSQL** — `backend/app/core/config.py` `DATABASE_URL` default `postgresql://postgres:postgres@localhost:5432/attendance_app_dev`, driver `asyncpg==0.30.0` in `backend/requirements.txt`. ORM: SQLAlchemy 2 async. Migrations: Alembic with **18 version files** in `backend/alembic/versions/` (initial schema → checkout/duration → activities → assignments → progress/evidence → reviews → templates → distance_meters → emergency tickets → activity history → attendance photo uploads → spoofing events → member devices → synchronized operations → M21 audit extension → backup metadata → auth security fields → notifications).
- **Tests: SQLite** — `backend/tests/conftest.py` builds `sqlite+aiosqlite:///:memory:` by default (`TEST_USE_POSTGRESQL` env opt-in) and patches `SQLiteTypeCompiler.visit_JSONB` to fake PG column types. Consequence: any query using PostgreSQL-only operators breaks under the test DB — and `activity_service.list_activities` uses `Activity.title.ilike(...)` (PostgreSQL `ILIKE`), a latent test/prod divergence.
- **Main entities** (`backend/app/models/`): `users` (role, lock/failed-attempt fields), `sessions` (boundary_type, geojson, captured_points, grace_period), `attendance` (lat/lng, accuracy, distance, photo_path, final_status, durations, checked_out), `presence_events` (CHECK_IN/LOCATION_UPDATE/LEFT/RETURNED/CHECK_OUT/DISCONNECTED), `attendance_photo_uploads` (offline pre-uploads + association), `activities`, `activity_assignments`, `activity_progress`/`progress_updates`, `evidence` (photos/videos), `reviews`, `activity_templates`, `activity_history` (M21 audit log), `notifications`, `emergency_tickets`, `blocks` (no model — see §4), `member_devices`, `spoofing_events`, `synchronized_operations`, `backup_metadata`, `blocked`-volunteer concept absent. `backend/media/` contains 7 leftover media files from local runs.

---

## 3. TECH STACK

**Frontend** (repo root, `package.json` "ith-attendance-frontend"): React 18 + TypeScript + Vite 5, react-router-dom 7, TanStack Query 5, axios, react-hook-form + zod, Radix UI + Tailwind, **leaflet/react-leaflet** (boundary maps), **@mediapipe/tasks-vision** (on-device face detection, WASM assets in `public/wasm/`, model in `public/models/face_landmarker.task`), framer-motion, vitest + Testing Library + fake-indexeddb. Scripts: `build` = `tsc --noEmit && vite build`, `test` = `vitest run`, `verify` = typecheck+lint+test.

**Backend** (`backend/requirements.txt`): FastAPI 0.109 + uvicorn, SQLAlchemy 2 async + asyncpg + alembic, python-jose (JWT) + passlib (argon2 with bcrypt fallback — `core/security.py` `CryptContext(schemes=["argon2"])`), pydantic-settings, **shapely** (geofence point-in-polygon), openpyxl (Excel), APScheduler 3.10.4 (scheduled backups), pytest/pytest-asyncio/httpx. **Missing from requirements.txt but needed by the code/tests**: `email-validator` (pydantic EmailStr), `requests` (imported by `tests/test_phase2_workflows.py:15`), `aiosqlite` (test engine) — all three happen to be installed in `backend/venv`, so a fresh `pip install -r requirements.txt` will not reproduce a working environment.

**Infra**: `Dockerfile` at the root builds the **frontend only** (node build → nginx:1.27-alpine serving `dist`, with `deploy/nginx.conf`); there is **no backend container, no docker-compose, no backend deployment artifact**. `.github/workflows/ci.yml` runs typecheck/lint/vitest for the **frontend only** — no backend CI. A mock API server exists (`mock-server/`, `npm run dev:mock`).

**Sanity check performed**: `backend/venv/Scripts/python.exe -c "import app.main"` → OK, 86 routes registered.

---

## 4. FEATURE COMPLETENESS (the core deliverable)

Inventory built from code, not from progress.md. Classifications: **FULL** (both ends + coherent logic), **PARTIAL** (one end only / stubbed / incoherent seam), **NOT** (absent or dead code with no wiring).

| # | Feature | Verdict | Evidence (backend → frontend) |
|---|---|---|---|
| 1 | Auth: JWT + hashed passwords + role guards + account lock/revoke | **FULL** | `api/auth.py` (login, unlock-account, revoke-sessions), `services/auth_service.py` (`_check_account_lock`, `authenticate_user`), `core/security.py` (argon2/bcrypt, `create_access_token`) → `LoginPage.tsx`, `contexts/AuthContext.tsx`, `lib/authz/permissions.ts`, `use-permissions.ts` |
| 2 | Event/session management (polygon boundary create, list, detail, close, live-status) | **FULL** | `api/sessions.py` (6 endpoints), `services/sessions_service.py` → `AdminEventsPage/EventCreatePage/EventDetailPage`, `events/BoundaryCapture.tsx` (leaflet) |
| 3 | GPS geofence check-in (photo mandatory, duplicate block, PRESENT/LATE/PENDING) | **FULL** | `api/attendance.py` `check_in` (photo `File(...)` required), `services/attendance_service.check_in` (dup 409, boundary via `point_in_geojson`, grace period) → `MemberCheckInPage.tsx`, `use-geolocation.ts`, `CameraCapture.tsx` (getUserMedia + face detect), `CheckInPreparation.tsx`. *Note: the original Haversine+radius (FR-11) was replaced by polygon geofence ("NO RADIUS" per code comments); Haversine survives only inside the spoofing service.* |
| 4 | Check-out + duration calculation | **FULL** | `attendance_service.check_out`, `duration_service.calculate_attendance_duration` → member check-out UI, `MemberAttendanceHistoryPage.tsx` |
| 5 | Presence monitoring (left/return tracking) | **PARTIAL** | `services/presence_service.submit_location_update` writes only `LOCATION_UPDATE` or `LEFT`; the `RETURNED` and `DISCONNECTED` event types are defined in `models/presence_event.py` but **never emitted**; no admin alert when someone leaves. Timeline + UI otherwise complete (`GET /presence/{attendance_id}`, `PresenceTimeline.tsx`, `use-presence-heartbeat.ts`). |
| 6 | Admin live monitoring dashboard | **FULL** | `sessions/{id}/live-status` + `live_status_service.get_session_live_status` → `AdminMonitoringPage.tsx`, `ParticipantPresenceCard.tsx`, `use-monitoring.ts` |
| 7 | Activity CRUD | **PARTIAL** | `api/activities.py` has create/list/get/publish/cancel/archive/duplicate/choose but **no update (PATCH/PUT) and no DELETE route**; `services/activity_service.update_activity` exists but is called by **no endpoint**. FR-31 immutability is thus *honored server-side*, but the frontend **`src/services/activity-management-service.ts:123` calls `PATCH /activities/{id}`** and `pages/admin/AdminActivityEditPage.tsx` is routed at `/admin/activities/:id/edit` — that page will always 405 (its own comment admits "the backend will refuse to update"). FR-32 (delete unassigned activity) has no endpoint. |
| 8 | Assignments (single + bulk) | **FULL** | `api/assignments.py` (`/activities/{id}/assign`, listing, delete) + `activity_assignment_service.assign_members` → `BulkAssignmentDialog.tsx`, `MemberActivityDashboardPage.tsx` |
| 9 | Activity templates (CRUD + apply) | **FULL** | `api/templates.py` (prefix `/activity-templates`, 6 endpoints) + `template_service` → `TemplateManagement/Create/Detail/Edit/ApplyTemplate` pages; frontend paths match backend prefix exactly |
| 10 | Progress + evidence submission with limits (10 photos / 2 videos / 60 s) | **FULL** (one seam) | `api/progress.py` (start/progress/submit/photos/videos/evidence/delete), `evidence_service.upload_photos` (enforces `MAX_PHOTOS_PER_ASSIGNMENT = 10`, 5 MB/photo) and `upload_videos` (count/size) → `EvidenceCapture.tsx`, `use-evidence-upload.ts`. **Seam: the 60 s video-duration cap is enforced only client-side** (`src/lib/evidence/file-validation.ts:179`); the backend constant `MAX_VIDEO_DURATION_SECONDS = 60` is defined but never validated. |
| 11 | Review workflow (VERIFIED / NEEDS_CHANGES, mandatory remarks) | **FULL** | `api/reviews.py` + `review_service.verify_activity/request_changes`; `ReviewNeedsChanges.remarks` is `Field(..., min_length=1)` (`schemas/review.py:16`), remarks optional on verify → `AdminReviewQueuePage.tsx`, `AdminActivityReviewPage.tsx` |
| 12 | Notifications | **PARTIAL** | Backend `api/notifications.py` + `notification_service` (list, unread count, mark read) and frontend bell + `NotificationsPage` + 60 s polling (`use-notifications.ts`, comment: "the contract has no push"). **But zero producers**: `create_notification` is defined (`notification_service.py:174`) and called by **nothing**; the only intended producer, `spoofing_detection_service.notify_administrators_of_spoofing`, is itself dead code. No business event (review, ticket, leave) ever creates a notification. |
| 13 | Excel reporting (openpyxl) | **FULL** | `services/reports_service.py` (openpyxl `Workbook`, attendance + activity + bulk + statistics), `api/reports.py` (8 endpoints incl. `.xlsx` downloads) → `AdminReportingPage/HubPage`, `ExportDialog`, `use-report-export.ts` |
| 14 | Offline sync + idempotency | **FULL** | `api/sync.py` + `synchronization_service` (per-operation `operationId` dedup, `ALREADY_SYNCHRONIZED`, `SyncLockManager`, `SynchronizedOperation` table, photo pre-upload path in `attendance_photos.py` + `_process_check_in`) → IndexedDB queue (`lib/db/offline-db.ts`), `sync-service.ts`, `use-offline-operations.ts`, `EvidenceSyncStatus.tsx` |
| 15 | Audit logging | **PARTIAL** | `ActivityHistory` audit rows are written on check-in (`attendance_service.check_in` creates `ActivityHistory`), auth lock events, M21 audit extension; `audit_log_service.py` has query helpers — but there is **no admin-facing audit browsing/reporting endpoint** other than `GET /activity/{user_id}` (per-user history) and `GET /activity/me`; no audit UI page in `src/pages`. |
| 16 | Spoofing detection (mock GPS, impossible travel, time drift) | **NOT (dead code)** | `services/spoofing_detection_service.py` (25 KB: `detect_mock_location`, `detect_impossible_travel`, `detect_time_drift`, `calculate_haversine_distance`) + `spoofing_events` migration + config thresholds — but a repo-wide grep shows **no caller**: neither check-in, presence, sync, nor any API ever invokes `evaluate_location`/`evaluate_device`. The only live spoofing-event writes come from `security_event_service` on photo-reference path traversal. |
| 17 | Volunteer blocks | **NOT (explicit stub)** | `api/blocks.py` is literally titled "Stub implementation": `list_blocks` returns an empty list, `get_block` raises 404; no `Block` model or migration exists. Yet the frontend ships `AdminBlocksPage.tsx`, `use-blocks.ts`, `blocks-service.ts` — UI over a stub. |
| 18 | Advanced search/filtering (FR-60..63) | **PARTIAL** | `activity_service.list_activities` supports title (ILIKE fuzzy), category, priority, status, assigned member, session (FR-60 and part of FR-62/63). Missing: FR-61 global search (members/events/sessions), FR-63 dimensions (review state, due status, evidence availability, completion). `reports.py` has from/to/event filters. ILIKE is PostgreSQL-only → breaks under the SQLite test engine. |
| 19 | Health checks (FR-110) | **PARTIAL** | `GET /health` in `app/main.py` returns a static `{"status":"healthy"}` — no DB, disk, or dependency probe. Frontend `use-backend-health.ts` + `BackendStatusPanel.tsx` exist (they effectively health-poll). |
| 20 | Backups (M23/M24) | **PARTIAL** | `services/backup_service.py` (16 KB) + `backup_metadata` model + APScheduler cron registered at startup (`main.py` lifespan → `register_scheduled_backup`); **no admin API to trigger/list/restore backups**, no restore path verified, no UI. |
| 21 | Emergency tickets | **FULL** | `api/tickets.py` (create/approve/reject/cancel) + `ticket_service` → `MemberEmergencyRequestPage.tsx`, `AdminTicketsPage.tsx`, `use-tickets.ts` |
| 22 | Orphan photo cleanup | **FULL** | `api/cleanup.py` (count/details/purge, admin-gated) + `photo_cleanup_service` → admin tools present (`PendingActionsPanel.tsx`) |
| 23 | Realtime push (WebSocket) | **NOT** | No `websocket` route anywhere in `backend/app`; no WebSocket usage in `src/`. All freshness is 60 s polling. |
| 24 | PWA / service worker / offline app shell | **NOT** | No `sw.js`, no service-worker registration (`public/` contains only MediaPipe wasm + face model). The IndexedDB data queue (feature 14) is offline *data* capture, not an offline-capable app shell. |
| 25 | Production deployment (backend container, HTTPS, rollback, backend CI) | **NOT** | Dockerfile = frontend static build only; no backend deployment artifact; CI (`.github/workflows/ci.yml`) runs frontend typecheck/lint/vitest only. FR-111/112/113 (HTTPS, rollback docs, backup strategy in deployment) have no code or config. |

### Counts

- **Total features defined: 25**
- **Fully implemented: 13** (1, 2, 3, 4, 6, 8, 9, 10, 11, 13, 14, 21, 22)
- **Partially implemented: 7** (5, 7, 12, 15, 18, 19, 20)
- **Not implemented: 5** (16, 17, 23, 24, 25)
- **Readiness: (13 + 7×0.5) / 25 ≈ 66 %** of the requirement surface, *before* accounting for test-suite health and deployment gaps (see §6), which the "production ready" claims in progress.md ignore.

---

## 5. REQUIREMENTS BASIS

Sources verified present: `PRD.md` (FR-1 … FR-113 across Phases 1–4, ~24 KB), `backend/rules_backend.md`, `frontend/rules_frontend.md`, `development_roadmap.md`, `.kiro/specs/` (multiple requirements/design/tasks SPEC sets), plus the large .md corpus (README ~700 lines, API_contract.md 182 KB, PROJECT_OVERVIEW, system_architecture, progress.md 55 KB, M25_FINAL_RECONCILIATION*.md, issues.md, enhancements.md, changelog.md, context.md, GETTING_STARTED, deployment_guide, github_push, README_PHASE_2_REMEDIATION, frontend/ folder docs, COLLABORATION_GUIDE). No non-markdown requirement/pitch document exists (§1).

**Known claimed gaps, verified in code:**
- **FR-31 (activity immutability):** the backend violates nothing — there is **no** PATCH/PUT activity endpoint, so the earlier-reported "PATCH endpoint violates immutability" is **not** true of the current code. The actual defect is the inverse: the **frontend** calls `PATCH /activities/{id}` (`activity-management-service.ts:123`) against a backend that has no such route (`api/activities.py`), so the edit page is guaranteed to 405. FR-32 (delete unassigned) also has no route.
- **FR-60..63:** basic filters exist; global admin search and the review-state/evidence/due/completion dimensions do not (§4.18). `ilike` makes the filter path PostgreSQL-only.
- **FR-110:** static health string only (§4.19).
- **Service worker:** absent (§4.24). **WebSocket:** absent (§4.23); notifications poll every 60 s by design ("the contract has no push" — frontend comment).

---

## 6. DISCREPANCIES: .md CLAIMS vs REALITY

1. **progress.md claims** "1,052/1,052 tests passing (100% pass rate)" (line 1580) and repeated "✅ PRODUCTION READY / READY FOR IMMEDIATE DEPLOYMENT" (lines 1015, 1125, 1214, 1424, 1575). **Reality (user-supplied fresh run, not re-run here):** 655 passed, 396 fixture errors, 2–3 collection errors. The repo root also contains `test-output.txt`, `test-output2.txt`, `test-output3.txt` (~180 KB each) — captured failures contradicting the 100 % claim. The 100 % claim is not reproducible from this tree.
2. **Missing pinned dependencies:** `email-validator`, `requests`, and `aiosqlite` are imported/needed but absent from `backend/requirements.txt` (verified: none present; venv has all three, masking the gap).
3. **`tests/diagnostics/pagination_perf_test.py`:** passes `pool_size=10` to `create_async_engine` (lines 41–48) while the test DB URL is `sqlite+aiosqlite` — SQLite's async pool does not accept `pool_size`, so the diagnostic errors out instead of measuring.
4. **Import-broken tests:** `tests/integration/test_session_title_debug.py:5` does `from starlette.testclient import ASGITransport` — `ASGITransport` lives in `httpx`, not `starlette.testclient`; verified live: starlette 0.36.3 raises `ImportError`. `tests/test_phase2_workflows.py` additionally `import requests` (not in requirements) and `import psycopg` (line 126, not installed) — collection errors confirmed structurally.
5. **issues.md describes a different repository** (`D:\ith-volunteering`, "frontend-only", "0 commits") — its audit claims do not describe this codebase and should not be trusted as evidence here.
6. **Stubs presented as features:** `api/blocks.py` is an admitted stub, while the docs/UI treat volunteer blocking as a delivered feature (§4.17). The 25 KB spoofing-detection service is dead code (§4.16), yet progress.md's M22 section reports it as complete.
7. **CI/deployment:** "production ready" with a frontend-only Dockerfile and frontend-only CI, no backend artifact, no rollback documentation.
8. **README is the honest outlier:** its own status line ("Some requirements remain incomplete or unverified. Automated test suites have outstanding failures, and production deployment has not been validated") matches reality far better than progress.md.

---

## 7. FINAL SUMMARY

**What it is.** A two-role (Admin/Member) attendance-and-volunteer-activity web app: GPS-polygon-verified check-in with mandatory live camera photo, presence monitoring, activity assignments with capped evidence and a verify/needs-changes review loop, Excel reporting, and an IndexedDB→`POST /sync` offline queue. There is no official PDF/deck/manual — only the .md corpus, whose pitch/rulebook sources are external and absent.

**Stack.** React 18 + TS + Vite + TanStack Query + leaflet + MediaPipe (frontend) / FastAPI + SQLAlchemy-async + Alembic (18 migrations) + **PostgreSQL** in production, SQLite in tests / openpyxl, APScheduler, shapely. Deployment tooling covers the frontend only.

**Database.** PostgreSQL (asyncpg), ~20 tables across attendance, presence, activities, evidence, reviews, templates, audit history, sync, spoofing (unused), devices, backups, notifications (unused), tickets.

**Feature score.** 13 full, 7 partial, 5 not implemented, of 25 → **≈ 66 % complete**. The biggest coherent holes: dead spoofing detection, stub volunteer blocks, notification system with no producers, no activity update/delete (with a frontend edit page that can never succeed), no admin leave/return alerting, frontend-only deployment, and a test suite whose real pass rate (~655 passing, hundreds of fixture/collection errors, missing pinned deps) contradicts the "1052/1052 production ready" claims in progress.md.

**Recommendations (implement nothing now):**
1. Add `email-validator`, `requests` (or remove the test dependency), `aiosqlite` to `backend/requirements.txt`; switch `pagination_perf_test.py` to a conditional pool config; import `ASGITransport` from `httpx`.
2. Decide FR-31: either remove the frontend edit page + `updateActivity`/`useUpdateActivity`, or add an explicit PATCH endpoint that only permits pre-publish edits (currently the seam is silently broken).
3. Wire spoofing detection into `attendance_service.check_in` / `presence_service.submit_location_update`, or delete the dead service and its migration claim.
4. Add notification producers (review decisions, ticket updates, leave events) — the plumbing exists and is unused.
5. Emit `RETURNED` in `submit_location_update` when a previously-OUTSIDE member is back inside, and alert admins on `LEFT`.
6. Enforce the 60 s video cap server-side (ffprobe or client-declared duration + spot check).
7. Add a real `/health` (DB round-trip, media dir writable), a backend Dockerfile + compose, and backend CI.
8. Fix `ilike` usage (portable `lower(col) like lower(:x)`) so the filter tests can run on the SQLite engine.
9. Re-baseline progress.md against an actual full-suite run instead of the 1052/1052 claim.
