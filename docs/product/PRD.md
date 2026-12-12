# PRD.md — Product Requirements Document (Phase 1 / Core MVP)

> Scope: this PRD covers **Phase 1 only**, as defined on the pitch deck's roadmap slide. Phases
> 2–4 are summarized at the bottom for context but are explicitly **out of scope** for current
> development. See `development_roadmap.md` for how phases sequence over time.

## 1. Product summary

A web application where an **Admin** creates attendance sessions (title, date, time window, venue
coordinates + radius) and a **Member** checks in to an open session by submitting their GPS
location and a live-captured photo. The system validates the submission server-side and produces
an Excel export of the results.

> "Best first version: Admin + Member + GPS check-in + live photo + Excel export." — Pitch, slide 8

## 2. Goals (Phase 1)

1. Replace manual sign-in sheets with a verified digital check-in.
2. Prove a member was physically at the venue at check-in time (GPS geofence).
3. Prove the check-in was a live action, not a forwarded photo (live camera capture).
4. Give admins a clean, exportable record of who checked in, when, and from where.

## 3. Non-goals (Phase 1)

Explicitly deferred — do not build these now (see `enhancements.md` if an agent proposes one):

- Live/continuous venue monitoring, "left venue" / "returned" tracking (Phase 2)
- Check-out, duration calculation (Phase 2)
- Member activity submissions and review (Phase 3)
- Offline mode / sync queue (Phase 4)
- Audit logs, spoofing/anti-fraud detection beyond basic duplicate-check blocking (Phase 4)
- Corrections/dispute workflow (Phase 4)
- Flutter mobile app (later phase — Phase 1 is web-only)
- Any AI-powered features (pitch explicitly states "No AI API is required for the MVP")

## 4. User roles (Phase 1)

Per Rulebook §3 and Working Book §2, the full role model has 6 actors; Phase 1 only needs two:

| Role | Phase 1 permissions |
|---|---|
| **Admin** | Log in, create a session (title, date, start/end time, venue lat/long, radius), view list of sessions, view check-ins for a session, export Excel report. |
| **Member** | Log in, view open session(s) they're eligible for, submit check-in (GPS + live photo), view their own check-in confirmation/status. |

Coordinator, Auditor, and System Administrator roles from the source docs are **not** implemented
in Phase 1.

## 5. Functional requirements

### 5.1 Authentication
- FR-1: Admin and Member can log in with credentials (email/username + password).
- FR-2: Passwords are never stored in plaintext (see `rules_backend.md`).
- FR-3: Sessions are authenticated via JWT (see `API_contract.md`).
- FR-4: A logged-in user only sees data/actions permitted for their role.

### 5.2 Session management (Admin)
- FR-5: Admin can create a session with: title, purpose (optional text), date, start time, end
  time, grace period (minutes), venue latitude/longitude, allowed radius (meters).
- FR-6: A session has a status: `Scheduled` → `Open` → `Closed` (simplified from the full state
  model in Working Book §3.2 — Left Venue/Returned/Checked Out states are Phase 2).
- FR-7: Admin can view a list of their sessions and each session's checked-in members.
- FR-8: Admin can manually close a session.

### 5.3 Check-in (Member)
- FR-9: Member can see sessions currently in `Open` status that they're eligible for.
- FR-10: Member check-in requires: device GPS coordinates + a live-captured photo (no gallery
  upload — Rulebook §7.2).
- FR-11: Server calculates distance from venue coordinates (Haversine formula, Working Book §6.1)
  and accepts the check-in only if within `radius` (+ a small configurable accuracy tolerance).
- FR-12: A check-in outside the radius is rejected with a clear reason, or stored as `Pending
  Verification` if the rejection is due to poor GPS accuracy rather than confirmed distance
  (Working Book §6.2).
- FR-13: Check-in is only accepted while the session is `Open` and within its time window; a
  check-in after start time + grace period is marked `Late` rather than `Present`.
- FR-14: A member cannot check in twice for the same session (duplicate-check, Rulebook §6.1.5).
- FR-15: All timestamps used for validation are server time, not client-submitted time (Rulebook
  §7.3 "Device timestamp mismatch → use trusted server time").

### 5.4 Reporting
- FR-16: Admin can export an Excel workbook for a session containing at minimum an **Attendance
  Summary** sheet (Member ID, Name, Session, Date, Check-in time, Distance, Final Status) and a
  **Photo Evidence** reference sheet (Working Book §11.2, scoped down from the full 6-sheet
  structure — Presence Events/Activities/Corrections sheets are Phase 2+).
