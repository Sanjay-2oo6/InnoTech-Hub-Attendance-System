# backend_environment.md — Environment Variables & Configuration

> All environment variables required by the backend (and shared between frontend/backend), with defaults and generation steps.

## 1. Backend-Only Variables

These control backend behavior and secrets:

| Variable | Type | Default | Required | Notes |
|---|---|---|---|---|
| `DATABASE_URL` | string | none | **YES** | PostgreSQL connection string |
| `JWT_SECRET_KEY` | string | none | **YES** | Secret key for signing JWT tokens (min 32 chars) |
| `JWT_ALGORITHM` | string | `HS256` | no | JWT signing algorithm |
| `JWT_EXPIRE_MINUTES` | int | `60` | no | Token expiration time |
| `ENVIRONMENT` | string | `development` | no | `development`, `staging`, or `production` |
| `LOG_LEVEL` | string | `INFO` | no | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `MEDIA_ROOT` | string | `./media` | no | Directory for storing photo evidence |

## 2. Shared Variables (Frontend + Backend)

These must match between frontend and backend:

| Variable | Where | Type | Notes |
|---|---|---|---|
| `API_BASE_URL` | Backend: `CORS_ORIGINS` | string | Allowed frontend URL (for CORS) — typically `http://localhost:5173` (dev) |
| `FRONTEND_URL` | Backend: `CORS_ORIGINS` | string | Used in error responses, email links (future) |

## 3. Example `.env` Files

### Backend `.env` (git-ignored, local development)

```
# Database
DATABASE_URL=postgresql://postgres:devpassword@localhost:5432/attendance_app_dev

# JWT
JWT_SECRET_KEY=your-random-secret-key-min-32-chars-long
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60

# CORS / Frontend
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# App config
ENVIRONMENT=development
LOG_LEVEL=DEBUG
MEDIA_ROOT=./media
```

### `.env.example` (committed to repo, for documentation)

```
# PostgreSQL connection string
# Format: postgresql://[user]:[password]@[host]:[port]/[database]
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/attendance_app_dev

# JWT secret — generate with: python -c "import secrets; print(secrets.token_urlsafe(32))"
JWT_SECRET_KEY=your_secret_key_here_min_32_chars

# JWT settings
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60

# Frontend URL (for CORS allow-list)
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

# Environment: development, staging, production
ENVIRONMENT=development

# Logging level: DEBUG, INFO, WARNING, ERROR
LOG_LEVEL=DEBUG

# Directory to store uploaded photos
MEDIA_ROOT=./media
```

## 4. How to Generate `JWT_SECRET_KEY`

```bash
# Option 1: Python
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Option 2: OpenSSL
openssl rand -hex 32

# Option 3: Linux/Mac
head -c 32 /dev/urandom | base64
```

Output example:
```
eJyLjgUAARUBuQ==  # (actual output will vary)
```

Copy the output into your `.env` file as the value of `JWT_SECRET_KEY`.

## 5. PostgreSQL Connection String Format

```
postgresql://[user]:[password]@[host]:[port]/[database]
```

**Examples:**

Local (Docker):
```
postgresql://postgres:devpassword@localhost:5432/attendance_app_dev
```

Local (native install):
```
postgresql://postgres:your_pg_password@127.0.0.1:5432/attendance_app_dev
```

Remote (future, production):
```
postgresql://user:password@db.example.com:5432/attendance_app_prod
```

## 6. Loading Environment Variables in Code

```python
# app/core/config.py
from pydantic_settings import BaseSettings
import os

class Settings(BaseSettings):
    database_url: str = os.getenv("DATABASE_URL")
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
    cors_origins: list = os.getenv("CORS_ORIGINS", "").split(",")
    environment: str = os.getenv("ENVIRONMENT", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    media_root: str = os.getenv("MEDIA_ROOT", "./media")

settings = Settings()

# Usage:
# from app.core.config import settings
# print(settings.jwt_expire_minutes)  # 60
```

## 7. CORS Configuration

