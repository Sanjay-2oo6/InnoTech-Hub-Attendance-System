# system_architecture.md — Technical Architecture (Phase 1)

## 1. Stack decision

| Layer | Choice | Why |
|---|---|---|
| Frontend | **React + TypeScript + Vite**, styled with **Tailwind CSS** + **shadcn/ui** (Radix primitives), motion via **Framer Motion** | Chosen for a rich, premium-feeling UI (per project decision) with a huge learning-resource base — good fit for a first-time frontend developer working with an AI agent. Flutter is deferred to a later phase. |
| Backend | **FastAPI** (Python) | Matches the original pitch/architecture; async-friendly, auto-generates OpenAPI docs which doubles as a live version of `API_contract.md`. |
| Database | **PostgreSQL** | Project decision (overrides the pitch's Excel-only suggestion) — a real relational database is easier for two beginners to reason about than direct spreadsheet I/O, and it still supports Excel export as a report format rather than as the system of record. |
| ORM / migrations | **SQLAlchemy** + **Alembic** | Standard pairing with FastAPI; migrations give a reviewable history of schema changes. |
| Auth | **JWT** (access token), passwords hashed with **bcrypt/argon2** | Simple, stateless, well-documented for beginners. |
| Reporting | **openpyxl** | Generates the Excel export from PostgreSQL query results on demand. |
| Dev environment | Local only (see `deployment_guide.md`) | Per project decision — cloud deployment is future work. |

This stack fulfills the same architectural intent as the pitch deck's "Flutter + FastAPI + Excel"
diagram (slide 7), with Flutter replaced by a web frontend for now and Excel demoted from storage
to export format, and PostgreSQL added as the system of record.

## 2. High-level component diagram

```
┌─────────────────────────┐        HTTPS/JSON        ┌──────────────────────────┐
│   React + TS Frontend   │ ───────────────────────▶ │      FastAPI Backend     │
│  (Vite, Tailwind,       │ ◀─────────────────────── │  (business rules, auth,  │
│   shadcn/ui)            │        JWT-authed         │   validation)            │
└─────────────────────────┘                           └───────────┬──────────────┘
                                                                    │ SQL (SQLAlchemy)
                                                                    ▼
                                                        ┌──────────────────────────┐
                                                        │       PostgreSQL         │
                                                        │  (system of record)      │
                                                        └───────────┬──────────────┘
                                                                    │ on-demand export
                                                                    ▼
                                                        ┌──────────────────────────┐
                                                        │  openpyxl .xlsx report   │
                                                        └──────────────────────────┘
```

Device camera and GPS are accessed via standard browser APIs (`navigator.geolocation`,
`getUserMedia`) from the frontend — no native mobile code in Phase 1.

## 3. Data model (Phase 1 entities)

Scoped down from the full entity list in Working Book §12.2. Only what Phase 1 needs:

### `users`
| Column | Type | Notes |
|---|---|---|
| id | UUID (PK) | |
| full_name | text | |
| email | text, unique | login identifier |
| password_hash | text | never expose via API |
| role | enum(`admin`, `member`) | Phase 1 has only these two |
| created_at | timestamptz | |

### `sessions`
| Column | Type | Notes |
|---|---|---|
| id | UUID (PK) | |
| title | text | |
| purpose | text, nullable | |
| created_by | UUID (FK → users.id) | must be an admin |
| date | date | |
| start_time | timestamptz | |
| end_time | timestamptz | |
| grace_period_minutes | int | default e.g. 10 |
| venue_lat | double precision | |
| venue_lng | double precision | |
| radius_meters | int | |
| status | enum(`scheduled`, `open`, `closed`) | simplified from full state model |
| created_at | timestamptz | |

### `attendance_records`
| Column | Type | Notes |
|---|---|---|
| id | UUID (PK) | |
| session_id | UUID (FK → sessions.id) | |
| member_id | UUID (FK → users.id) | |
| check_in_time | timestamptz | server time, not client-submitted |
| check_in_lat | double precision | |
| check_in_lng | double precision | |
| distance_meters | double precision | computed server-side (Haversine) |
| gps_accuracy_meters | double precision, nullable | |
| photo_reference | text | storage path/key, see §5 |
| final_status | enum(`present`, `late`, `pending_verification`, `rejected`) | |
| rejection_reason | text, nullable | |
| created_at | timestamptz | |

**Unique constraint** on (`session_id`, `member_id`) to enforce FR-14 (no duplicate check-in) at
the database level, not just in application code.

Phase 2+ will add: `presence_events`, `activities`, `correction_requests`, `audit_log` — do not
create these tables yet (see `PRD.md §3` and `enhancements.md`).

## 4. Status values (Phase 1 subset)

| Status | Meaning | Set on Phase 1 |
|---|---|---|
| Scheduled | Session created, not yet open | `sessions.status` |
| Open | Members may check in | `sessions.status` |
| Closed | Admin closed it / time window passed | `sessions.status` |
| Present | Checked in on time, inside radius | `attendance_records.final_status` |
| Late | Checked in after grace period, inside radius | `attendance_records.final_status` |
| Pending Verification | GPS accuracy too low to confidently accept/reject | `attendance_records.final_status` |
| Rejected | Outside radius with acceptable accuracy, or failed validation | `attendance_records.final_status` |

Full status vocabulary (including Phase 2+ states like Left Venue, Returned, Offline Sync Pending)
is documented in the Rulebook §2.2 for future reference — don't implement the extra states yet.

## 5. Photo evidence storage

- Stored outside the database as files (local disk under a `media/` folder for Phase 1, keyed by
  UUID filename); `attendance_records.photo_reference` stores the relative path.
- Working Book §13.1 explicitly warns against embedding large photos directly in Excel/DB — this
  matches that guidance.
- Never store raw uploaded files from anything other than a live camera capture; enforce
  "live capture only" at the frontend (no file-picker fallback) per Rulebook §7.2.

## 6. Monorepo folder layout (Repo B)

```
attendance-app-dev/
├── docs/                  # mirrored from Repo A
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI routers (auth, sessions, attendance, reports)
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/         # Pydantic request/response schemas
│   │   ├── services/        # business rules (distance calc, status calc)
│   │   ├── core/            # config, security/JWT, db session
│   │   └── main.py
│   ├── alembic/            # migrations
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/           # route-level views (Login, AdminDashboard, MemberCheckIn, etc.)
│   │   ├── components/       # reusable UI (shadcn-based)
│   │   ├── lib/              # API client, auth helpers
│   │   └── main.tsx
│   ├── index.html
│   └── package.json
└── README.md
```

## 7. Branching model

- `main` — integration branch; always runnable end-to-end against the current
  `API_contract.md`.
- `backend` — backend developer's working branch → PR into `main`.
- `frontend` — frontend developer's working branch → PR into `main`.

Because both branches build against a shared contract, **`API_contract.md` changes must be agreed
and merged to `main` before either side codes against the new shape** — this is the one place
strict coordination matters even with a simple two-branch model.

## 8. Suggested API surface

See `API_contract.md` for the authoritative, detailed contract. Summary:

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/login` | Authenticate, return JWT |
| GET | `/me` | Current user profile |
| POST | `/sessions` | Admin: create session |
| GET | `/sessions` | List sessions (role-scoped) |
| GET | `/sessions/{id}` | Session detail + check-ins (admin) |
| PATCH | `/sessions/{id}/close` | Admin: close session |
| POST | `/attendance/check-in` | Member: submit check-in |
| GET | `/attendance/history` | Member: own check-in history |
| GET | `/reports/attendance.xlsx` | Admin: export Excel report |

**## 9. Phase 2 Architecture Extension**

Phase 2 builds upon the Phase 1 architecture without replacing any existing architectural
decisions. The overall system structure, technology stack, repository organization, and
communication flow remain unchanged. This phase focuses on implementing the documented
architecture and introducing additional business capabilities required by the project roadmap.

### Phase 2 objectives

The primary objectives of Phase 2 are:

- Complete backend implementation using the architecture defined in this document.
- Develop the React frontend that consumes the FastAPI backend.
- Implement secure authentication and authorization.
- Build the attendance workflow with business rule validation.
- Generate attendance reports from PostgreSQL data.
- Establish a stable integration between frontend, backend, and database.

### Architectural continuity

The following architectural decisions remain unchanged from Phase 1:

- React + TypeScript continues as the frontend technology.
- FastAPI remains the backend framework.
- PostgreSQL continues as the system of record.
- SQLAlchemy and Alembic remain responsible for data persistence and schema migrations.
- JWT continues to provide stateless authentication.
- Excel files remain an export format only and are never treated as the primary data source.

Phase 2 extends the implementation of these components rather than introducing new
architectural technologies.

### Repository evolution

The repository structure introduced in Phase 1 remains valid throughout Phase 2.

Instead of reorganizing the project, existing modules will gradually be populated with
production-ready implementations. New source files may be added inside existing folders as
features are implemented, but the overall project organization remains stable.

This approach ensures that documentation, implementation, and team collaboration continue to
reference a consistent repository structure throughout development.

### Implementation approach

Phase 2 follows an incremental implementation strategy.

Development progresses through small, reviewable milestones where documentation is reviewed
before implementation begins. Each completed milestone is validated before the next milestone
starts, allowing both frontend and backend development to evolve together while remaining
aligned with the shared API contract.

Future phases may extend the architecture with additional capabilities described in
`enhancements.md`, but those features are intentionally outside the scope of Phase 2.

## 10. Phase 3 Architecture Extension

Phase 3 extends the existing attendance platform by introducing the Activity Management Layer.

The architecture introduced during Phases 1 and 2 remains unchanged. Phase 3 adds new business capabilities without modifying the established technology stack, repository organization, communication flow, authentication model, or existing API architecture.

The Activity Layer is implemented as an extension of the existing system rather than as an independent subsystem.

---

### 10.1 Phase 3 Objectives

The primary architectural objectives of Phase 3 are:

- Introduce structured activity management.
- Support administrator-managed activity assignments.
- Track activity Assignments throughout its lifecycle.
- Support activity evidence submission.
- Introduce activity review and verification workflows.
- Provide reusable activity templates.
- Generate activity-specific reports.
- Preserve complete activity history.
- Maintain backward compatibility with existing attendance functionality.

---

### 10.2 Architectural Continuity

Phase 3 preserves all architectural decisions established during earlier phases.

The following remain unchanged:

- React + TypeScript remains the frontend technology.
- FastAPI remains the backend framework.
- PostgreSQL remains the system of record.
- SQLAlchemy and Alembic continue managing persistence and migrations.
- JWT remains responsible for authentication.
- Existing attendance workflows remain unchanged.
- Existing API endpoints remain valid.
- Existing repository organization remains unchanged.

Phase 3 introduces additional modules rather than replacing existing architecture.

---

### 10.3 Activity Layer Architecture

The Activity Layer operates alongside the existing Attendance Layer.

Conceptually the backend becomes:

```
Authentication

↓

Event Management

↓

Attendance Management

↓

Presence Monitoring

↓

Activity Management

↓

Reporting
```

The Activity Layer communicates with existing services through clearly defined interfaces while remaining logically independent.

Attendance data and Activity data are related but remain separate business domains.

---

### 10.4 Service Architecture

Phase 3 introduces additional backend services dedicated to Activity Management.

Typical responsibilities include:

Activity Service

- activity lifecycle
- activity retrieval
- activity validation

Assignment Service

- volunteer assignment
- assignment validation
- assignment conflict detection

Activity Assignment Service

- assignment execution
- evidence management
- assignment submission

Evidence Service

- evidence validation
- evidence management

Review Service

- review workflow
- verification
- correction requests

Template Service

- template management
- template application

Report Service

- activity reporting
- export generation

Each service owns its business rules and communicates through clearly defined interfaces.

---

### 10.5 Activity Workflow Architecture

The Activity lifecycle follows the documented business workflow.

Typical progression:

```
Activity
    ↓
Assignment
    ↓
Evidence Upload
    ↓
Submit Assignment
    ↓
Review
        ├── VERIFIED
        └── NEEDS_CHANGES
                 ↓
      Upload Additional Evidence
                 ↓
           Resubmit

Verified
```

State transitions are validated by backend services before changes are committed.

---

### 10.6 Evidence Architecture

Activity evidence is treated as an extension of Activity Assignments rather than as an independent subsystem.

The architecture supports:

- photograph evidence
- video evidence
- evidence metadata
- evidence validation
- evidence history

Evidence files remain external to the database while metadata remains stored within PostgreSQL.

---

### 10.7 Activity History Architecture

Activity History provides an immutable historical view of completed work.

The architecture supports:

- chronological history
- submission history
- review history
- Assignments history
- evidence history

Historical records remain read-only after creation.

---

### 10.8 Reporting Architecture

Activity reporting extends the existing reporting subsystem.

Reports retrieve information from PostgreSQL and generate structured outputs without modifying operational data.

Attendance reporting and Activity reporting remain independent reporting capabilities while sharing common infrastructure.

---

### 10.9 Architectural Principles

Phase 3 follows the following architectural principles:

- Preserve backward compatibility.
- Extend existing architecture instead of replacing it.
- Maintain separation between Attendance and Activity domains.
- Keep business rules centralized in services.
- Keep API routes thin.
- Use transactional operations where multiple entities are modified.
- Preserve complete historical information.
- Generate reports from the database rather than maintaining redundant data.

---

### 10.10 Phase 3 Summary

Phase 3 extends the existing architecture with a dedicated Activity Management Layer while preserving all architectural decisions established during earlier phases.

The resulting architecture continues to support incremental development, independent testing, clear service boundaries, and future extensibility without disrupting the existing Attendance platform.

# 11. Phase 4 Architecture Extension

Phase 4 strengthens the existing system for production use without introducing a new business
domain.

The architecture remains centered on the existing Attendance and Activity workflows established
during Phases 1–3.

Phase 4 adds five production-hardening capabilities:

1. Offline Synchronization
2. Audit Logging
3. Spoofing and Suspicious-Activity Detection
4. Backup and Recovery
5. Production Deployment

These capabilities extend the existing architecture rather than replacing it.

---

## 11.1 Architectural Continuity

The following architectural decisions remain unchanged:

- React + TypeScript frontend;
- FastAPI backend;
- PostgreSQL as the system of record;
- SQLAlchemy ORM;
- Alembic migrations;
- JWT authentication;
- Attendance architecture;
- Presence architecture;
- Activity Management architecture;
- backend authority over business decisions.

Phase 4 must preserve existing Phase 1–3 functionality and business rules.

---

## 11.2 Production Hardening Architecture

Production hardening provides shared operational capabilities across the existing system.

Conceptually:

```text
                    Existing Application
                           │
          ┌────────────────┼────────────────┐
          │                │                │
          ▼                ▼                ▼
     Attendance         Activity        Emergency
          │                │                │
          └────────────────┼────────────────┘
                           │
                           ▼
                Production Hardening
                           │
        ┌──────────────────┼──────────────────┐
        │                  │                  │
        ▼                  ▼                  ▼
  Offline Sync        Audit Logging     Security Checks
        │                                     │
        └──────────────────┬──────────────────┘
                           │
                           ▼
                    Backup & Recovery
                           │
                           ▼
                    Production Runtime
---
### 11.3 Offline Synchronization Architecture

Offline synchronization allows supported client operations to continue during temporary network
unavailability.

The frontend maintains a persistent local queue for supported offline operations.

Supported operations are:

- check-in;
- check-out;
- presence updates;
- activity evidence upload;
- activity submission;
- emergency ticket creation.

The synchronization lifecycle is:

```text
User Operation
      ↓
Local Queue
      ↓
Connectivity Restored
      ↓
Synchronization Request
      ↓
Backend Validation
      ↓
Business Service
      ↓
Database
      ↓
Synchronization Result

---

### 11.4 Audit Logging Architecture

Audit logging provides an immutable historical record of security- and business-significant
actions.

The system records audit events for:

- login;
- check-in;
- check-out;
- activity assignment;
- evidence submission;
- review decisions;
- emergency actions;
- administrative changes.

Each audit record should contain, where applicable:

- actor;
- action;
- affected entity;
- server-side timestamp;
- previous value;
- resulting value.

Audit records are append-only and immutable after creation.

Audit logging is a cross-cutting capability used by existing business services.

It does not introduce a separate business workflow.

Authorized administrators may retrieve audit history.

Members may not modify or delete audit records.

---

## 11.5 Spoofing and Suspicious-Activity Detection Architecture

Spoofing detection evaluates available attendance and location signals for suspicious behaviour.

The system may evaluate:

- mock-location indicators where reliable platform information is available;
- impossible travel;
- abnormal GPS movement;
- suspicious repeated location patterns;
- GPS accuracy anomalies;
- inconsistent client timestamps.

Detection results are recorded as security events.

The architecture does not claim guaranteed detection of all forms of:

- device rooting;
- device jailbreaking;
- emulator usage;
- GPS spoofing.

Such signals may be supported in future platform-specific implementations where reliable detection
is available.

Suspicious detection does not automatically:

- ban a member;
- deny authentication;
- invalidate an attendance record;
- determine disciplinary action.

Instead:

```text
Attendance / Presence Event
          ↓
Suspicious Signal Evaluation
          ↓
Security Event
          ↓
Audit / Administrator Visibility
          ↓
Administrator Review
---

## 11.6 Backup and Recovery Architecture

Backup and recovery protect application data against operational failures.

The backup strategy covers:

PostgreSQL application data;
evidence files stored outside PostgreSQL.

Backup files remain external to the application database.

Backup metadata may be stored in PostgreSQL.

Backups may be initiated:

automatically according to the configured schedule;
manually by authorized administrators.

The backup lifecycle is:

Backup Initiation
      ↓
Backup Creation
      ↓
Backup Verification
      ↓
Verified Backup
      ↓
Retention
      ↓
Recovery when required

A backup that fails verification must not be treated as a recoverable backup.

Previously verified backups must remain available when a newer backup fails.

Recovery is restricted to authorized administrators.

Recovery operations must:

validate the selected backup;
restore the required data;
verify the restored data;
record the recovery operation.

## 11.7 Production Deployment Architecture

Production deployment remains hosting-provider independent.

The logical production environment consists of:

                Internet
                   │
                   ▼
             ┌────────────┐
             │  Frontend  │
             └─────┬──────┘
                   │ HTTPS
                   ▼
             ┌────────────┐
             │  Backend   │
             │  FastAPI   │
             └─────┬──────┘
                   │
          ┌────────┴────────┐
          ▼                 ▼
   ┌─────────────┐   ┌──────────────┐
   │ PostgreSQL  │   │ Evidence /   │
   │             │   │ File Storage │
   └─────────────┘   └──────────────┘

Production deployment must support:

environment-specific configuration;
protected secrets;
HTTPS;
database migrations;
application health checks;
backup and recovery procedures;
rollback procedures.

Production secrets must not be committed to source control or exposed through client-side code.

Database schema changes must use the project's migration system.

Deployment remains independent of a specific hosting provider until a provider is selected during
deployment planning.

## 11.8 Service and Capability Collaboration

Phase 4 capabilities extend existing services without replacing their ownership.

For an online attendance operation:

Client
  ↓
Attendance API
  ↓
Attendance Service
  ↓
Validation
  ↓
Database
  ↓
Audit Record

For an offline attendance operation:

Client
  ↓
Local Queue
  ↓
Synchronization
  ↓
Attendance Service
  ↓
Validation
  ↓
Database
  ↓
Audit Record

For suspicious activity:

Attendance / Presence
        ↓
Suspicious Signal Evaluation
        ↓
Security Event
        ↓
Audit / Administrator Visibility

For backup:

Scheduler / Administrator
          ↓
Backup Process
          ↓
Verification
          ↓
Backup Storage
          ↓
Backup Metadata

The existing business services remain responsible for their own business rules.

Production-hardening capabilities provide supporting infrastructure around those services.

## 11.9 Architectural Principles

Phase 4 follows these principles:

preserve existing Phase 1–3 architecture;
extend rather than replace existing business workflows;
keep the backend authoritative;
apply identical business rules to online and synchronized operations;
prevent duplicate synchronization;
keep audit records immutable;
distinguish suspicious signals from confirmed misuse;
avoid automatic enforcement based solely on spoofing detection;
preserve verified backups when newer backups fail;
protect production secrets;
use migrations for production database changes;
remain deployment-platform independent;
keep production infrastructure separate from business-domain logic.


## 11.10 Phase 4 Summary

Phase 4 strengthens the existing Attendance and Activity Tracking Application for production use.

The architecture adds:

reliable offline synchronization;
immutable audit logging;
suspicious-activity detection;
backup and recovery capabilities;
production deployment support.

These capabilities improve reliability, security, traceability, recoverability, and operational readiness
while preserving the business workflows established during Phases 1–3.
---

### 11.11 Production Deployment Architecture

Phase 4 prepares the application for production deployment.

The deployment architecture supports:

- environment-specific configuration;
- secure secret management;
- production logging;
- health monitoring;
- rollback procedures;
- deployment verification;
- scalable deployment strategies.

The architecture remains deployment-platform agnostic.

Specific deployment technologies are implementation decisions documented separately.

### 11.12 Architectural Principles

Phase 4 follows the following principles:

- preserve existing architecture;
- extend rather than redesign;
- backend remains authoritative;
- production services remain modular;
- background processing remains isolated from request handling;
- audit records remain immutable;
- synchronization remains reliable and recoverable;
- backups remain verifiable;
- deployments remain repeatable;
- rollback procedures remain available.

### 11.13 Phase 4 Summary

Phase 4 extends the existing architecture with production hardening capabilities while preserving the architectural decisions established throughout Phases 1–3.

The resulting architecture improves operational reliability, security, recoverability, and deployment readiness without introducing new user-facing functionality or altering the existing business workflows.