- FR-17: Exports are generated on demand from the PostgreSQL database (not hand-maintained files).

### 5.5 User accounts
Added after the original scope, which did not say how accounts are created. Numbered after the
last existing requirement so that no earlier ID changes.

- FR-114: An Admin creates Member accounts with a name, email and temporary password. There is no
  public sign-up.
- FR-115: An Admin can change a Member's name and email, and reset their password. Admin accounts
  cannot be created or edited this way; the first one is created at deployment
  (`backend/create_admin.py`).
- FR-116: Any logged-in user can change their own password by confirming the current one.
- FR-117: Changing or resetting a password signs that user out on every device.
- FR-118: An email belongs to one account only, ignoring upper/lower case, including at login.

## 6. Non-functional requirements

| Area | Requirement |
|---|---|
| Security | Role-based access; passwords hashed; JWT-protected endpoints; no secrets in client code or in Repo A. |
| Privacy | Location and photo evidence only collected for sessions that require it; not exposed to any role beyond Admin. |
| Reliability | Duplicate check-in attempts must never create a second record. |
| Usability | A first-time member should be able to check in with visible, clear guidance and error messages (Working Book §14.2). |
| Auditability (lightweight) | Every check-in record stores who/when/where — full audit-log tooling is Phase 4, but the underlying data must not be silently overwritten. |

## 7. Acceptance criteria (from Working Book §14.1, filtered to Phase 1)

| ID | Scenario | Expected result |
|---|---|---|
| F01 | Eligible member checks in inside radius and within time | Check-in recorded once, correct timestamp, status Present/Late as appropriate |
| F02 | Member attempts duplicate check-in | Duplicate blocked; original record unchanged |
| F03 | Member checks in outside radius | Rejected or `Pending Verification` per rule |
| F04 | GPS accuracy is poor | Retry prompt or `Pending Verification`, not silent accept/reject |
| F10 | Excel report generated | Totals and columns match what's in the database for that session |

F05–F09 (left/return, early checkout, offline sync, corrections, unauthorized report access) are
Phase 2–4 acceptance criteria and are listed here only so they aren't accidentally lost — track
them in `development_roadmap.md`.

## 8. Phase 2–4 summary (context only, not current scope)

| Phase | Focus |
|---|---|
| Phase 2 — Monitoring | Inside/outside tracking, left-venue alerts, check-out, duration calculation |
| Phase 3 — Activity layer | Member activity updates, evidence review, filters, extra report sheets |
| Phase 4 — Production hardening | Offline sync, audit logs, spoofing checks, backups, deployment |

Full detail in `development_roadmap.md`.

## 9. Phase 2 Product Requirements

> Scope: This section extends the original Phase 1 PRD. All Phase 1 functional and non-functional
> requirements remain valid unless explicitly superseded in future phases.

Phase 2 expands the Attendance & Activity Tracking Application from a verified attendance system
into a basic attendance monitoring system. The objective is to provide administrators with better
visibility into member presence throughout an event while preserving the simple and reliable
attendance workflow established during Phase 1.

### 9.1 Goals (Phase 2)

1. Extend attendance beyond a single check-in event.
2. Record when a member leaves and returns to the event venue.
3. Calculate the total duration of attendance for each member.
4. Provide administrators with a more complete attendance timeline.

### 9.2 Functional Requirements (Phase 2)

#### Attendance Monitoring

- FR-18: The system shall allow members to check out of an active session.
- FR-19: The system shall calculate attendance duration using server-side timestamps.
- FR-20: The system shall record when a member leaves the approved attendance area.
- FR-21: The system shall record when a member re-enters the approved attendance area.
- FR-22: A member's attendance timeline shall preserve the chronological order of all attendance events.
- FR-23: Administrators shall be able to view the complete attendance timeline for every member participating in a session.

#### Session Status Extension

The simplified attendance lifecycle introduced in Phase 1 is extended to include additional
attendance events required for monitoring.

The detailed business rules, status transitions, and validation logic are documented separately
within the project rule documentation and implementation documents.

### 9.3 Reporting

Phase 2 reporting extends the Phase 1 attendance report by incorporating attendance duration and
additional attendance events where applicable.

