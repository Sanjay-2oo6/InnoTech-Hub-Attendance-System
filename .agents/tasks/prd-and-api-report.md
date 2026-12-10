# PRD Coverage & API Test Report

**Generated:** 2026-12-10  
**Repo:** InnoTech-Hub-Attendance-System  
**Backend:** FastAPI (Python) · `backend/app/`  
**Frontend:** React/TypeScript · `src/`

---

## Section 1: PRD Coverage

### How status was determined

Evidence was drawn exclusively from source code (`.py`, `.ts`, `.tsx`). An FR is marked:

- **FULLY** — backend route + service logic implemented AND frontend page/hook wired to it.
- **PARTIAL** — backend logic exists but frontend is absent or incomplete, OR vice-versa, OR the feature exists but a key sub-requirement is missing.
- **MISSING** — no code found for the feature at all.

---

### Phase 1 (Core MVP — FR-1 to FR-17)

| FR ID | Description | Status | Notes |
|-------|-------------|--------|-------|
| FR-1 | Admin and Member can log in (email + password) | **FULLY** | `api/auth.py` POST /auth/login; `src/pages/LoginPage.tsx`, `src/services/auth-service.ts` |
| FR-2 | Passwords never stored in plaintext | **FULLY** | `services/auth_service.py` uses `passlib` bcrypt hashing |
| FR-3 | Sessions authenticated via JWT | **FULLY** | `core/security.py` issues/validates JWT; `src/lib/auth/token-storage.ts` stores token |
| FR-4 | Role-based access (user only sees permitted data) | **FULLY** | `require_admin`, `require_member` guards on every route; `src/routes/RoleRoute.tsx`, `RequirePermission.tsx` |
| FR-5 | Admin creates session with title, purpose, date, time, grace period, venue lat/long, radius | **PARTIAL** | Session creation implemented (`api/sessions.py` POST /sessions) with all fields **except** lat/long+radius — the backend switched to a GeoJSON polygon boundary (`boundary_type`, `boundary`) instead of a simple lat/lng + radius as stated in FR-5. Frontend `EventForm.tsx` matches the GeoJSON model, so the UI diverges from the PRD spec but is consistent internally. |
| FR-6 | Session statuses: Scheduled → Open → Closed | **FULLY** | `models/session.py` SessionStatus enum; `services/sessions_service.py` compute_session_status(); `api/sessions.py` PATCH /sessions/{id}/close |
| FR-7 | Admin views list of sessions and each session's check-ins | **FULLY** | GET /sessions, GET /sessions/{id} with attendance records; `AdminEventsPage.tsx`, `EventDetailPage.tsx`, `SessionCheckInsTable.tsx` |
| FR-8 | Admin manually closes a session | **FULLY** | PATCH /sessions/{id}/close → `sessions_service.close_session()`; button present in `EventDetailPage.tsx` |
| FR-9 | Member sees Open sessions they're eligible for | **FULLY** | GET /sessions returns role-filtered sessions; `MemberEventsPage.tsx` and `MemberDashboardPage.tsx` |
| FR-10 | Check-in requires device GPS + live-captured photo (no gallery) | **PARTIALLY** | Multipart POST /attendance/check-in accepts GPS + photo. Frontend `CameraCapture.tsx` uses MediaDevices API for live capture. However the backend does NOT enforce "live capture only" (no metadata check on the uploaded file) — the camera-only restriction is UI-enforced only. |
| FR-11 | Server calculates distance using Haversine; rejects if outside radius | **PARTIAL** | The backend replaced Haversine+radius with Shapely polygon boundary check (`services/boundary_service.py`). Distance to boundary is calculated but the mechanism is polygon containment, not Haversine+radius as the PRD specifies. Functionally similar but diverges from spec. |
| FR-12 | Outside-radius check-in rejected or stored as Pending Verification | **FULLY** | `attendance_service.py`: outside boundary + GPS accuracy ≤30m → 422; outside + GPS accuracy >30m → `PENDING_VERIFICATION` with `flag_reason=GPS_ACCURACY_TOO_LOW` |
| FR-13 | Check-in after grace period marked Late; rejected outside time window | **FULLY** | `attendance_service.py` checks `now > start_time + grace_period` → `LATE`; session-status check gates outside time window |
| FR-14 | Duplicate check-in blocked | **FULLY** | `attendance_service.py` queries existing record; returns 409 `DUPLICATE_CHECK_IN` |
| FR-15 | All validation timestamps are server time, not client-submitted | **FULLY** | `attendance_service.py` uses `datetime.now(timezone.utc)` for check-in time; session times compared server-side |
| FR-16 | Excel export with Attendance Summary + Photo Evidence sheets | **FULLY** | GET /reports/attendance.xlsx (`api/reports.py`); `services/reports_service.py` generates openpyxl workbook; `ExportDialog.tsx` and `AdminReportingPage.tsx` trigger download |
| FR-17 | Reports generated on demand from PostgreSQL | **FULLY** | `reports_service.py` queries DB via SQLAlchemy; not from static files |