```python
# app/main.py
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,  # ["http://localhost:5173", ...]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

This allows the frontend running on `localhost:5173` to make cross-origin requests to the backend on `localhost:8000`.

## 8. Secret Handling Best Practices

| Practice | Implementation |
|---|---|
| Never commit `.env` | Add to `.gitignore`: `backend/.env` |
| Version `.env.example` instead | Commit `.env.example` with placeholders |
| Use strong secrets | Min 32 random characters (use `secrets` module) |
| Rotate regularly (production) | Change `JWT_SECRET_KEY` and redeploy every 6 months |
| Don't log secrets | Never print or log `JWT_SECRET_KEY`, passwords, tokens |
| Use environment-specific values | Dev ≠ staging ≠ production secrets |

## 9. Logging Configuration

```python
# app/core/logging.py
import logging
from app.core.config import settings

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)
```

**Log levels:**
- `DEBUG` — detailed info, useful for development
- `INFO` — general info (logins, check-ins, session closes)
- `WARNING` — something unexpected but not an error
- `ERROR` — error occurred but app continues

## 10. Media Directory

Photos are stored in `MEDIA_ROOT` (default: `./media`):

```
media/
├── 2026/
│   ├── 08/
│   │   ├── 01/
│   │   │   ├── uuid1.jpg
│   │   │   └── uuid2.jpg
│   │   └── 02/
│   │       └── uuid3.jpg
```

**In development:** Create `media/` folder in project root. `.gitignore` it (photos are large).

**In production:** Store in S3 or similar (not included in Phase 1).

## 11. Database Connection Pooling

```python
# app/core/database.py
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.pool import NullPool, QueuePool

engine = create_async_engine(
    settings.database_url,
    poolclass=QueuePool,
    pool_size=5,            # Max 5 connections in pool
    max_overflow=10,        # Allow up to 10 temporary connections
    pool_recycle=3600,      # Recycle connections every 1 hour
    echo=False              # Set to True for SQL logging (DEBUG only)
)
```

**For local dev with SQLite (if you want to switch):**
```python
engine = create_async_engine(
    "sqlite+aiosqlite:///./attendance.db",
    poolclass=NullPool,  # SQLite doesn't need connection pooling
    echo=False
)
```

## 12. Environment Variable Checklist

Before running the backend, verify:

```bash
# Check backend/.env exists
ls -la backend/.env

# Check required variables are set
echo $DATABASE_URL
echo $JWT_SECRET_KEY

# Test database connection
python -m alembic upgrade head  # Run migrations

# Start backend
uvicorn app.main:app --reload --port 8000
```

If you get "DATABASE_URL not set" error, copy `.env.example` to `.env` and fill in the values:
```bash
cp backend/.env.example backend/.env
# Edit backend/.env with your local database URL and generated JWT secret
```
# 13. Phase 3 Environment Extensions

Phase 3 extends the backend environment configuration to support activity management, activity evidence, and reusable templates.

The existing authentication, database, and logging configuration remain unchanged.

---

## 13.1 Additional Environment Variables

The following optional environment variables are introduced for the Activity Layer.

| Variable | Type | Default | Required | Notes |
|---|---|---|---|---|
| `ACTIVITY_MEDIA_ROOT` | string | `./media/activities` | no | Root directory for activity evidence |
| `MAX_ACTIVITY_PHOTOS` | int | `10` | no | Maximum photos per activity submission |
| `MAX_ACTIVITY_VIDEOS` | int | `2` | no | Maximum videos per activity submission |
| `MAX_VIDEO_DURATION_SECONDS` | int | `60` | no | Maximum video duration |
| `MAX_PHOTO_SIZE_MB` | int | `5` | no | Maximum uploaded photo size |
| `MAX_VIDEO_SIZE_MB` | int | `100` | no | Maximum uploaded video size |

---

## 13.2 Updated `.env.example`

Append the following values.

```env
# Activity Layer

ACTIVITY_MEDIA_ROOT=./media/activities

MAX_ACTIVITY_PHOTOS=10

MAX_ACTIVITY_VIDEOS=2

MAX_VIDEO_DURATION_SECONDS=60

MAX_PHOTO_SIZE_MB=5

MAX_VIDEO_SIZE_MB=100
```

---

## 13.3 Activity Media Storage

Activity evidence is stored separately from attendance evidence.

```
media/

├── attendance/

└── activities/

    ├── photos/

    └── videos/