The detailed report structure will be defined within the reporting documentation during
implementation.

### 9.4 Non-Goals (Phase 2)

The following capabilities remain outside the scope of Phase 2:

- Member activity submissions.
- Activity evidence management.
- Offline synchronization.
- Advanced anti-spoofing detection.
- Complete audit logging.
- AI-assisted features.

These remain scheduled for later phases as described in
`development_roadmap.md`.

### 9.5 Acceptance Criteria (Phase 2)

| ID | Scenario | Expected Result |
|---|---|---|
| F11 | Member checks out normally | Attendance duration is calculated correctly |
| F12 | Member leaves the venue | Leave event is recorded |
| F13 | Member returns to the venue | Return event is recorded chronologically |
| F14 | Administrator views attendance timeline | Complete sequence of attendance events is displayed |
| F15 | Attendance report generated | Report includes Phase 2 attendance information where applicable |


## 10. Phase 3 Product Requirements

> Scope: This section extends the functionality introduced in Phases 1 and 2 by adding an Activity Management Layer. All previous phase requirements remain valid unless explicitly superseded. Phase 3 introduces activity planning, execution, evidence collection, review, advanced filtering, and activity reporting while preserving the attendance and monitoring workflows established during earlier phases.

Phase 3 transforms the Attendance & Activity Tracking Application into an operational event management platform. Administrators can create and assign activities, members execute assigned work, upload evidence of completion, and submit assignments for administrator review. Phase 3 focuses on activity assignment and evidence-based verification while preserving the attendance workflows established during earlier phases.

### 10.1 Goals (Phase 3)

1. Enable administrators to create, organize, and assign operational activities.
2. Allow members to complete assigned activities by submitting evidence of completed work.
3. Provide administrators with a complete review workflow before accepting completed work.
4. Provide a structured assignment submission and review workflow.
5. Extend reporting with activity execution, review outcomes, and evidence summaries.

### 10.2 Functional Requirements (Phase 3)

#### Activity Management

- **FR-24:** Administrators shall create activities independently or associate them with an attendance session.
- **FR-25:** Activities shall support **Draft** and **Published** states before becoming available for execution.
- **FR-26:** Activities shall include a title, description, category, priority, schedule, and an optional attendance session association.
- **FR-27:** Categories shall support both predefined system categories and administrator-created custom categories.
- **FR-28:** Activities may be created manually or from event-type templates.
- **FR-29:** Activities may be duplicated to simplify planning, but duplicated activities shall not copy assignments, evidence, reviews, notifications, or historical data.
- **FR-30:** Activities shall support soft dependencies that warn members when prerequisite activities remain incomplete without preventing execution.
- **FR-31:** Activities shall be editable only while in Draft. Once published, corrections shall be made by cancelling the original activity and creating a new activity.
- **FR-32:** Activities that have not yet been assigned may be permanently deleted by an administrator.

#### Activity Assignment

- **FR-33:** Administrators shall assign activities to individual members, multiple members, or groups.
- **FR-34:** Group assignments shall create independent assignments for every assigned member.
- **FR-35:** Members added to a group after assignment shall not automatically receive previously assigned activities.
- **FR-36:** Assignment conflicts caused by overlapping schedules or assignment capacity limits shall prevent additional assignments until resolved.
- **FR-37:** Activities shall become immediately available to assigned members without requiring member acceptance.
- **FR-38:** Administrators may assign members during activity creation or later through activity management.

#### Activity Execution

- **FR-39:** Members shall explicitly start an activity before submitting evidence.
- **FR-40:** Once started, an activity cannot return to the Assigned state.
- **FR-41:** Members shall upload live-captured evidence while completing an assigned activity.
- **FR-42:** Gallery uploads and file uploads shall not be permitted.
- **FR-43:** Members may upload multiple evidence items before submitting an assignment.
- **FR-44:** Evidence may be deleted or recaptured until the assignment is submitted for review.
- **FR-45:** After submission for review, assignments become immutable and cannot be modified by members.
- **FR-46:** Assignment submission shall require at least one evidence item.
#### Evidence Management

- **FR-47:** Evidence shall be associated directly with an Assignment.
- **FR-48:** Evidence shall be captured using the device camera only.
- **FR-49:** The system shall automatically attach metadata including timestamp, assignment reference, GPS information (where applicable), and device information.
- **FR-50:** Images and videos shall be automatically optimized while preserving evidentiary quality before storage.
- **FR-51:** Members may upload a maximum of ten photographs and two videos for each assignment.
- **FR-52:** Each uploaded video shall be limited to a maximum duration of one minute.