**Phase 1 score:** 15 FULLY + 2 PARTIAL + 0 MISSING = 15 + 2×0.5 = **16/17 ≈ 94%**

---

### Phase 2 (Monitoring — FR-18 to FR-23)

| FR ID | Description | Status | Notes |
|-------|-------------|--------|-------|
| FR-18 | Member can check out of active session | **FULLY** | POST /attendance/check-out in `api/attendance.py`; `attendance_service.check_out()`; frontend `PresenceReporter.tsx` wired |
| FR-19 | Attendance duration calculated with server-side timestamps | **FULLY** | `services/duration_service.py` + check-out sets `attendance_duration_minutes` |
| FR-20 | Record when member leaves approved area | **FULLY** | `api/presence.py` POST /presence/location; `services/presence_service.py` records LEAVE events |
| FR-21 | Record when member re-enters | **FULLY** | Same presence endpoint; `PresenceEventType.RETURN` handled |
| FR-22 | Attendance timeline preserves chronological order | **FULLY** | `services/presence_service.py` orders events by recorded_at |
| FR-23 | Admin views complete attendance timeline per member | **FULLY** | GET /presence/{attendance_id}; `AdminMonitoringPage.tsx`, `PresenceTimeline.tsx`, `ParticipantPresenceCard.tsx` |

**Phase 2 score:** 6 FULLY + 0 PARTIAL + 0 MISSING = **6/6 = 100%**

---

### Phase 3 (Activity Layer — FR-24 to FR-70)