```

Only metadata is stored in PostgreSQL.

Physical files remain in the configured media directory.

---

## 13.4 File Optimization

Before storing evidence:

- optimize images while preserving review quality;
- compress videos where appropriate;
- preserve sufficient quality for administrator review.

Optimization should reduce storage requirements without affecting usability.

---

## 13.5 Database Configuration

No additional database connection settings are required.

Phase 3 uses the existing:

- PostgreSQL configuration;
- SQLAlchemy configuration;
- Alembic migration process;
- connection pooling.

Only new migrations are added.

---

## 13.6 Deployment Notes

Deployment should additionally verify:

- activity media directory exists;
- directory permissions allow uploads;
- sufficient storage capacity exists;
- media directory is excluded from version control.

---

## 13.7 Environment Checklist

Before running Phase 3:

- verify activity media directory exists;
- verify upload limits are configured;
- verify database migrations executed successfully;
- verify media directory permissions;
- verify evidence uploads succeed.

---

## 13.8 Phase 3 Environment Principles

Phase 3 follows the existing environment strategy.

Principles:

- configuration through environment variables;
- no hard-coded paths;
- upload limits remain configurable;
- media stored outside source code;
- database configuration remains unchanged;
- environment-specific configuration remains supported.

# 14. Phase 4 Environment Extensions

Phase 4 extends the backend environment configuration to support production hardening.

The existing authentication, database, logging, and media configuration remain unchanged.

Phase 4 introduces configuration for:

- offline synchronization;
- audit logging;
- spoofing and suspicious-activity detection;
- authentication protection;
- backup management;
- scheduled background processing.

Background processing is a supporting implementation mechanism and is not treated as a separate Phase 4 business capability.

---

## 14.1 Additional Environment Variables

The following optional environment variables are introduced.

| Variable | Type | Default | Required | Notes |
|---|---|---|---|---|
| `MAX_LOGIN_ATTEMPTS` | int | `5` | no | Maximum failed login attempts before temporary account lock |
| `ACCOUNT_LOCK_MINUTES` | int | `15` | no | Temporary account lock duration |
| `SPOOFING_ALERT_THRESHOLD` | int | `3` | no | Number of repeated suspicious events before administrator notification |
| `MAX_SYNC_BATCH_SIZE` | int | `500` | no | Maximum operations accepted in a single synchronization request |
| `SYNC_TIMEOUT_SECONDS` | int | `120` | no | Maximum synchronization request processing time |
| `AUDIT_RETENTION_DAYS` | int | Organization Defined | no | Audit retention policy |
| `BACKUP_STORAGE_PATH` | string | `./backups` | no | Backup storage location when filesystem storage is used |
| `BACKUP_VERIFICATION_ENABLED` | bool | `true` | no | Automatically verify completed backups |
| `BACKUP_RETENTION_DAYS` | int | Organization Defined | no | Backup retention policy |

The frontend offline queue does not require a backend environment variable because it is maintained in frontend persistent storage such as IndexedDB.

---

## 14.2 Updated `.env.example`

Append the following values:

```env
# Phase 4 Production Hardening

# Authentication protection
MAX_LOGIN_ATTEMPTS=5
ACCOUNT_LOCK_MINUTES=15

# Suspicious-activity detection
SPOOFING_ALERT_THRESHOLD=3

# Offline synchronization
MAX_SYNC_BATCH_SIZE=500
SYNC_TIMEOUT_SECONDS=120

# Audit logging
AUDIT_RETENTION_DAYS=<organization_defined>