#### Review Workflow

- **FR-53:** Completed activities shall enter an **Under Review** state.
- **FR-54:** Only administrators may review submitted activities. Any administrator may manage sessions, activities, templates and reviews, including those created by another administrator.
- **FR-55:** Review decisions shall consist of **Verified** or **Needs Changes**.
- **FR-56:** Selecting **Needs Changes** shall require mandatory reviewer remarks explaining the requested corrections.
- **FR-57:** Selecting **Verified** may include optional reviewer remarks.
- **FR-58:** Members shall receive notifications when activities are verified or require changes.
- **FR-59:** Members responding to **Needs Changes** shall submit additional evidence without modifying previously submitted records.

#### Search and Filtering

- **FR-60:** Members shall search activities by title, category, and event.
- **FR-61:** Administrators shall support global search across activities, members, events, sessions, categories, and priorities.
- **FR-62:** Multiple filters shall be combined to refine search results.
- **FR-63:** Filtering shall support activity status, category, priority, assigned member, group, session, event, review state, due status, evidence availability, and completion state.

#### Notifications

- **FR-64:** Members shall receive notifications for activity assignments, due reminders, overdue activities, review outcomes, cancellations, and other significant activity state changes.
- **FR-65:** Administrators shall receive notifications for activity assignments, activity submissions awaiting review, activity cancellations, overdue activities, and review actions requiring attention.

#### Reporting

- **FR-66:** Activity reports shall include activity details, assignments, Evidence Summary, evidence summary, review outcome, completion information, priority, category, session association, and activity statistics.
- **FR-67:** Reports shall include all activity outcomes, including **Verified**, **Needs Changes**, **Cancelled**, **Archived**, and **Completed** activities.
- **FR-68:** Activity reports shall continue to be generated on demand from the PostgreSQL database.

#### Performance

- **FR-69:** Activity dashboards shall support automatic refresh during active events.
- **FR-70:** Large datasets shall implement lazy loading, pagination, optimized media loading, cached server responses where appropriate, and incremental refresh strategies.

### 10.3 Reporting

Phase 3 extends reporting beyond attendance by introducing comprehensive activity reporting.

Reports include:

- Activity Summary
- Assignment Summary
- Progress Timeline
- Evidence Summary
- Review Summary
- Activity Statistics

Reports remain generated on demand and are available for archived activities.

### 10.4 Non-Goals (Phase 3)

The following capabilities remain outside the scope of Phase 3:

- Event communication or chat.
- Activity comments or discussion threads.
- Recurring activity scheduling.
- Spreadsheet or CSV activity import.
- Multiple reviewers per activity.
- Member access to archived activities.
- Permanent offline activity execution without synchronization.
- AI-assisted activity verification.

These remain scheduled for future phases as described in `development_roadmap.md`.

### 10.5 Acceptance Criteria (Phase 3)

| ID | Scenario | Expected Result |
|----|----------|-----------------|
| F16 | Administrator creates an activity | Activity is created with all required information and becomes available after publication |
| F17 | Administrator assigns an activity | Assigned members immediately receive the activity notification |
| F18 | Member starts an activity | Activity enters **In Progress** and the start time is recorded |
| F19 | Member uploads live evidence | Evidence is recorded successfully. |
| F20 | Member attempts gallery or file upload | Submission is rejected; only live capture is permitted |
| F21 | Member submits without evidence | Submission is blocked with a validation message. |
| F22 | Administrator requests changes | Member receives mandatory reviewer remarks and may submit additional evidence |
| F23 | Administrator verifies an activity | Activity becomes **Verified** and the member receives a confirmation notification |
| F24 | Administrator generates an activity report | Report contains activity, assignment, evidence, review, and statistical information |
| F25 | Administrator generates a report for archived activities | Archived activities remain available for reporting and auditing |


# 11. Phase 4 Product Requirements

> Scope: This section extends the previous phases with production-hardening capabilities. Phase 4
> focuses on reliability, auditability, security monitoring, backup/recovery, and production
> deployment. Existing Phase 1–3 business workflows remain unchanged unless explicitly stated
> otherwise.

Phase 4 prepares the Attendance & Activity Tracking Application for reliable operation in
production environments.

