# development_roadmap.md — Phase Plan & Phase 1 Milestones

## 1. Full roadmap (from Pitch, slide 8)

| Phase | Focus | Status |
|---|---|---|
| **Phase 1 — Core MVP** | Admin login, member login, session creation, GPS check-in, live photo, Excel export | **In progress** (current phase) |
| Phase 2 — Monitoring | Inside/outside tracking, left-venue alerts, check-out, duration calculation | Not started |
| Phase 3 — Activity layer | Member activity updates, evidence review, filters, extra report sheets | Not started |
| Phase 4 — Production hardening | Offline sync, audit logs, spoofing checks, backups, deployment | Not started |

Only Phase 1 is broken into milestones below. Later phases get their own milestone breakdown once
Phase 1 is stable — don't pre-plan their internals now (avoids the plan going stale before it's
relevant).

## 2. Phase 1 milestones

Both developers are new to shipping projects and to collaborative git — milestones are
deliberately small and sequenced so each one produces something demoable.

### Milestone 0 — Environment & scaffolding (both)
- Repo B created with `main`/`frontend`/`backend` branches.
- Backend: FastAPI skeleton boots, connects to local PostgreSQL, one health-check endpoint.
- Frontend: Vite + React + Tailwind + shadcn scaffolded, boots to a blank styled page.
- **Definition of done:** `deployment_guide.md` steps work end-to-end on both developers' machines.

### Milestone 1 — Auth (backend-led, frontend follows)
- Backend: `users` table + migration, `POST /auth/login`, `GET /me`, JWT issuing/verification.
- Frontend: login page, stores JWT, redirects based on role.
- **Definition of done:** Admin and member (seeded manually) can log in and see a role-appropriate
  blank dashboard.

### Milestone 2 — Session creation (backend-led, frontend follows)
- Backend: `sessions` table + migration, `POST /sessions`, `GET /sessions`, `GET /sessions/{id}`.
- Frontend: admin "Create Session" form, session list view.
- **Definition of done:** Admin can create a session through the UI and see it in a list.

### Milestone 3 — Check-in (both, tightly coupled — coordinate closely)
- Backend: `attendance_records` table + migration, Haversine distance service, `POST
  /attendance/check-in` with full validation (radius, time window, duplicate, accuracy).
- Frontend: member session view, live camera capture flow, GPS permission flow, check-in
  submission with success/error states.
- **Definition of done:** F01–F04 from `PRD.md §7` all pass manually.

### Milestone 4 — Reporting
- Backend: `GET /reports/attendance.xlsx` using openpyxl.
- Frontend: "Export" button on admin session detail view.
- **Definition of done:** F10 from `PRD.md §7` passes; exported file opens correctly in Excel/Sheets.

### Milestone 5 — Polish pass
- Frontend: apply the "premium feel" guidance from `rules_frontend.md §3` across all Phase 1
  screens — this is deliberately its own milestone rather than done piecemeal, so it doesn't get
  skipped under time pressure.
- Both: fix anything on the acceptance-criteria list that's still failing.
- **Definition of done:** A full walkthrough (login → create session → check in as member → export
  report) works without errors and looks intentional, not placeholder.

## 3. Dependencies between frontend and backend

| Frontend needs from backend | Backend needs from frontend |
|---|---|
| Stable `API_contract.md` before building a screen against it | None structurally — backend can be built and tested (via `/docs` or a REST client) ahead of the UI |
| Seeded admin/member accounts for manual testing | Realistic expectations on what browser APIs can/can't guarantee (e.g., GPS accuracy varies) |

Because the backend can be developed and tested independently (via FastAPI's `/docs` or a tool
like Postman/Insomnia), it's reasonable for the backend developer to run slightly ahead on each
milestone. The frontend developer should not block on a fully-polished backend — build against the
documented contract and adjust once the real endpoint is ready.

## 4. Exit criteria for Phase 1 (moving to Phase 2)

- All acceptance criteria in `PRD.md §7` pass.
- `progress.md` shows all Milestone 0–5 items complete.
- A short demo (per Milestone 5) can be given without manual workarounds.
- Any deferred ideas relevant to Phase 2 are captured in `enhancements.md` for review before
  Phase 2 planning begins.

## 5. Phase 2 milestones

Phase 2 extends the Core MVP by introducing attendance monitoring throughout an active session.
Unlike Phase 1, which verifies a member's arrival, Phase 2 verifies continued participation until
the session ends.

### Milestone 1 — Presence monitoring (backend-led, frontend follows)

- Backend:
  - `presence_events` table + migration.
  - Automatic presence event recording.
  - Inside / Outside venue detection.
  - Presence timeline generation.
- Frontend:
  - Live attendance status indicator.
  - Current inside/outside status.
  - Presence timeline view.

**Definition of done:** Members' movement relative to the venue is recorded correctly and visible
to administrators.

---

### Milestone 2 — Leave / Return workflow (both)

- Backend:
  - Detect `Left Venue` and `Returned` events.
  - Calculate outside duration.
  - Apply configurable exit tolerance.