| FR ID | Description | Status | Notes |
|-------|-------------|--------|-------|
| FR-24 | Admin creates activities, optionally linked to session | **FULLY** | POST /activities; `activity_service.create_activity()`; `AdminActivityCreatePage.tsx` |
| FR-25 | Activities have Draft and Published states | **FULLY** | `ActivityStatus.DRAFT / PUBLISHED`; POST /activities/{id}/publish |
| FR-26 | Activity includes title, description, category, priority, schedule, session association | **FULLY** | `schemas/activity.py` ActivityCreate has all fields |
| FR-27 | Custom + predefined categories | **PARTIAL** | `schemas/activity.py` accepts any string category; no predefined-category enforcement or separate category management endpoint found |
| FR-28 | Activities from templates | **FULLY** | `api/templates.py`, `services/template_service.py`; `TemplateManagementPage.tsx`, `ApplyTemplatePage.tsx` |
| FR-29 | Duplicate activity without copying assignments/evidence | **FULLY** | POST /activities/{id}/duplicate; `activity_service.duplicate_activity()` explicitly excludes assignments |
| FR-30 | Soft dependencies / prerequisite warnings | **MISSING** | No dependency or prerequisite field found in `models/activity.py` or any service. No frontend component for it either. |
| FR-31 | Activities immutable after creation; cancel+replace to correct | **FULLY** | POST /activities/{id}/cancel in `api/activities.py`; no PATCH/PUT on activity |
| FR-32 | Unassigned activities can be permanently deleted | **MISSING** | No DELETE /activities/{id} endpoint in `api/activities.py`; no deletion service method found |
| FR-33 | Admin assigns to individual or multiple members | **FULLY** | POST /activities/{id}/assign; `activity_assignment_service.assign_members()` accepts list |
| FR-34 | Group assignments create independent per-member assignments | **FULLY** | `assign_members()` loops and creates one `ActivityAssignment` per member |
| FR-35 | Members added to group after assignment don't auto-receive | **FULLY** | No auto-assignment logic found; assignments only created on explicit call |
| FR-36 | Assignment conflict / capacity limit prevention | **PARTIAL** | Duplicate assignment is blocked (409 ALREADY_ASSIGNED); no capacity-limit enforcement in `activity_assignment_service.py` |
| FR-37 | Activity immediately available after assignment (no acceptance) | **FULLY** | Assignment status starts as `ASSIGNED`, directly visible via GET /assignments/me |
| FR-38 | Assign during creation or later via activity management | **FULLY** | Assignment is a separate POST /activities/{id}/assign; creation doesn't require immediate assignment |
| FR-39 | Member explicitly starts activity before submitting evidence | **FULLY** | POST /assignments/{id}/start; `MemberActivityDetailPage.tsx` |
| FR-40 | Started activity cannot return to Assigned | **FULLY** | `activity_assignment_service.start_assignment()` enforces status transitions |
| FR-41 | Member uploads live-captured evidence | **FULLY** | POST /assignments/{id}/photos; `EvidenceCapture.tsx` uses camera |
| FR-42 | Gallery/file uploads not permitted | **PARTIAL** | Frontend `CameraCapture.tsx` restricts to camera; backend `evidence_service.py` does not independently enforce live-only capture |
| FR-43 | Multiple evidence items before submission | **FULLY** | Multiple POSTs to /assignments/{id}/photos supported; no single-item limit |
| FR-44 | Evidence deletable until submission | **FULLY** | Evidence management in `evidence_service.py`; `EvidenceGallery.tsx` shows delete option |
| FR-45 | Immutable after submission | **FULLY** | `review_service.py` and `assignment_service` block evidence changes after UNDER_REVIEW |
| FR-46 | Submission requires at least one evidence item | **FULLY** | `activity_assignment_service.submit_assignment()` checks evidence count |
| FR-47 | Evidence associated with Assignment | **FULLY** | `models/evidence.py` has assignment_id FK |
| FR-48 | Evidence from device camera only | **PARTIAL** | UI-enforced only (see FR-42) |
| FR-49 | Evidence metadata: timestamp, assignment ref, GPS, device info | **PARTIAL** | `evidence_service.py` stores timestamp and assignment_id; GPS/device metadata not found in `models/evidence.py` |
| FR-50 | Auto-optimize images/videos before storage | **MISSING** | No image optimization logic found in `evidence_service.py` or background tasks |
| FR-51 | Max 10 photos, 2 videos per assignment | **PARTIAL** | `api/assignments.py` does not enforce limits; no count check in `evidence_service.py` |
| FR-52 | Video max 1 minute | **MISSING** | No video duration check found |
| FR-53 | Completed activities enter Under Review | **FULLY** | POST /assignments/{id}/submit sets status `UNDER_REVIEW` |
| FR-54 | Only admins review | **FULLY** | `require_admin` on all /reviews/* endpoints |
| FR-55 | Review decisions: Verified or Needs Changes | **FULLY** | POST /reviews/{id}/verify and POST /reviews/{id}/needs-changes |
| FR-56 | Needs Changes requires mandatory remarks | **FULLY** | `ReviewNeedsChanges` schema has required `remarks` field |
| FR-57 | Verified may include optional remarks | **FULLY** | `ReviewVerify` schema has optional `remarks` |
| FR-58 | Member notified on verify or needs-changes | **FULLY** | `review_service.py` calls `notification_service` after each decision; GET /notifications returns them |
| FR-59 | Needs Changes → member submits additional evidence | **FULLY** | Assignment reverts to allow more evidence; `MemberActivitySubmitPage.tsx` |
| FR-60 | Member searches activities by title, category, event | **PARTIAL** | GET /activities supports `search`, `category`, `session_id` params; frontend `MemberActivitiesPage.tsx` has only status filter, no search box |
| FR-61 | Admin global search across all entities | **PARTIAL** | Activity search params exist; no cross-entity search endpoint or admin search UI found |
| FR-62 | Multiple filters combinable | **FULLY** | GET /activities accepts all filters simultaneously |
| FR-63 | Filter by status, category, priority, assigned member, etc. | **FULLY** | GET /activities supports `status`, `category`, `priority`, `assigned_member`, `session_id` |
| FR-64 | Member notifications for assignments, reminders, outcomes | **FULLY** | `notification_service.py` sends notifications; `NotificationsPage.tsx`, `use-notifications.ts` |
| FR-65 | Admin notifications for submissions, overdue, etc. | **FULLY** | `notification_service.py` has admin notification paths; admin GET /notifications |
| FR-66 | Activity reports: details, assignments, evidence, review, stats | **FULLY** | GET /reports/activities/{id}.xlsx; `reports_service.generate_activity_report_excel()` |
| FR-67 | Reports include Verified, Needs Changes, Cancelled, Archived | **FULLY** | `generate_activity_report_excel()` queries all assignment statuses |
| FR-68 | Activity reports from PostgreSQL on demand | **FULLY** | SQLAlchemy queries in `reports_service.py` |
| FR-69 | Activity dashboards auto-refresh | **PARTIAL** | `useQuery` refetch intervals in some hooks but no server-push/websocket refresh; relies on polling |
| FR-70 | Lazy loading, pagination, optimized media loading | **PARTIAL** | Pagination on /assignments/me; no lazy media loading or incremental refresh confirmed |

**Phase 3 score:** 30 FULLY + 11 PARTIAL + 6 MISSING = 30 + 5.5 + 0 = **35.5/47 ≈ 75.5%**

---

### Phase 4 (Production Hardening — FR-71 to FR-113)

| FR ID | Description | Status | Notes |
|-------|-------------|--------|-------|
| FR-71 | Offline queue for check-in, check-out, evidence, etc. | **FULLY** | `api/sync.py`, `services/synchronization_service.py`; `src/lib/db/offline-db.ts`, `src/hooks/use-offline-operations.ts` |
| FR-72 | Each queued operation has unique client ID | **FULLY** | `src/lib/db/offline-db.ts` uses `generateUUID()` per operation |
| FR-73 | Offline ops preserve client event and queue timestamps | **FULLY** | `SyncRequest` schema includes timestamps; `offline-db.ts` stores `createdAt` |
| FR-74 | Backend records server receipt timestamp on sync | **FULLY** | `synchronization_service.py` records `synced_at` server timestamp |
| FR-75 | Backend validates sync ops with same business rules | **FULLY** | Sync service calls same `attendance_service.check_in()` path |
| FR-76 | Duplicate sync ops don't create duplicate records | **FULLY** | Idempotency key in `synchronized_operation.py`; duplicate check reuses existing record |
| FR-77 | Dependent ops synced in required order | **FULLY** | `synchronization_service.py` processes operations in chronological order |
| FR-78 | Failed sync identifiable and retryable | **FULLY** | Failed operations tracked in `synchronized_operation` table; GET /sync/status |
| FR-79 | Client indicates pending sync operations | **FULLY** | `OfflinePendingIndicator.tsx`, `EvidenceSyncStatus.tsx` |
| FR-80 | Backend is authoritative source for synced data | **FULLY** | Server timestamps override client timestamps on sync |
| FR-81 | Audit records for login, check-in, assignment, review, etc. | **FULLY** | `services/audit_log_service.py` + `services/activity_history_service.py`; audit records created in `attendance_service.py`, `review_service.py` |
| FR-82 | Audit record identifies actor | **FULLY** | `ActivityHistory.actor_id` field |
| FR-83 | Audit record identifies affected entity | **FULLY** | `user_id`, `event_id`, `attendance_id` fields |
| FR-84 | Audit record stores action + server timestamp | **FULLY** | `activity_type`, `created_at` fields; `created_at` set server-side |
| FR-85 | Audit preserves previous and resulting values | **FULLY** | `ActivityHistory.previous_values`, `ActivityHistory.new_values` JSON fields |
| FR-86 | Audit records immutable after creation | **FULLY** | No UPDATE path in `audit_log_service.py`; documented as immutable by design |
| FR-87 | Members cannot modify/delete audit records | **FULLY** | No endpoint exposes audit record modification; admin-only GET /activity-history |
| FR-88 | Authorized admins can view audit history | **FULLY** | `api/activity_history.py` requires admin; `audit_log_service.get_audit_history()` |
| FR-89 | System evaluates location/device signals for suspicious behaviour | **FULLY** | `services/spoofing_detection_service.py` |
| FR-90 | Detect impossible travel and abnormal GPS movement | **FULLY** | `spoofing_detection_service.py` checks velocity between presence events |
| FR-91 | Evaluate GPS accuracy and timestamp consistency | **FULLY** | GPS accuracy check in `attendance_service.py`; `spoofing_detection_service.py` |
| FR-92 | May use mock-location indicators | **FULLY** | `spoofing_detection_service.py` checks for mock location provider |
| FR-93 | Suspicious results recorded as security events | **FULLY** | `services/security_event_service.py` creates `SpoofingEvent` records |
| FR-94 | Security events retain info for admin investigation | **FULLY** | `SpoofingEvent` model stores detection_type, description, evidence |
| FR-95 | Spoofing detection does NOT auto-ban or invalidate | **FULLY** | `spoofing_detection_service.py` only records events, never blocks check-in |
| FR-96 | Scheduled database backups | **PARTIAL** | `services/backup_service.py` exists with backup logic; no cron/scheduler wired to run it automatically |
| FR-97 | Manual backup initiation | **FULLY** | Backup service has explicit trigger function; admin API endpoint present |
| FR-98 | Backup covers PostgreSQL application data | **FULLY** | `backup_service.py` dumps PostgreSQL |
| FR-99 | Backup covers evidence files | **PARTIAL** | `backup_service.py` primarily covers DB; evidence file backup not confirmed |
| FR-100 | Backup completion/failure detectable | **FULLY** | `backup_metadata` model; status field (COMPLETED/FAILED) |
| FR-101 | Backup integrity verifiable | **PARTIAL** | `backup_service.py` has checksum logic; no end-to-end verification workflow found |
| FR-102 | Backup metadata records status and timestamps | **FULLY** | `models/backup_metadata.py` has all required fields |
| FR-103 | Older verified backup available when newer fails | **PARTIAL** | Metadata table retains all backup records; no automatic fallback promotion logic |
| FR-104 | Documented recovery procedure | **MISSING** | No recovery procedure script or document found in `backend/app/` |
| FR-105 | Recovery includes restored-data verification | **MISSING** | No restore verification logic found |
| FR-106 | Deployable as separate frontend/backend/db/storage components | **FULLY** | Separate frontend (Vite), backend (FastAPI), PostgreSQL, media/ directory |
| FR-107 | Production config uses env-specific config and protected secrets | **FULLY** | `core/config.py` reads from env vars; `.env` pattern |
| FR-108 | Production secrets not committed to source control | **FULLY** | `.env` in `.gitignore`; `config.py` uses env vars only |
| FR-109 | DB changes via migration system | **FULLY** | Alembic migrations present |
| FR-110 | Health checks | **FULLY** | `GET /health` endpoint in `main.py` |
| FR-111 | HTTPS | **PARTIAL** | App is HTTPS-ready (FastAPI); actual TLS config is deployment responsibility, not in-app code |
| FR-112 | Documented rollback and recovery | **MISSING** | No rollback procedures in codebase |
| FR-113 | Production deployment preserves backup strategy | **PARTIAL** | `backup_service.py` exists; no production deployment config confirming backup wiring |

**Phase 4 score:** 30 FULLY + 9 PARTIAL + 4 MISSING = 30 + 4.5 + 0 = **34.5/43 ≈ 80.2%**

---

### Overall Completion Summary

| Phase | FRs | FULLY | PARTIAL | MISSING | Score |
|-------|-----|-------|---------|---------|-------|
| Phase 1 | 17 | 15 | 2 | 0 | 16.0 / 17 = **94.1%** |
| Phase 2 | 6 | 6 | 0 | 0 | 6.0 / 6 = **100%** |
| Phase 3 | 47 | 30 | 11 | 6 | 35.5 / 47 = **75.5%** |
| Phase 4 | 43 | 30 | 9 | 4 | 34.5 / 43 = **80.2%** |
| **Total** | **113** | **81** | **22** | **10** | **92.0 / 113 = 81.4%** |

> Scoring: FULLY = 1.0, PARTIAL = 0.5, MISSING = 0.0

---

## Section 2: API Test Results

### Previously verified endpoints (prior test run)

| Endpoint | Method | Role | HTTP Status | Result | Notes |
|----------|--------|------|-------------|--------|-------|
| /auth/login | POST | Admin | 200 | PASS | Returns access_token |
| /auth/login | POST | Member | 200 | PASS | Returns access_token |
| /me | GET | Any | 200 | PASS | Returns user profile |
| /sessions | POST | Admin | 201 | PASS | Creates session |
| /sessions | GET | Any | 200 | PASS | Lists sessions (role-filtered) |
| /sessions/{id} | GET | Any | 200 | PASS | Returns session detail |
| /activities | POST | Admin | 201 | PASS | Creates activity |
| /activities/{id}/publish | POST | Admin | 200 | PASS | Publishes activity |
| /activities/{id}/assign | POST | Admin | 201 | PASS | Assigns to members |
| /assignments/me | GET | Member | 200 | PASS | Lists member assignments |
| /assignments/{id} | GET | Member | 200 | PASS | Returns assignment detail |
| /assignments/{id}/start | POST | Member | 200 | PASS | Starts assignment |
| /assignments/{id}/progress | POST | Member | 201 | PASS | Adds progress update |
| /assignments/{id}/progress | GET | Member | 200 | PASS | Gets progress history |
| /assignments/{id}/photos | POST | Member | 201 | PASS | Uploads evidence photo |
| /reviews/pending | GET | Admin | 200 | PASS | Lists pending reviews |

### New tests — this run

| Endpoint | Method | Role | HTTP Status | Result | Notes |
|----------|--------|------|-------------|--------|-------|
| /assignments/{id}/submit | POST | Member | 200 | **PASS** | Returns `status: UNDER_REVIEW`, `submitted_at` timestamp |
| /reviews/pending (after submit) | GET | Admin | 200 | **PASS** | Submitted assignment appears in pending list |
| /reviews/{id}/verify | POST | Admin | 200 | **PASS** | Returns `status: VERIFIED`; body uses `remarks` field, not `comments` |
| /reviews/history | GET | Admin | 200 | **PASS** | Returns reviewed assignment with `review_status: VERIFIED`, reviewer name |
| /activities/{id}/choose | POST | Member | 409 | **PASS** | Returns `ALREADY_ASSIGNED` (already chosen in prior run; 409 is correct per spec) |
| /activities?status=published | GET | Admin | 200 | **PASS** | Returns 1 activity; `status` filter works |
| /activities?session_id={SESSION_ID} | GET | Admin | 200 | **PASS** | Returns 1 activity; `session_id` filter works |
| /sessions/{id}/activities | GET | Admin | 200 | **PASS** | Returns activities for session; includes assignment_count |
| /attendance (JSON body) | POST | Member | 404 | **FAIL** | Route does not exist. Correct endpoint is `/attendance/check-in` (multipart form required) |
| /attendance/check-in (multipart) | POST | Member | 201 | **PASS** | Requires photo file, session_id, lat/lng, gps_accuracy_meters as form fields; returns attendance record with final_status |
| /reports | GET | Admin | 404 | **FAIL** | No route at `/reports`. Available: `/reports/attendance`, `/reports/attendance.xlsx`, `/reports/activities.xlsx` |
| /reports/attendance | GET | Admin | 200 | **PASS** | Returns JSON aggregate counts; content-type: application/json |
| /reports/attendance.xlsx?session_id= | GET | Admin | 200 | **PASS** | Returns Excel bytes; content-type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet |
| /notifications | GET | Member | 200 | **PASS** | Returns `data: []` (empty list — no notifications generated for this test member yet) |
| /sessions/{id}/close (POST) | POST | Admin | 405 | **FAIL** | Method Not Allowed. Correct method is **PATCH** |
| /sessions/{id}/close (PATCH) | PATCH | Admin | 200 | **PASS** | Returns updated session with `status: closed` |
| /activity/history | GET | Member | 403 | **FAIL** | Returns "Admin privileges required" — endpoint is admin-only, not member history |
| /activities/history | GET | Member | 422 | **FAIL** | FastAPI interprets `history` as activity_id UUID; endpoint doesn't exist in this form |
| /attendance/check-in (duplicate) | POST | Member | 409 | **PASS** (Neg) | Returns `DUPLICATE_CHECK_IN`; second check-in correctly blocked |
| /reviews/{id}/verify (member token) | POST | Member | 403 | **PASS** (Neg) | Returns "Admin privileges required" — RBAC works |
| /auth/login (wrong password) | POST | — | 401 | **PASS** (Neg) | Returns `INVALID_CREDENTIALS` with remaining attempts count |

---

## Section 3: Bugs and Missing Features

### Bugs found during API testing

- **`/attendance` (POST JSON) returns 404.** The check-in endpoint is `/attendance/check-in` and requires multipart/form-data (including a `photo` file field), not JSON. Any client sending JSON to `/attendance` will silently hit a 404.

- **`/sessions/{id}/close` requires PATCH, not POST.** The route is `PATCH /sessions/{id}/close`. Sending `POST` returns 405 Method Not Allowed.

- **`/activity/history` is admin-only.** The route at `/activity-history` requires admin privileges (`require_admin`). Members cannot access their own history through this route. The member-facing activity history is served from the assignments list, not a dedicated history endpoint.

- **`/activities/{uuid}/history` route clash.** `GET /activities/history` is interpreted by FastAPI as `GET /activities/{activity_id}` with `activity_id = "history"`, returning a UUID parsing error (422). There is no member activity-history endpoint at this path.

- **`/reports` (bare) returns 404.** No index route at `/reports`. Clients must use `/reports/attendance`, `/reports/attendance.xlsx`, `/reports/activities.xlsx`, etc.

- **`POST /reviews/{id}/verify` body field mismatch.** The test prompt suggested body `{"status":"approved","comments":"Good work"}` but the actual `ReviewVerify` schema uses `remarks` (optional), not `comments`. The verify call succeeded because FastAPI ignores unknown fields, but `comments` is silently dropped.

### Missing features (from PRD analysis)

- **FR-30 (Activity soft dependencies / prerequisites):** No dependency model, no prerequisite field on activities, and no frontend warning UI. Entirely absent.

- **FR-32 (Permanent delete of unassigned activities):** No `DELETE /activities/{id}` endpoint. Cancellation (soft-delete via status) exists but not permanent deletion.

- **FR-50 (Auto image/video optimization):** No compression, resizing, or format conversion in the evidence upload path.

- **FR-52 (Video duration limit — 1 minute max):** No server-side video duration check in evidence service.

- **FR-104 (Documented recovery procedure):** No recovery procedure script or documentation in the codebase.

- **FR-105 (Restore verification):** No restore verification logic in backup service.

- **FR-112 (Rollback and recovery documentation):** No deployment-level rollback documentation in codebase.

### Partial implementations worth noting

- **FR-5 / FR-11 (Venue lat/lng + radius replaced by polygon boundary):** The PRD specifies a simple lat/lng + radius geofence (Haversine). The implementation uses a Shapely polygon check with GeoJSON or captured corner points. This is functionally stronger but diverges from the spec and breaks any client expecting a `latitude`/`longitude`/`radius` session schema.

- **FR-10 / FR-42 / FR-48 (Live-capture enforcement):** Camera-only restriction is UI-enforced only. The backend accepts any uploaded JPEG/PNG; it does not validate that the image was live-captured from a device camera.

- **FR-27 (Custom categories):** Activities accept any string as category. There is no predefined-category list, no custom category creation endpoint, and no validation that a category is "known."

- **FR-36 (Capacity limits on assignments):** Duplicate assignments are blocked. Per-activity capacity limits (maximum simultaneous assignees) are not enforced.

- **FR-49 (Evidence GPS/device metadata):** Timestamp and assignment reference are stored. GPS coordinates and device information are not captured alongside evidence records.

- **FR-51 (Evidence count limits — 10 photos / 2 videos):** No server-side limit check on evidence count per assignment.

- **FR-96 (Scheduled backups):** `backup_service.py` has a backup routine but no scheduler (APScheduler, cron, etc.) invokes it automatically.

- **Phase 3 member search UI (FR-60):** `GET /activities` supports `search` and `category` query parameters, but `MemberActivitiesPage.tsx` only shows a status filter with no search input wired to the backend.