The phase focuses on five areas:

1. Offline synchronization
2. Audit logging
3. Spoofing and suspicious-activity detection
4. Backup and recovery
5. Production deployment

---

## 11.1 Goals (Phase 4)

1. Allow supported member operations to continue when connectivity is temporarily unavailable.
2. Preserve and synchronize offline operations reliably without creating duplicate records.
3. Maintain an immutable record of security- and business-significant actions.
4. Detect suspicious attendance and location behaviour without claiming guaranteed spoofing prevention.
5. Protect application data through verified backups and documented recovery procedures.
6. Prepare the application for secure and repeatable production deployment.

---

## 11.2 Functional Requirements (Phase 4)

### Offline Synchronization

- **FR-71:** The system shall support offline queuing for check-in, check-out, presence updates, activity evidence upload, activity submission, and emergency ticket creation.
- **FR-72:** Each queued offline operation shall have a unique client-generated identifier.
- **FR-73:** Each offline operation shall preserve its client event timestamp and local queue creation timestamp.
- **FR-74:** The backend shall record the server receipt timestamp when an offline operation is synchronized.
- **FR-75:** The backend shall validate synchronized operations using the same applicable business rules used for online operations.
- **FR-76:** Synchronizing the same offline operation more than once shall not create duplicate business records.
- **FR-77:** Dependent offline operations shall be synchronized in the required order.
- **FR-78:** Failed synchronization attempts shall remain identifiable and retryable.
- **FR-79:** The client shall clearly indicate when supported operations remain pending synchronization.
- **FR-80:** The backend shall remain the authoritative source of truth for synchronized data.

### Audit Logging

- **FR-81:** The system shall create audit records for login, check-in, check-out, activity assignment, evidence submission, review decisions, emergency actions, and administrative changes.
- **FR-82:** Each audit record shall identify the actor responsible for the action.
- **FR-83:** Each audit record shall identify the affected entity where applicable.
- **FR-84:** Each audit record shall record the action performed and the server-side timestamp.
- **FR-85:** Where applicable, audit records shall preserve relevant previous and resulting values for changes.
- **FR-86:** Audit records shall be immutable after creation.
- **FR-87:** Members shall not be permitted to modify or delete audit records.
- **FR-88:** Authorized administrators shall be able to view relevant audit history.

### Spoofing and Suspicious-Activity Detection

- **FR-89:** The system shall evaluate available attendance and location signals for suspicious behaviour.
- **FR-90:** The system shall support detection of impossible travel and abnormal GPS movement.
- **FR-91:** The system shall evaluate GPS accuracy and timestamp consistency for suspicious conditions.
- **FR-92:** Where reliable platform information is available, the system may use mock-location indicators as an additional suspicious signal.
- **FR-93:** Suspicious detection results shall be recorded as security events.
- **FR-94:** Security events shall retain sufficient information for authorized administrators to investigate the detected condition.
- **FR-95:** Spoofing detection shall not automatically ban a member or invalidate an attendance record solely because a suspicious signal was detected.

### Backup and Recovery

- **FR-96:** The system shall support scheduled backups of application data.
- **FR-97:** The system shall support authorized manual backup initiation.
- **FR-98:** The backup strategy shall include PostgreSQL application data.
- **FR-99:** The backup strategy shall include evidence files stored outside PostgreSQL.
- **FR-100:** Backup completion and failure shall be detectable.
- **FR-101:** Backup integrity shall be verifiable.
- **FR-102:** Backup metadata shall record the relevant backup status and timestamps.
- **FR-103:** Previously verified backups shall remain available when a newer backup fails.
- **FR-104:** The project shall maintain a documented recovery procedure using a verified backup.
- **FR-105:** Recovery shall include verification of restored data before the system returns to normal operation.

### Production Deployment

- **FR-106:** The application shall support deployment as separate frontend, backend, database, and evidence-storage components.
- **FR-107:** Production configuration shall use environment-specific configuration and protected secrets.
- **FR-108:** Production secrets shall not be committed to source control or exposed through client-side code.
- **FR-109:** Production database changes shall be applied through the project's migration system.
- **FR-110:** Production services shall provide appropriate health checks.
- **FR-111:** Production application traffic shall use HTTPS.
- **FR-112:** The deployment process shall include documented rollback and recovery procedures.
- **FR-113:** Production deployment shall preserve the configured backup and recovery strategy.