- Frontend:
  - Display leave and return notifications.
  - Show current attendance state.
  - Display outside duration where applicable.

**Definition of done:** Leaving and returning to the venue correctly updates attendance events and
session state.

---

### Milestone 3 — Check-out & duration (backend-led, frontend follows)

- Backend:
  - `POST /attendance/check-out`.
  - Attendance duration calculation.
  - Final attendance calculation.
- Frontend:
  - Check-out workflow.
  - Attendance summary.
  - Session completion screen.

**Definition of done:** Members complete attendance through check-out, and attendance duration is
calculated correctly.

---

### Milestone 4 — Live monitoring & reporting (both)

- Backend:
  - Live attendance dashboard endpoints.
  - Extended Excel reporting.
  - Presence event reporting.
- Frontend:
  - Live administrator dashboard.
  - Presence timeline.
  - Updated reporting interface.

**Definition of done:** Administrators can monitor attendance during a live session and export the
extended attendance report.

---

### Milestone 5 — Phase 2 validation

- Both:
  - Validate attendance lifecycle.
  - Verify presence calculations.
  - Verify duration calculations.
  - Verify reporting accuracy.
  - Resolve remaining implementation issues.

**Definition of done:** A complete attendance session (login → session creation → check-in →
presence monitoring → leave/return → check-out → report generation) can be demonstrated without
manual intervention.

## 6. Exit criteria for Phase 2

- All Phase 2 milestones are complete.
- Attendance monitoring functions correctly.
- Presence events are recorded accurately.
- Attendance duration is calculated correctly.
- Extended attendance reports generate successfully.
- Any deferred ideas relevant to Phase 3 are captured in `enhancements.md` before Phase 3 planning
  begins.

  ## 7. Phase 3 milestones

Phase 3 introduces the activity layer on top of the existing attendance system. Members work on
activities assigned by administrators, submit progress and evidence under those assignments, and
administrators review the submitted work.

### Milestone 1 — Activity foundation (backend-led, frontend follows)

- Backend:
  - Activity and activity-assignment data model and migrations.
  - Activity creation and management.
  - Assignment of activities to members.
  - Assignment status and lifecycle handling.
  - Activity-related API endpoints.
- Frontend:
  - Administrator activity management interface.
  - Activity assignment interface.
  - Member view of assigned activities.
  - Assignment status display.

**Definition of done:** Administrators can create activities and assign them to members, and assigned
members can see their assignments through the UI.

---

### Milestone 2 — Progress updates (both)

- Backend:
  - Activity progress update model and migration.
  - Progress update creation and retrieval.
  - Progress timeline generation.
  - Validation that progress updates belong to the correct activity assignment.
- Frontend:
  - Progress update submission interface.
  - Assignment progress timeline.
  - Progress status and history display.

**Definition of done:** Members can submit progress updates under their assigned activities, and the
complete progress timeline is visible in the assignment context.

---

### Milestone 3 — Evidence submission (both)

- Backend:
  - Evidence submission handling.
  - Evidence validation and storage metadata.
  - Association of evidence with the correct activity assignment and progress.
  - Evidence retrieval for members and administrators.
- Frontend:
  - Evidence submission interface.
  - Evidence history under the relevant assignment.
  - Submission status and error handling.

**Definition of done:** Members can submit evidence for their assigned activities, and administrators
can retrieve the evidence from the corresponding assignment.

---

### Milestone 4 — Activity review & reporting (both)

- Backend:
  - Activity evidence review workflow.
  - Review decision handling.
  - Review history.
  - Activity-related filtering.
  - Additional activity/report data in Excel exports.
- Frontend:
  - Administrator activity review interface.
  - Evidence review workflow.
  - Activity and assignment filters.
  - Updated reporting interface.

**Definition of done:** Administrators can review submitted activity evidence, record review
decisions, filter activity information, and export the extended report.

---

### Milestone 5 — Phase 3 validation

- Both:
  - Validate activity creation and assignment.
  - Verify progress update ownership and ordering.
  - Verify evidence submission and retrieval.
  - Verify review decisions and history.
  - Verify activity filters.
  - Verify extended reporting.
  - Resolve remaining implementation issues.

**Definition of done:** A complete activity workflow (activity creation → assignment → progress
updates → evidence submission → administrator review → reporting) can be demonstrated without
manual intervention.

## 8. Exit criteria for Phase 3

- All Phase 3 milestones are complete.
- Activities can be created and assigned correctly.
- Members can manage progress under their assignments.
- Evidence is associated with the correct assignment and progress context.
- Administrators can review submitted evidence.
- Activity filtering works correctly.
- Extended reports generate successfully.
- Any deferred ideas relevant to Phase 4 are captured in `enhancements.md` before Phase 4 planning
  begins.

## 9. Phase 4 milestones

Phase 4 hardens the completed attendance and activity system for production use. It focuses on
offline synchronization, auditability, suspicious-activity detection, backup and recovery, and
deployment.

Background processing is supporting infrastructure for these capabilities and is not treated as a
separate Phase 4 feature.

### Milestone 1 — Offline foundation

