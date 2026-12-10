# InnoTech Hub Attendance & Activity Tracking System

A full-stack attendance and activity management system designed to replace manual attendance sheets with GPS-verified check-ins, live photo evidence, volunteer activity management, and administrative monitoring.

**Project status:** Core application features are substantially implemented across four development phases. Some requirements remain incomplete or unverified. Automated test suites have outstanding failures, and production deployment has not been validated.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Problem Statement](#2-problem-statement)
3. [Project Objectives](#3-project-objectives)
4. [User Roles](#4-user-roles)
5. [Features](#5-features)
6. [Technology Stack](#6-technology-stack)
7. [System Architecture](#7-system-architecture)
8. [Repository Structure](#8-repository-structure)
9. [Database Overview](#9-database-overview)
10. [Application Workflows](#10-application-workflows)
11. [Getting Started](#11-getting-started)
12. [Environment Configuration](#12-environment-configuration)
13. [API Documentation](#13-api-documentation)
14. [Testing](#14-testing)
15. [Development Phase Status](#15-development-phase-status)
16. [Known Issues and Limitations](#16-known-issues-and-limitations)
17. [Deployment Status](#17-deployment-status)
18. [Future Enhancements](#18-future-enhancements)
19. [Project Documentation](#19-project-documentation)
20. [Contributing](#20-contributing)

---

## 1. Project Overview

The InnoTech Hub Attendance & Activity Tracking System is a web application for managing member attendance, monitoring presence during events, and tracking volunteer activities.

The system replaces manual attendance recording with a digital workflow that uses GPS location validation and live photo capture to provide evidence of attendance.

It also provides administrators with tools to manage attendance sessions, assign activities, review submitted evidence, and generate reports.

The application is developed as a full-stack system with a React and TypeScript frontend, a FastAPI backend, and a PostgreSQL database.

## 2. Problem Statement

Traditional attendance management methods have several limitations:

- **Proxy attendance:** Members may record attendance on behalf of someone else.
- **Lack of venue verification:** A manual attendance entry does not establish whether a member was physically present.
- **Manual reporting:** Attendance records and activity reports require time-consuming manual preparation.
- **Limited visibility:** Administrators cannot easily monitor member presence throughout an event.
- **Fragmented activity tracking:** Volunteer assignments, progress, and supporting evidence may be maintained separately.

The proposed system addresses these problems through digital attendance verification, presence monitoring, activity management, evidence submission, and centralized reporting.

## 3. Project Objectives

- Replace manual attendance sheets with digital attendance records.
- Verify physical presence using GPS and live photo capture.
- Provide administrators with attendance session management.
- Monitor members entering and leaving event boundaries.
- Support volunteer activity creation and assignment.
- Allow members to submit evidence of completed activities.
- Provide an administrative review and approval workflow.
- Generate attendance and activity reports.
- Support offline operation queuing and synchronization.
- Maintain audit records and security-related events.

## 4. User Roles

### Administrator

Administrators can:

- Create and manage attendance sessions.
- Configure venue coordinates and boundary settings.
- Monitor attendance and member presence.
- Create activities and reusable templates.
- Assign activities to members.
- Review submitted evidence.
- Approve submissions or request changes.
- Generate attendance and activity reports.
- Access administrative history and audit-related information where implemented.

### Member

Members can:

- Log in to the application.
- View eligible attendance sessions.
- Check in using GPS and live photo capture.
- View personal attendance history.
- View assigned activities.
- Start assigned activities.
- Submit photos and videos as activity evidence.
- View review feedback.
- Resubmit evidence when changes are requested.
- Queue supported operations while offline.

Coordinator and Auditor roles are not currently identified as implemented application roles in the audit.

## 5. Features

### 5.1 Authentication and Access Control

- Email and password authentication.
- JWT-based authentication.
- Password hashing using bcrypt.
- Role-based access control.
- Administrator and member permissions.
- Token validation and expiration handling.

### 5.2 Attendance Session Management

- Create and manage attendance sessions.
- Configure session time windows and grace periods.
- Define venue boundaries using GPS coordinates and radius settings.
- View attendance records associated with a session.
- Close attendance sessions.
- Support session lifecycle management.

### 5.3 GPS-Based Attendance Verification

- Capture device GPS coordinates.
- Calculate distance between the member and venue.
- Validate attendance against configured boundaries.
- Consider GPS accuracy during validation.
- Prevent duplicate attendance submissions.
- Record attendance location and associated evidence.

### 5.4 Live Photo Capture

- Request camera permission.
- Capture photos through the device camera.
- Associate photo evidence with attendance records.
- Validate submitted attendance evidence through the backend.

The intended attendance workflow uses live camera capture rather than selecting an existing gallery image. Actual device-level enforcement should be validated on supported browsers and devices.

### 5.5 Member Presence Monitoring — Phase 2

- Track member presence during an attendance session.
- Record when members leave the configured boundary.
- Record when members return.
- Maintain a chronological presence-event history.
- Calculate presence duration.
- Provide administrators with member presence information.

### 5.6 Activity Management — Phase 3

- Create and manage activities.
- Define activity descriptions and requirements.
- Configure categories, priorities, and deadlines.
- Create activities using reusable templates.
- Duplicate activities.
- Manage activity assignments.
- Detect assignment schedule conflicts.
- Track activity progress through defined states.

**Known limitation:** The audit identifies an activity PATCH endpoint that allows modifications which may violate the intended activity immutability requirement (FR-31).

### 5.7 Activity Assignments

- Assign activities to individual members.
- Support bulk assignment to groups.
- Maintain independent assignment records.
- View member assignments.
- Start assigned activities.
- Enforce forward-only assignment state transitions.

### 5.8 Evidence Submission and Review

Members can:

- Submit photos and videos as activity evidence.
- View submitted evidence.
- Remove evidence before submission.
- Submit assignments for review.
- Resubmit after receiving feedback.

Administrators can:

- Review submitted evidence.
- Approve submissions.
- Request changes.
- Provide remarks and feedback.
- Review submission history.

The audit describes limits of up to 10 photos and 2 videos per assignment, with a maximum video duration of one minute.

### 5.9 Reporting

- Generate attendance reports in Excel format.
- Generate activity reports.
- Retrieve report data from the application database.
- Review activity outcomes and evidence metadata.

**Known limitation:** Advanced filtering requirements FR-60–63 are only partially implemented. The audit identifies session-based filtering as available, while additional filtering capabilities remain incomplete.

### 5.10 Offline Operations and Synchronization — Phase 4

The application includes offline-related functionality intended to support operations when network connectivity is unavailable.

Features identified in the audit include:

- Queue supported operations locally.
- Store pending operations using IndexedDB.
- Store evidence files as local Blobs.
- Generate client-side operation identifiers.
- Synchronize queued operations when connectivity returns.
- Use idempotency handling to reduce duplicate processing.
- Track unsuccessful operations for retry.

The offline queue and synchronization implementation are present in the project. However, implementation does not establish reliable operation under all network conditions. End-to-end testing under real network interruption, reconnection, and retry scenarios remains necessary.

### 5.11 Audit Logging — Phase 4

The audit identifies implementation of:

- Recording system actions.
- Associating actions with users.
- Recording entity and action types.
- Capturing before-and-after state information.
- Maintaining append-only audit records.
- Providing administrative access to audit information.

### 5.12 Anti-Spoofing and Security Events — Phase 4

The audit identifies security-related functionality including:

- GPS accuracy and timestamp validation.
- Impossible-travel detection.
- Mock-location detection.
- Recording security events.
- Retaining investigation-related information.
- Supporting administrative review rather than automatic user bans.

### 5.13 Backup and Recovery — Phase 4

The audit identifies:

- Scheduled backup configuration.
- Manual backup triggers.
- PostgreSQL data backup functionality.
- Evidence media backup functionality.
- Backup integrity verification.
- Backup completion tracking.
- Documented recovery procedures.

**Important:** The existence of backup functionality does not establish that production backups or disaster recovery have been successfully tested.

---

## 6. Technology Stack

### Frontend

| Technology | Purpose |
|---|---|
| React 18 | User interface |
| TypeScript | Type safety |
| Vite | Development and build tooling |
| Tailwind CSS | Styling |
| shadcn/ui and Radix UI | UI components |
| TanStack React Query | Server-state management |
| React Hook Form | Form management |
| Zod | Validation |
| React Router | Client-side routing |
| Axios | HTTP requests |
| Leaflet and React-Leaflet | Map visualization |
| Framer Motion | Animations |
| Vitest | Frontend testing |
| React Testing Library | Component testing |

### Backend

| Technology | Purpose |
|---|---|
| Python 3.11+ | Backend language |
| FastAPI | REST API framework |
| Uvicorn | ASGI server |
| SQLAlchemy 2.x | ORM and database access |
| asyncpg | Asynchronous PostgreSQL driver |
| Alembic | Database migrations |
| python-jose | JWT handling |
| Passlib and bcrypt | Password hashing |
| Pydantic Settings | Configuration |
| openpyxl | Excel report generation |
| Shapely | Geometric operations |
| APScheduler | Scheduled tasks |
| pytest | Backend testing |
| pytest-asyncio | Asynchronous testing |
| HTTPX | API testing |

### Database and Development Tools

| Technology | Purpose |
|---|---|
| PostgreSQL 15+ | Relational database |
| Git | Version control |
| GitHub Actions | CI workflows |
| Docker | Optional local containerization |

Versions listed here are based on the project audit and dependency information. Consult the package manifests and requirements files for the exact versions in the current checkout.

## 7. System Architecture

The application follows a frontend-backend-database architecture.

```text
             ┌───────────────────────────┐
             │     React + TypeScript    │
             │          Frontend         │
             │                           │
             │  Admin and Member UI      │
             │  Attendance Workflows     │
             │  Activity Management      │
             │  Offline Storage          │
             └─────────────┬─────────────┘
                           │
                      HTTPS / JSON
                           │
                           ▼
             ┌───────────────────────────┐
             │          FastAPI          │
             │          Backend          │
             │                           │
             │  Authentication           │
             │  API Routes               │
             │  Business Logic           │
             │  Validation               │
             │  Services                 │
             └─────────────┬─────────────┘
                           │
                        SQLAlchemy
                           │
                           ▼
             ┌───────────────────────────┐
             │        PostgreSQL         │
             │                           │
             │  Users                    │
             │  Sessions                 │
             │  Attendance               │
             │  Activities               │
             │  Assignments              │
             │  Evidence and Reviews     │
             └───────────────────────────┘
```

The browser also uses device capabilities such as geolocation and camera access. IndexedDB is used for supported offline storage and pending operations.

The backend separates API routing, business logic, database models, schemas, and configuration.

## 8. Repository Structure

The repository contains the frontend application, backend, deployment configuration, project documentation, and development resources.

```text
InnoTech-Hub-Attendance-System/
│
├── .github/                  # GitHub Actions workflows
├── .claude/                  # Claude-related project guidance
├── .kiro/                    # Kiro-related project guidance
│
├── backend/                  # FastAPI backend
│   ├── app/
│   │   ├── api/              # API route handlers
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic schemas
│   │   ├── services/         # Business logic
│   │   ├── core/             # Configuration and utilities
│   │   └── main.py           # Application entry point
│   ├── alembic/              # Database migrations
│   ├── tests/                # Backend tests
│   └── requirements.txt
│
├── src/                      # React application source
│   ├── components/
│   ├── pages/
│   ├── services/
│   ├── hooks/
│   ├── types/
│   ├── contexts/
│   └── lib/
│
├── public/                   # Static assets
├── deploy/                   # Deployment configuration
├── docs/                     # All project documentation (see docs/SUMMARY.md)
├── _archive/                 # Superseded/junk files (old test dumps, leftover media)
│
├── API_contract.md           # Authoritative API specification
├── PRD.md                    # Product requirements
├── PROJECT_OVERVIEW.md       # Project overview
├── GETTING_STARTED.md        # Getting started guide
├── deployment_guide.md       # Deployment instructions
├── system_architecture.md    # Architecture documentation
├── development_roadmap.md    # Development roadmap
├── progress.md               # Development progress
├── changelog.md              # Change history
├── enhancements.md            # Proposed enhancements
├── COLLABORATION_GUIDE.md    # Collaboration guidelines
│   (historical docs now live under docs/history/)
│
├── package.json              # Frontend dependencies and scripts
├── package-lock.json
├── README.md
└── .env.example               # Environment template
```

**Directory clarification:**
- `src/` contains the React application source code.
- `frontend/` contains frontend-related documentation; it is not the main React application source directory.

This is a high-level structure. Refer to the actual directories for the complete file inventory.

## 9. Database Overview

PostgreSQL is used as the primary relational database.

The audit describes approximately 20 database tables across the four development phases. The following are the main entities identified:

| Entity | Purpose |
|---|---|
| users | Administrator and member accounts |
| sessions | Attendance sessions and venue configuration |
| attendance_records | Attendance submissions and verification data |
| presence_events | Member presence events |
| activities | Activity definitions |
| activity_assignments | Member activity assignments |
| evidence | Submitted photos and videos |
| activity_history | Activity progress and history |
| reviews | Administrative evidence-review decisions |
| activity_templates | Reusable activity templates |
| spoofing_events | Security-related location events |
| synchronized_operations | Offline synchronization records |
| backup_metadata | Backup records and verification status |
| notifications | Application notifications |
| emergency_tickets | Emergency/support records |
| member_device | Device-related information |

The complete schema and relationships should be checked against the SQLAlchemy models and Alembic migrations.

Database table counts may vary with the migration state of a particular environment.

## 10. Application Workflows

### 10.1 Attendance Check-In

1. A member logs in.
2. The member views eligible open sessions.
3. The member selects a session.
4. The application requests location permission.
5. The application captures GPS coordinates.
6. The application requests camera permission and captures a live photo.
7. The backend validates the submitted attendance information.
8. The application displays the result.

### 10.2 Activity Assignment and Submission

1. An administrator creates an activity.
2. The administrator assigns it to one or more members.
3. The member views the assignment.
4. The member starts the activity.
5. The member submits supporting evidence.
6. The administrator reviews the submission.
7. The administrator approves it or requests changes.
8. The member can resubmit when changes are requested.

### 10.3 Offline Synchronization

1. The application identifies supported offline operations.
2. Pending operations are stored locally.
3. Evidence files are retained locally where supported.
4. The application detects restored connectivity.
5. Pending operations are submitted for synchronization.
6. The server processes operations using the synchronization rules.
7. Failed operations remain available for retry.

This describes the intended workflow. Successful behavior across all interruption and recovery scenarios still requires end-to-end validation.

## 11. Getting Started

For the project's documented local setup procedure, begin with [`docs/guides/GETTING_STARTED.md`](docs/guides/GETTING_STARTED.md).

The following setup outline reflects the reviewed project configuration. Run commands from the specified working directories and configure the environment before starting the application.

### Prerequisites

- Git
- Node.js and npm
- Python 3.11 or later
- PostgreSQL 15 or later
- Optional: Docker

### Clone the repository

```bash
git clone https://github.com/Bhargav-Devv/InnoTech-Hub-Attendance-System.git

cd InnoTech-Hub-Attendance-System
```

### Frontend setup

From the repository root:

```bash
npm install
```

Configure the frontend environment variables, including the API base URL.

Start the Vite development server:

```bash
npm run dev
```

The frontend development server uses port `5173` by default.

The repository also provides a mock development mode through the `dev:mock` npm script, which can be used when working with the mock API environment.

To inspect the available scripts, run:

```bash
npm run
```

### Backend setup

Move into the backend directory:

```bash
cd backend
```

Create and activate a Python virtual environment.

**Windows:**

```bash
python -m venv venv
venv\Scripts\activate
```

**Linux/macOS:**

```bash
python -m venv venv
source venv/bin/activate
```

Install backend dependencies:

```bash
pip install -r requirements.txt
```

Configure the backend environment variables and database connection before running migrations or starting the application.

### Database setup and migrations

Ensure PostgreSQL is running and the configured database exists.

From the `backend/` directory, apply the database migrations:

```bash
alembic upgrade head
```

The database URL must be configured correctly before executing this command.

### Start the backend

From the `backend/` directory, start the FastAPI development server:

```bash
uvicorn app.main:app --reload --port 8000
```

The backend API should then be accessible at:

```text
http://localhost:8000
```

Interactive API documentation is available at:

```text
http://localhost:8000/docs
```

**Development note:** The frontend and backend are separate processes. Start them in separate terminal windows. Confirm that the frontend API base URL points to the backend address being used.

## 12. Environment Configuration

The application uses environment variables for database connections, authentication, frontend-backend communication, file storage, and other settings.

### Backend

The backend configuration uses variables including:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `JWT_SECRET_KEY` | JWT signing secret |
| `JWT_EXPIRATION_MINUTES` | Token expiry configuration |
| `MEDIA_ROOT` | Media storage directory |
| `BACKUP_ENABLED` | Backup functionality configuration |
| `BACKUP_SCHEDULE` | Scheduled backup configuration |

Use the exact names and defaults defined in `backend/app/core/config.py` and the backend environment template.

### Frontend

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Backend API base URL |
| `VITE_AUTH_TOKEN_STRATEGY` | Authentication token storage strategy |
| `VITE_LOG_LEVEL` | Frontend logging configuration |

The exact variable names, defaults, and required/optional status must be taken from the current `.env.example`, backend settings, and frontend configuration.

### Security Notes

- Do not commit `.env` files or production secrets.
- Use strong, randomly generated JWT secrets.
- Configure HTTPS for deployed environments.
- Restrict database access to trusted services.
- Configure CORS for the intended frontend origin.
- Use secure media storage for production deployments.
- For production scaling, evaluate external object storage for uploaded evidence rather than relying only on local application storage.

## 13. API Documentation

The backend exposes REST API endpoints through FastAPI.

When the backend is running, interactive API documentation is generally available at:

```text
http://localhost:8000/docs
```

The authoritative API specification for the agreed API scope is maintained in [`docs/product/API_contract.md`](docs/product/API_contract.md).

**API contract rule:** `API_contract.md` is authoritative and must not be modified by implementation agents. Proposed API changes or additions must be documented in `enhancements.md` and reviewed before implementation.

Phase 4 functionality is included in the project implementation snapshot, but its endpoints must not be assumed to be part of the finalized API contract. Verify the running routes and contract coverage separately.

Refer to `API_contract.md` for the agreed endpoint definitions, request and response structures, and documented status codes.

## 14. Testing

The project uses separate testing frameworks for frontend and backend code.

### Frontend

- Vitest
- React Testing Library
- Component tests
- Hook and service tests
- Integration and offline-related tests

The November 29, 2026 audit snapshot reported:

| Metric | Audit snapshot |
|---|---:|
| Test files passed | 64 |
| Test files failed | 6 |
| Total tests | 842 |
| Tests passed | 801 |
| Tests failed | 41 |
| Reported pass rate | 95.1% |

A separate saved test-results log reports a different run:

| Metric | Saved test log |
|---|---:|
| Tests passed | 792 |
| Tests failed | 1 |

These results are separate snapshots and should not be combined. The saved log does not establish that its run is newer than the audit snapshot. Run the frontend test suite again to establish the current result.

### Backend

- pytest
- pytest-asyncio
- HTTPX

The audit snapshot reported:

| Metric | Audit-reported result |
|---|---:|
| Test files | 69 |
| Tests collected | 1,051 |
| Tests passed | 682 |
| Runtime errors | 368 |
| Collection errors | 3 |

The audit identifies SQLAlchemy asynchronous session fixture configuration as a major cause of blocked backend tests.

These reported categories do not reconcile arithmetically with the total collected count. They should be treated as audit-reported figures pending verification through a fresh test run.

### Code Quality and CI

GitHub Actions is configured for checks such as:

- TypeScript type checking.
- ESLint.
- Frontend tests.
- Dependency auditing.
- Production builds.

The latest lint results shared during project review contained ESLint errors and warnings. Therefore, the CI pipeline should not currently be described as fully passing.

Useful frontend scripts include:

```bash
npm run build
npm run lint
npm run test
npm run verify
```

Check `package.json` for the exact scripts available in the current checkout.

## 15. Development Phase Status

The project has been developed across four phases.

| Phase | Focus | Audit-reported status |
|---|---|---|
| Phase 1 | Core attendance MVP | 17/17 requirements verified |
| Phase 2 | Presence monitoring | 6/6 requirements verified |
| Phase 3 | Activity management | 40/47 fully verified |
| Phase 4 | Production hardening | 42/43 reported verified |

The audit reports 105 of 113 requirements as verified. This is an audit-reported figure, not an independently reproduced acceptance-test result.

### Phase 1 — Core MVP

- Authentication and role-based access.
- Attendance session management.
- GPS and photo-based check-in.
- Attendance reporting.

### Phase 2 — Monitoring

- Member check-out.
- Presence event tracking.
- Left and returned event recording.
- Presence timeline and duration information.

### Phase 3 — Activity Layer

- Activity creation and management.
- Activity templates.
- Member assignments.
- Evidence submission.
- Administrative review.
- Activity reporting and notifications.

Outstanding items include activity immutability and advanced filtering.

### Phase 4 — Production Hardening

- Offline operation queuing.
- Offline synchronization.
- Audit logging.
- Anti-spoofing and security-event detection.
- Backup and recovery functionality.
- Deployment-related configuration.

These features are represented in the current project snapshot. However, production deployment, real-world synchronization reliability, backup restoration, and disaster recovery remain to be validated.

## 16. Known Issues and Limitations

The audit and subsequent project review identified the following areas requiring attention.

| Area | Issue |
|---|---|
| Backend tests | SQLAlchemy asynchronous test-fixture problems block many tests |
| Frontend tests | Different historical results are reported by the audit and saved test log; a fresh run is needed |
| Linting | Latest shared GitHub Actions output contains ESLint errors and warnings |
| Activity immutability | FR-31 is only partially satisfied |
| Advanced filtering | FR-60–63 are incomplete |
| Pydantic | Legacy V1-style schema configuration produces deprecation warnings |
| Deployment | Production deployment has not been validated |
| Health checks | FR-110 requires verification |
| Monitoring | Production monitoring and alerting are not configured |
| Recovery | Disaster recovery has not been demonstrated in a production-like environment |
| Media storage | Production-grade external media storage needs validation |

The audit also identifies future limitations such as the absence of a service worker for offline page refresh and the use of polling rather than WebSockets for real-time updates.

## 17. Deployment Status

The project includes deployment configuration and documentation. However, the audit does not establish a successful production deployment.

### Current verification position

| Area | Status |
|---|---|
| Local development setup | Reported functional in audit |
| Backend hosting | Production deployment unverified |
| Frontend hosting | Production deployment unverified |
| Managed database | Production configuration unverified |
| HTTPS | Production validation pending |
| Media storage | Production configuration pending |
| Automated backups | Implementation identified; restoration validation pending |
| Monitoring and alerting | Not configured |
| Load testing | Not completed |
| Disaster recovery | Not tested |

### Deployment prerequisites

Before a production launch:

1. Resolve backend test-fixture issues.
2. Re-run and verify frontend and backend test suites.
3. Resolve outstanding lint and type-check failures.
4. Deploy to a staging environment.
5. Validate database migrations and connectivity.
6. Test GPS and camera workflows on real devices.
7. Validate offline synchronization.
8. Verify backup integrity and perform a recovery test.
9. Configure HTTPS, CORS, and production security settings.
10. Establish monitoring, alerting, and operational procedures.

Refer to [`docs/guides/deployment_guide.md`](docs/guides/deployment_guide.md) for the project's deployment instructions.

## 18. Future Enhancements

Potential future improvements identified in the audit include:

- WebSocket or Server-Sent Events for real-time updates.
- Advanced filtering and search.
- Performance monitoring and load testing.
- Progressive Web App support and service-worker functionality.
- Improved offline page-refresh support.
- Mobile application development.
- Production monitoring and alerting.

These items should be reviewed against the development roadmap and approved project scope before implementation.

## 19. Project Documentation

All documents live under `docs/`. Start with [`docs/SUMMARY.md`](docs/SUMMARY.md) for a one-line summary of each file.

| Document | Purpose |
|---|---|
| `docs/product/PROJECT_OVERVIEW.md` | Project introduction and scope |
| `docs/product/PRD.md` | Product requirements |
| `docs/product/API_contract.md` | Authoritative API specification |
| `docs/product/system_architecture.md` | System architecture |
| `docs/guides/GETTING_STARTED.md` | Local development setup |
| `docs/guides/deployment_guide.md` | Deployment guidance |
| `docs/product/development_roadmap.md` | Phases and milestones |
| `docs/history/progress.md` | Progress tracking (claims not verified — see `.agents/tasks/app-assessment-report.md`) |
| `docs/history/changelog.md` | Change history |
| `docs/history/enhancements.md` | Proposed improvements |
| `docs/guides/COLLABORATION_GUIDE.md` | Contributor workflow |

For implementation-specific guidance, consult `docs/backend/` and `docs/frontend/`.

## 20. Contributing

The project uses separate frontend and backend development responsibilities.

Before contributing:

1. Read `docs/guides/COLLABORATION_GUIDE.md`.
2. Review the relevant development rules and architecture documents.
3. Check `docs/history/progress.md` and `docs/product/development_roadmap.md`.
4. Follow the established branch and pull-request workflow.
5. Run relevant tests and quality checks.
6. Document proposed changes appropriately.

### API Contract Protection

`API_contract.md` is the authoritative API specification.

Contributors and implementation agents must not modify it directly. If an implementation requirement conflicts with the contract:

- Stop the conflicting implementation.
- Explain the discrepancy.
- Record the proposed change in `enhancements.md`.
- Obtain approval before proceeding.

### Repository Responsibilities

- Frontend work should follow the frontend architecture and development guidelines.
- Backend work should follow the backend architecture and development guidelines.
- Cross-component changes should be coordinated and tested together.

---

## License

This repository is private. No open-source license is currently declared. Use and distribution are subject to the repository owner's authorization.