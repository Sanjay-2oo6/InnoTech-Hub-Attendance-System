# deployment_guide.md — Local Setup (Phase 1)

> Phase 1 runs **locally only** (project decision). Cloud deployment is future work — a placeholder
> is left at the bottom of this file for when that becomes relevant (Phase 4 territory, per
> Rulebook/Working Book "production hardening"/"deployment").

## 1. Prerequisites

| Tool | Version (suggested) | Purpose |
|---|---|---|
| Python | 3.11+ | Backend |
| Node.js | 20+ | Frontend |
| PostgreSQL | 15+ | Database (local install or Docker) |
| Git | any recent | Version control |

## 2. Database setup

Option A — local PostgreSQL install:
```bash
createdb attendance_app_dev
```

Option B — Docker (simpler, recommended for two beginners so both machines match):
```bash
docker run --name attendance-db -e POSTGRES_PASSWORD=devpassword \
  -e POSTGRES_DB=attendance_app_dev -p 5432:5432 -d postgres:15
```

## 3. Backend setup

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # then fill in DATABASE_URL and JWT_SECRET_KEY
alembic upgrade head            # apply migrations
uvicorn app.main:app --reload --port 8000
```

`backend/.env` (not committed):
```
DATABASE_URL=postgresql://postgres:devpassword@localhost:5432/attendance_app_dev
JWT_SECRET_KEY=<generate a random string, e.g. `openssl rand -hex 32`>
JWT_EXPIRE_MINUTES=60
MEDIA_ROOT=./media
```

Backend now serves at `http://localhost:8000`, with interactive docs at
`http://localhost:8000/docs` (cross-check against `API_contract.md`).

## 4. Frontend setup

```bash
cd frontend
npm install
cp .env.example .env.local       # set VITE_API_BASE_URL
npm run dev
```

`frontend/.env.local` (not committed):
```
VITE_API_BASE_URL=http://localhost:8000
```

Frontend now serves at `http://localhost:5173` (Vite default).

## 5. Seed data (recommended for local testing)

Create one admin and one member account for manual testing before writing seed scripts:
```bash
cd backend
python -m app.scripts.seed_dev_users   # create this script early — see enhancements.md if it doesn't exist yet
```
If this script doesn't exist yet, create it as one of the first backend tasks — every session of
manual testing otherwise starts from an empty database.

## 6. Running both together

Two terminal tabs: one running `uvicorn ...` in `backend/`, one running `npm run dev` in
`frontend/`. No process manager needed for Phase 1 — keep it simple.

## 7. Verifying the setup works

1. Open `http://localhost:5173`, log in as the seeded admin.
2. Create a session with a venue near your current location (use your real coordinates for
   realistic GPS testing, or a mock location tool during development).
3. Log in as the seeded member in a second browser/incognito window.
4. Check in; confirm the record appears in the admin's session detail view.
5. Export the Excel report; confirm it opens and contains the check-in.

This mirrors the "test a sample session with administrator and member accounts before production
use" step in Working Book §4.1.

## 8. Future: cloud deployment (not yet in scope)

Placeholder for Phase 4. When this becomes relevant, this section should cover: chosen host for
backend + Postgres (e.g. Render/Railway/Fly.io), chosen host for frontend (e.g. Vercel/Netlify),
environment variable management in that host, HTTPS, and backup strategy for the database
(Rulebook §11.3, §13). Do not build CI/CD or infra-as-code for this until the project reaches that
phase.


## 9. Phase 2 Local Development

Phase 2 continues to use the same local development environment established during Phase 1.

No additional infrastructure is required. Existing backend, frontend and PostgreSQL setup
procedures remain unchanged.

## 10. Database Migration Workflow

During Phase 2, new database tables and schema changes will be introduced incrementally.

Recommended workflow:

```bash
# Create a migration
alembic revision --autogenerate -m "describe change"

# Review generated migration

# Apply migration
alembic upgrade head
```

Never edit an already applied migration unless the database is recreated for development.

---

## 11. Backend Development Verification

Before pushing backend changes:

- [ ] Backend starts successfully.
- [ ] Database migrations execute successfully.
- [ ] FastAPI documentation loads (`/docs`).
- [ ] New endpoints respond correctly.
- [ ] Existing endpoints continue working.
- [ ] No unexpected server errors appear.

---

## 12. Frontend Development Verification

Before pushing frontend changes:

- [ ] Frontend starts successfully.
- [ ] Application communicates with the backend.
- [ ] No console errors exist.
- [ ] UI behaves correctly.
- [ ] Loading and error states are verified.
- [ ] Existing functionality remains unaffected.

---

## 13. Full Integration Verification

Before considering a milestone complete:

1. Start PostgreSQL.
2. Start the FastAPI backend.
3. Start the React frontend.
4. Verify authentication.
5. Verify current milestone functionality.
6. Verify previous milestone functionality.
7. Confirm no regressions were introduced.

Every milestone should leave the application in a runnable state.

---

## 14. Future Deployment

Local-first development remains the project strategy until Phase 4.

Cloud deployment, CI/CD, production infrastructure, backups and deployment automation remain
outside the scope of Phase 2 and will be introduced during the Production Hardening phase.

---

# 15. Production Environment

Phase 4 introduces production deployment guidance for the InnoTech Hub Attendance System.

The deployment architecture remains provider-agnostic. Any deployment provider may be used as long as it satisfies the application's security, availability, database, storage, backup, and operational requirements.

A typical production deployment includes:

- Backend application service
- Frontend application
- PostgreSQL database
- Persistent media/object storage
- HTTPS-enabled ingress or reverse proxy
- Backup storage
- Background processing infrastructure where required

The deployment provider must not change application business rules or backend authority.

Production environment configuration must be supplied through secure environment variables or the deployment platform's secret-management mechanism.

---

# 16. Backend Deployment

The backend should be deployed as an independent application service.

Deployment requirements include:

- Production Python runtime
- Installed project dependencies
- Secure environment variables
- PostgreSQL connectivity
- Persistent media storage where required
- HTTPS support
- Database migration execution
- Application health/readiness verification
- Production logging

Before exposing the backend publicly:

1. Validate all required environment variables.
2. Verify PostgreSQL connectivity.
3. Apply all required database migrations.
4. Verify application startup.
5. Verify health/readiness checks.
6. Verify authentication endpoints.
7. Verify required API endpoints.
8. Verify production logging.
9. Verify background processing where configured.

The backend must not operate against an outdated or incompatible database schema.

Database migrations must be executed using the documented migration workflow.

Production secrets must never be committed to the repository.

---

# 17. Frontend Deployment

The frontend should be deployed independently of the backend.

Deployment requirements include:

- Production build generation
- Correct production backend API URL
- HTTPS configuration
- Environment variable configuration
- Persistent client-side storage support for offline synchronization

Before deployment:

```bash
npm install
npm run build

---

# 18. Production Configuration

Production environments must use dedicated configuration values.

Typical production configuration includes:

DATABASE_URL
JWT_SECRET_KEY
JWT_ALGORITHM
JWT_EXPIRE_MINUTES
CORS_ORIGINS
FRONTEND_URL where applicable
MEDIA_ROOT or production media-storage configuration
ENVIRONMENT=production
LOG_LEVEL
Phase 4 synchronization configuration
Phase 4 audit-retention configuration
Phase 4 security configuration
Phase 4 backup configuration

Phase 4 configuration may include:

MAX_LOGIN_ATTEMPTS
ACCOUNT_LOCK_MINUTES
SPOOFING_ALERT_THRESHOLD
MAX_SYNC_BATCH_SIZE
SYNC_TIMEOUT_SECONDS
AUDIT_RETENTION_DAYS
BACKUP_STORAGE_PATH
BACKUP_VERIFICATION_ENABLED
BACKUP_RETENTION_DAYS

Production secrets must never be committed to version control.

Development, staging, and production environments must use independent secrets and environment-specific configuration.

CORS must allow only approved production frontend origins.

Production configuration must not disable required security, audit, backup, or integrity controls.
---

# 19. Database Backup & Recovery

Production deployments must support reliable database backup and recovery.

Supported backup types remain:

Full
Incremental
Differential

Backup files remain external to PostgreSQL.

Backup metadata is stored in PostgreSQL through the application's backup metadata mechanism.

Recommended production practices include:

Scheduled backups
Manual administrator-initiated backups
Automatic backup verification
Defined backup retention
Administrator-controlled restoration
Recovery verification
Backup operation logging
Preservation of previously verified backups

A completed backup must not be treated as a valid recovery point until verification succeeds.

If a newer backup fails verification, previously verified recovery points must remain available.

Recovery operations must:

Identify the intended verified recovery point.
Restore the database using the documented recovery procedure.
Verify database integrity.
Apply required application/database compatibility checks.
Verify backend startup.
Verify critical application workflows.
Record the recovery operation.

Recovery procedures must be tested periodically.
---

# 20. Deployment Verification

Every production deployment must be verified before it is considered successful.

20.1 Infrastructure Verification
 -[]Backend service is running.
 -[]Frontend is accessible.
 -[]HTTPS is functioning correctly.
 -[]PostgreSQL connectivity is verified.
 -[]Required persistent storage is available.
 -[]Required environment variables are loaded.

20.2 Database Verification
 -[]Database migrations completed successfully.
 -[]Database schema matches the deployed application version.
 -[]Database connectivity remains stable.
 -[]No migration errors are present.

20.3 Application Verification
 -[]Authentication works correctly.
 -[]Attendance workflows function correctly.
 -[]Presence Monitoring functions correctly.
 -[]Activity Management functions correctly.
 -[]Evidence submission functions correctly.
 -[]Offline synchronization functions correctly.
 -[]Audit logging functions correctly.
 -[]Suspicious/spoofing event processing functions correctly.
 -[]Backup management functions correctly.

20.4 Production Hardening Verification
 -[]Audit retention configuration is valid.
 -[]Authentication protection is configured.
 -[]Supported suspicious-activity detection is enabled.
 -[]Backup verification is enabled.
 -[]Backup retention is configured.
 -[]Required background jobs are operational.
 -[]Sensitive information is not exposed in logs.

20.5 Regression Verification
 -[]Existing functionality remains unaffected.
 -[]No unexpected server errors occur.
 -[]No unexpected frontend errors occur.
 -[]Critical API endpoints respond correctly.
 -[]Critical workflows pass end-to-end verification.

Production deployment is successful only after the required verification checks pass.
---

# 21. Monitoring & Maintenance

Production deployments should include operational monitoring.

Recommended monitoring areas include:

Application availability
Backend health
Frontend availability
Backend errors
Frontend errors
Database health
Database connectivity
Synchronization failures
Audit logging failures
Suspicious/spoofing events
Backup execution
Backup verification
Backup storage availability
Background job execution
Application resource usage

Monitoring systems remain deployment-provider independent.

Operational logs may be rotated according to infrastructure policy.

Required audit records must follow the configured audit-retention policy and must not be treated as ordinary disposable application logs.

Monitoring and alerting must not expose sensitive application data.

---

# 22. Rollback Strategy

If a deployment introduces unexpected issues:

Stop further deployment activities.
Determine whether the issue is application, configuration, migration, infrastructure, or data related.
Restore the previous stable application version where appropriate.
Verify application availability.
Verify database connectivity and integrity.
Verify critical application workflows.
Investigate the deployment issue.
Correct the issue before attempting redeployment.
Repeat deployment verification before redeployment.

Application rollback and database rollback are separate concerns.

A previous application version must not be deployed against an incompatible database schema.

If a database migration cannot safely be reversed, recovery must use the documented backup and recovery procedure rather than an unsafe destructive rollback.

Rollback procedures must prioritize:

preserving application data;
preserving audit history;
preserving verified backups;
restoring service availability;
maintaining database integrity.

Production deployments should always provide a recovery path to the previous stable application state.

---

# 23. Phase 4 Production Readiness Checklist

Before considering the system production-ready, verify:

## Environment

- [ ] Production environment is configured.
- [ ] Required environment variables are present.
- [ ] Production secrets are securely managed.
- [ ] HTTPS is enabled.
- [ ] Production CORS origins are configured correctly.
- [ ] Development and production environments are independent.

## Database

- [ ] Production PostgreSQL is available.
- [ ] Database migrations are current.
- [ ] Database connectivity is verified.
- [ ] Database recovery procedure is documented and tested.

## Offline Synchronization

- [ ] Frontend persistent offline storage is available.
- [ ] IndexedDB synchronization is verified.
- [ ] Synchronization batch limits are configured.
- [ ] Synchronization timeout is configured.
- [ ] Duplicate replay is handled idempotently.
- [ ] Required operation ordering is preserved.

## Audit & Security

- [ ] Audit logging is enabled.
- [ ] Audit retention is configured.
- [ ] Audit records remain immutable.
- [ ] Authentication protection is configured.
- [ ] Suspicious/spoofing detection is configured where supported.
- [ ] Security events can be reviewed by administrators.
- [ ] Sensitive information is excluded from logs.

## Backup & Recovery

- [ ] Backup scheduling is configured.
- [ ] Manual backup capability is available.
- [ ] Full, Incremental, and Differential backup workflows are supported.
- [ ] Backup verification succeeds.
- [ ] Backup retention is configured.
- [ ] At least one verified recovery point is available.
- [ ] Recovery procedure has been tested.
- [ ] Previously verified backups are protected from failed newer backups.

## Background Processing

- [ ] Required background jobs are configured.
- [ ] Scheduled jobs execute successfully.
- [ ] Failed jobs are observable.
- [ ] Background processing is isolated from request handling.
- [ ] Background jobs do not bypass business rules.

## Deployment

- [ ] Backend deployment succeeds.
- [ ] Frontend deployment succeeds.
- [ ] Health/readiness checks pass.
- [ ] Deployment verification passes.
- [ ] Rollback procedure is available.
- [ ] Production monitoring is operational.
- [ ] All relevant tests pass.

The system should be considered production-ready only after the required Phase 4 verification and recovery checks have passed.