- Frontend:
  - Persistent offline queue using IndexedDB or equivalent persistent client-side storage.
  - Unique client-generated operation IDs.
  - Offline operation persistence across page reloads and application restarts.
  - Offline-capable navigation for locally available functionality.
  - Clear distinction between locally stored data and server-confirmed data.
- Backend:
  - Synchronization API contract and synchronization handling.
  - Validation of synchronized operations using the same applicable business rules as online
    operations.

**Definition of done:** Supported operations can be created while offline, persist locally, and are
ready for synchronization without treating local state as server-authoritative.

---

### Milestone 2 — Synchronization

- Backend:
  - Synchronization service.
  - Idempotent operation processing.
  - Business validation through the appropriate business service.
  - Synchronization result handling.
  - Conflict and invalid-payload handling.
- Frontend:
  - Connectivity status.
  - Automatic synchronization after connectivity is restored.
  - Synchronization progress and failure feedback.
  - Operation ordering and dependency handling.
  - Retry handling using the same operation ID.
  - Partial synchronization failure handling.
  - Evidence synchronization before dependent activity submission.

**Definition of done:** Offline operations synchronize correctly after reconnection, preserve required
ordering and dependencies, and repeated retries do not create duplicate records.

---

### Milestone 3 — Audit & security monitoring

- Backend:
  - Immutable, append-only audit logging.
  - Audit records for relevant authentication, attendance, activity, evidence, review,
    administrative, security, and backup actions.
  - Suspicious-activity and spoofing event recording.
  - Reliable platform-signal processing for suspicious activity.
  - Security event status and resolution workflow.
- Frontend:
  - Administrator audit-log interface.
  - Security-event interface.
  - Suspicious-activity information display.
  - Security event resolution workflow for authorized administrators.
  - Read-only presentation of audit history.

The system must not treat spoofing detection as guaranteed. The frontend must not independently
determine spoofing, automatically ban users, invalidate attendance, or make disciplinary decisions.

**Definition of done:** Relevant system actions are auditable, suspicious activity can be surfaced
through backend-generated security events, and authorized administrators can investigate and resolve
security events.

---

### Milestone 4 — Backup & recovery

- Backend:
  - Full, Incremental, and Differential backup support.
  - Backup metadata tracking.
  - Backup status and verification tracking.
  - Backup retention handling.
  - Backup failure handling.
  - Recovery validation.
- Frontend:
  - Administrator backup management interface.
  - Backup history and details.
  - Verification status display.
  - Recovery-point safety feedback.

Backup files remain external to PostgreSQL; PostgreSQL stores the associated backup metadata.

A newly created but failed or unverified backup must not replace an older verified recovery point.

**Definition of done:** Administrators can view backup history and verification status, valid recovery
points remain identifiable, and recovery procedures can be verified successfully.

---

### Milestone 5 — Production UX & deployment hardening

- Backend:
  - Production configuration validation.
  - Secure environment configuration.
  - Production logging and error handling.
  - Background processing isolation from request handling.
  - Deployment configuration.
  - Health and readiness verification.
- Frontend:
  - Production loading, empty, and error states.
  - Offline and synchronization feedback.
  - Responsive behavior.
  - Accessibility validation.
  - Route protection.
  - Safe user-facing error messages.
  - Background processing feedback where applicable.
- Both:
  - Production deployment.
  - Configuration verification.
  - API and frontend integration verification.
  - Regression testing.

**Definition of done:** The complete system can be deployed using the documented deployment process
and operates correctly with production configuration, safe error handling, responsive UI,
accessibility support, and the Phase 4 hardening features enabled.

---

### Milestone 6 — Phase 4 final verification

- Both:
  - Verify offline operation and persistence.
  - Verify synchronization ordering and idempotency.
  - Verify partial synchronization failures.
  - Verify audit-log immutability and authorization.
  - Verify suspicious-activity handling.
  - Verify security event resolution.
  - Verify backup creation and verification.
  - Verify recovery-point safety.
  - Verify deployment and environment configuration.
  - Verify frontend/backend contract consistency.
  - Run regression tests across Phases 1–4.
  - Resolve remaining production issues.

**Definition of done:** The complete system (authentication → session creation → check-in → presence
monitoring → check-out → activity workflow → offline synchronization → audit/security monitoring →
backup/recovery → production deployment) can be demonstrated successfully without manual
workarounds.

## 10. Exit criteria for Phase 4

- All Phase 4 milestones are complete.
- Offline-supported operations persist correctly.
- Synchronization is idempotent and preserves required ordering and dependencies.
- Audit logs are immutable and appropriately protected.
- Suspicious-activity events are recorded and handled without unsupported automatic disciplinary
  decisions.
- Verified backups and recovery points are available.
- Recovery procedures have been validated.
- Production deployment succeeds using `deployment_guide.md`.
- Frontend and backend remain consistent with their documented contracts and rules.
- Loading, empty, error, responsive, accessibility, and authentication behavior have been verified.
- Regression testing across the complete system passes.
- The production system can be demonstrated without manual workarounds.
- Any future improvements are captured in `enhancements.md`.