# Backup management
BACKUP_STORAGE_PATH=./backups
BACKUP_VERIFICATION_ENABLED=true
BACKUP_RETENTION_DAYS=<organization_defined>
```

---

## 14.3 Backup Configuration

Phase 4 introduces configurable backup management.

Backup configuration controls:

backup storage location;
verification behavior;
retention policy.

Supported backup types remain:

Full;
Incremental;
Differential.

Backup files remain external to PostgreSQL.

Only backup metadata is stored within the application database.

Backup metadata may include:

backup type;
start time;
completion time;
status;
verification status;
retention information;
initiating actor where applicable;
operational notes.

Every completed backup must undergo verification when BACKUP_VERIFICATION_ENABLED=true.

A backup must not be treated as a valid recovery point until verification succeeds.

If verification fails:

record the verification failure;
mark the backup as failed or invalid according to the backup workflow;
notify administrators;
preserve previously verified backups;
do not replace the last known verified recovery point with an unverified backup.

---

## 14.4 ynchronization Configuration

Offline synchronization is configurable through environment variables.

Configuration controls:

maximum synchronization batch size;
synchronization timeout;
operational tuning.

The frontend maintains the offline queue using persistent client-side storage such as IndexedDB.

The backend remains authoritative for processing synchronized operations.

The backend does not maintain a PostgreSQL offline-operation queue.

Each offline operation must contain a unique client-generated operation ID so that synchronization can be processed idempotently.

The synchronization service must:

validate synchronization requests;
enforce the same applicable business rules used by online operations;
preserve required operation ordering;
prevent duplicate replay;
return operation-level synchronization results;
handle partial failures without corrupting successfully synchronized data.

Environment configuration must not change backend business rules.

---

## 14.5 Authentication Security Configuration

Authentication security introduces configurable protection.

Configuration includes:

failed login threshold;
temporary account lock duration;
suspicious-activity alert threshold.

These values remain configurable without requiring application code changes.

Authentication protection must remain consistent across deployment environments.

Security thresholds must be reviewed before production deployment.

---

## 14.6 Environment Profiles

Production hardening features should be configured according to deployment environment.

Feature	    Development	    Staging	    Production
Audit Logging	    Enabled	    Enabled	    Enabled
Login Protection	Optional	Enabled     Enabled
Spoofing Detection	Optional	Enabled	    Enabled
Automatic Backup Verification	Optional	Enabled	    Enabled
Scheduled Background Jobs	Optional	Enabled	    Enabled

These profiles represent recommended operational defaults.

Individual deployments may override them through environment configuration where appropriate.

Core security and integrity controls must not be disabled in production merely to simplify deployment.

---

## 14.7 Logging Configuration

Production logging should additionally capture operational events related to:

authentication activity;
synchronization processing;
suspicious/spoofing detections;
security event processing;
backup execution;
backup verification;
scheduled background jobs.

Sensitive information must never be written to logs.

Logs must not contain:

passwords;
JWT secrets;
access tokens;
database credentials;
private evidence contents;
unnecessary sensitive request data.

Operational logs and immutable audit logs serve different purposes.

Operational logs may be rotated according to infrastructure policy, while required audit records must follow the configured audit retention policy.

---

## 14.8 Deployment Checklist

Before deploying Phase 4 verify:

Environment and Secrets
production environment variables are configured;
required secrets are present;
production secrets are different from development and staging secrets;
secrets are not committed to source control;
CORS origins contain only approved frontend origins;
ENVIRONMENT=production is configured.

Database
production PostgreSQL connection is valid;
required migrations have been reviewed;
migrations execute successfully;
database connectivity is verified;
connection-pool settings are appropriate for the deployment.

Synchronization
MAX_SYNC_BATCH_SIZE is configured;
SYNC_TIMEOUT_SECONDS is configured;
frontend IndexedDB synchronization is available;
no PostgreSQL offline queue is expected;
synchronization endpoints are reachable;
idempotent replay behavior is verified.

Audit and Security
audit logging is enabled;
audit retention policy is configured;
authentication protection thresholds are configured;
spoofing/suspicious-activity detection is enabled where supported;
security-event handling is operational;
sensitive information is excluded from logs.

Backups
backup storage is available;
backup permissions are correct;
supported backup types are configured;
automatic verification is enabled;
backup retention policy is configured;
at least one verified recovery point exists;
recovery procedures have been tested.

Background Processing
required scheduled jobs are configured;
background processing is isolated from request handling;
failed jobs are observable;
backup and verification jobs execute successfully;
background jobs do not bypass business rules.

---

## 14.9 Environment Principles

Phase 4 extends the existing environment strategy.

Principles:

configuration through environment variables;
secrets are supplied securely and never hard-coded;
production configuration is isolated from development configuration;
operational limits remain configurable;
backup verification remains enabled according to production policy;
synchronization remains configurable;
offline queue storage remains frontend-owned;
no PostgreSQL offline queue is introduced;
security thresholds remain configurable;
spoofing detection relies only on supported and reliable signals;
environment configuration must not override business rules;
backup storage remains external to PostgreSQL;
verified backups must remain protected from failed newer backups;
background processing remains supporting infrastructure;
deployment configuration remains provider-agnostic;
production data and evidence remain protected;
environment-specific configuration remains independently manageable;
backward compatibility is preserved where possible.

