# backend_testing.md — Testing Strategy & Setup

> How to test the backend: unit tests, integration tests, fixtures, and running the test suite.

## 1. Test Structure

```
backend/
├── tests/
│   ├── __init__.py
│   ├── conftest.py                    # Shared fixtures
│   ├── test_auth.py                   # Auth endpoint tests
│   ├── test_sessions.py               # Session endpoint tests
│   ├── test_attendance.py             # Check-in endpoint tests
│   ├── test_reports.py                # Report endpoint tests
│   ├── unit/
│   │   ├── test_geo_service.py        # Haversine distance tests
│   │   ├── test_auth_service.py       # Auth service tests
│   │   └── test_attendance_service.py # Check-in logic tests
│   └── integration/
│       └── test_end_to_end.py         # Full workflows
```

## 2. Testing Tools & Setup

```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-mock httpx

# Run all tests
pytest

# Run with coverage
pytest --cov=app tests/

# Run specific test file
pytest tests/test_auth.py

# Run in verbose mode
pytest -v

# Stop on first failure
pytest -x
```

## 3. Shared Fixtures (conftest.py)

```python
# tests/conftest.py
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.core.database import Base
from app.core.security import hash_password
from app.models import User, Session
from datetime import datetime, timedelta, timezone

@pytest.fixture
async def test_db():
    """Create in-memory SQLite database for testing."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session_maker = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session_maker() as session:
        yield session
    
    await engine.dispose()

@pytest.fixture
async def test_user(test_db):
    """Create a test admin user."""
    user = User(
        id="test-admin-id",
        full_name="Test Admin",
        email="admin@test.com",
        password_hash=hash_password("TestPass123!"),
        role="admin"
    )
    test_db.add(user)
    await test_db.commit()
    return user

@pytest.fixture
async def test_member(test_db):
    """Create a test member user."""
    user = User(
        id="test-member-id",
        full_name="Test Member",
        email="member@test.com",
        password_hash=hash_password("MemberPass123!"),
        role="member"
    )
    test_db.add(user)
    await test_db.commit()
    return user

@pytest.fixture
async def test_session(test_db, test_user):
    """Create a test session."""
    now = datetime.now(timezone.utc)
    session = Session(
        id="test-session-id",
        title="Test Session",
        purpose="For testing",
        date=now.date(),
        start_time=now,
        end_time=now + timedelta(hours=3),
        grace_period_minutes=10,
        venue_lat=12.9716,
        venue_lng=77.5946,
        radius_meters=50,
        status="open",
        created_by=test_user.id
    )
    test_db.add(session)
    await test_db.commit()
    return session

@pytest.fixture
def client(test_db):
    """FastAPI test client."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.core.database import get_db
    
    async def override_get_db():
        yield test_db
    
    app.dependency_overrides[get_db] = override_get_db
    
    with TestClient(app) as client:
        yield client
    
    app.dependency_overrides.clear()
```

## 4. Unit Tests (Example: Auth Service)

```python
# tests/unit/test_auth_service.py
import pytest
from fastapi import HTTPException
from app.services.auth_service import AuthService

@pytest.mark.asyncio
async def test_login_success(test_db, test_user):
    """Verify successful login returns JWT and user profile."""
    service = AuthService(test_db)
    
    result = await service.login("admin@test.com", "TestPass123!")
    
    assert result["access_token"]
    assert result["token_type"] == "bearer"
    assert result["user"]["email"] == "admin@test.com"
    assert result["user"]["role"] == "admin"

@pytest.mark.asyncio
async def test_login_invalid_email(test_db):
    """Verify login fails with non-existent email."""
    service = AuthService(test_db)
    
    with pytest.raises(HTTPException) as exc_info:
        await service.login("nonexistent@test.com", "password")
    
    assert exc_info.value.status_code == 401
    assert "INVALID_CREDENTIALS" in exc_info.value.detail

@pytest.mark.asyncio
async def test_login_invalid_password(test_db, test_user):
    """Verify login fails with wrong password."""
    service = AuthService(test_db)
    
    with pytest.raises(HTTPException) as exc_info:
        await service.login("admin@test.com", "WrongPassword123!")
    
    assert exc_info.value.status_code == 401
```

## 5. Integration Tests (Endpoint Tests)

```python
# tests/test_auth.py
import pytest
from fastapi.testclient import TestClient

def test_login_endpoint(client, test_user):
    """Test POST /auth/login endpoint."""
    response = client.post(
        "/auth/login",
        json={
            "email": "admin@test.com",
            "password": "TestPass123!"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["access_token"]
    assert data["user"]["role"] == "admin"

def test_get_me_endpoint(client, test_user):
    """Test GET /me endpoint."""
    # First login to get token
    login_response = client.post(
        "/auth/login",
        json={"email": "admin@test.com", "password": "TestPass123!"}
    )
    token = login_response.json()["access_token"]
    
    # Call /me with token
    response = client.get(
        "/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "admin@test.com"

def test_login_invalid_credentials(client):
    """Test login with wrong password."""
    response = client.post(
        "/auth/login",
        json={
            "email": "admin@test.com",
            "password": "WrongPassword"
        }
    )
    
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
```

## 6. Testing Attendance Check-in (Complex)

```python
# tests/test_attendance.py
import pytest
from app.services.attendance_service import AttendanceService
from datetime import datetime, timezone

@pytest.mark.asyncio
async def test_check_in_success(test_db, test_session, test_member):
    """Test successful check-in inside radius."""
    service = AttendanceService(test_db)
    
    record = await service.check_in(
        session_id=test_session.id,
        member_id=test_member.id,
        lat=12.9716,        # Same as venue
        lng=77.5946,
        gps_accuracy=12,    # Good accuracy
        photo_path="media/2026/08/01/test.jpg"
    )
    
    assert record.final_status == "present"
    assert record.distance_meters < 50  # Within radius

@pytest.mark.asyncio
async def test_check_in_outside_radius(test_db, test_session, test_member):
    """Test check-in outside radius is rejected."""
    service = AttendanceService(test_db)
    
    with pytest.raises(HTTPException) as exc_info:
        await service.check_in(
            session_id=test_session.id,
            member_id=test_member.id,
            lat=13.1939,      # ~20km away
            lng=77.6245,
            gps_accuracy=12,
            photo_path="media/2026/08/01/test.jpg"
        )
    
    assert exc_info.value.status_code == 422
    assert "OUTSIDE_RADIUS" in exc_info.value.detail

@pytest.mark.asyncio
async def test_check_in_duplicate(test_db, test_session, test_member):
    """Test duplicate check-in is rejected."""
    service = AttendanceService(test_db)
    
    # First check-in succeeds
    await service.check_in(
        session_id=test_session.id,
        member_id=test_member.id,
        lat=12.9716,
        lng=77.5946,
        gps_accuracy=12,
        photo_path="media/2026/08/01/test.jpg"
    )
    
    # Second check-in fails
    with pytest.raises(HTTPException) as exc_info:
        await service.check_in(
            session_id=test_session.id,
            member_id=test_member.id,
            lat=12.9716,
            lng=77.5946,
            gps_accuracy=12,
            photo_path="media/2026/08/01/test2.jpg"
        )
    
    assert exc_info.value.status_code == 409
    assert "DUPLICATE_CHECK_IN" in exc_info.value.detail
```

## 7. Testing Distance Calculation (GeoService)

```python
# tests/unit/test_geo_service.py
import pytest
from app.services.geo_service import GeoService

def test_haversine_distance():
    """Test Haversine distance calculation."""
    geo = GeoService()
    
    # Distance from Bangalore to Delhi: ~2,040 km
    distance = geo.haversine(
        lat1=12.9716,  # Bangalore
        lng1=77.5946,
        lat2=28.7041,  # Delhi
        lng2=77.1025
    )
    
    # Should be approximately 2,040,000 meters (±5%)
    assert 1_938_000 < distance < 2_142_000
    
    # Distance from point to itself should be ~0
    distance = geo.haversine(12.9716, 77.5946, 12.9716, 77.5946)
    assert distance < 1  # Less than 1 meter

def test_haversine_accuracy():
    """Test distance is within acceptable accuracy."""
    geo = GeoService()
    
    # Two points 100m apart
    distance = geo.haversine(
        12.9716, 77.5946,
        12.97175, 77.59485  # ~100m northeast
    )
    
    # Should be approximately 100 meters
    assert 90 < distance < 110
```

## 8. Test Database Cleanup

Tests use an in-memory SQLite database that's recreated for each test, so no cleanup needed. For real PostgreSQL tests (integration suite):

```python
@pytest.fixture
async def real_test_db():
    """Connect to real PostgreSQL for integration tests."""
    engine = create_async_engine(
        "postgresql+asyncpg://user:pass@localhost/test_db"
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = sessionmaker(engine, class_=AsyncSession)
    
    async with async_session() as session:
        yield session
    
    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()
```

## 9. Acceptance Criteria Tests (From PRD.md §7)

Map PRD acceptance criteria to test cases:

| PRD ID | Test | Covers |
|---|---|---|
| F01 | `test_check_in_success` | Eligible member checks in inside radius and within time |
| F02 | `test_check_in_duplicate` | Duplicate check-in blocked |
| F03 | `test_check_in_outside_radius` | Outside radius rejected or pending_verification |
| F04 | `test_check_in_poor_gps_accuracy` | GPS accuracy too low → pending_verification |
| F10 | `test_export_attendance_xlsx` | Excel report generated and matches database |

## 10. Running Tests in CI/CD

```bash
# Run tests with coverage report
pytest --cov=app --cov-report=html tests/

# Run only fast unit tests (skip integration)
pytest tests/unit/

# Run with specific markers
pytest -m "not integration" tests/

# Generate JUnit XML for CI tools
pytest --junitxml=test-results.xml tests/
```

## 11. Test Coverage Target

**Phase 1 goal: 70% coverage minimum**

```bash
pytest --cov=app tests/

# Output:
# Name                      Stmts   Miss  Cover
# ─────────────────────────────────────────────
# app/api/auth.py              20      2    90%
# app/api/sessions.py          35      5    86%
# app/services/auth_service.py 25      0   100%
# ...
# TOTAL                       300     90    70%
```

Higher priority to test:
- Auth logic (must be correct)
- Check-in validation (core business logic)
- Distance calculation (single point of failure)

Lower priority:
- Response formatting (caught by manual testing)
- Error messages (low impact)
`

## 12. Phase 2 Testing Strategy

Phase 2 introduces attendance lifecycle management, presence monitoring, administrator approvals, and enhanced reporting.

These features require additional unit tests, integration tests, and end-to-end workflow tests.

---

## 12.1 Test Structure

Extend the existing structure.

```
tests/

├── test_active_attendance.py

├── test_presence_monitoring.py

├── test_early_checkout.py

├── test_monitoring.py

├── unit/

│   ├── test_presence_service.py

│   ├── test_monitoring_service.py

│   └── test_checkout_service.py

└── integration/

    └── test_phase2_workflow.py
```

---

## 12.2 Unit Tests

Service layer tests should verify business logic independently of the API.

Required coverage:

### Attendance Service

- Active attendance retrieval
- Check-out completion
- Attendance duration calculation
- Attendance summary generation
- Invalid attendance transitions

### Presence Service

- Inside venue detection
- Outside venue detection
- Timeline event creation
- Duplicate event prevention
- Timeline ordering

### Early Check-out Service

- Request creation
- Approval
- Rejection
- Duplicate requests
- Invalid requests

### Monitoring Service

- Live statistics
- Active attendance
- Pending approvals
- Attendance counts

---

## 12.3 API Integration Tests

Create endpoint tests for:

### Attendance

- GET /attendance/active
- POST /attendance/check-out
- GET /attendance/summary

### Presence

- GET /attendance/timeline

### Early Check-out

- POST /attendance/early-checkout
- GET /attendance/approval-status

### Administrator

- POST approve endpoint
- POST reject endpoint
- GET monitoring endpoint
- GET monitoring statistics

---

## 12.4 Attendance Lifecycle Tests

Verify the complete attendance lifecycle.

```
Check In

↓

Active Attendance

↓

(Optional)

Early Check-out Request

↓

Administrator Decision

↓

Approved

↓

Check Out

↓

Attendance Summary
```

Each transition should be tested.

---

## 12.5 Presence Monitoring Tests

Verify:

- entering venue;
- leaving venue;
- returning;
- multiple presence updates;
- chronological timeline generation.

Ensure duplicate events are not created.

---

## 12.6 Early Check-out Tests

Verify:

- valid request;
- invalid request;
- duplicate request;
- approval;
- rejection;
- unauthorized approval attempts;
- approval after attendance completion.

---

## 12.7 Authorization Tests

Verify:

Members:

- cannot approve requests;
- cannot access monitoring endpoints;
- cannot access other members' attendance.

Administrators:

- can approve requests;
- can reject requests;
- can view monitoring data;
- cannot modify another administrator's resources.

---

## 12.8 Reporting Tests

Verify reports include:

- attendance duration;
- check-out time;
- approval status;
- approval timestamps;
- attendance summary.

Ensure exported reports match database records.

---

## 12.9 Performance Tests

Verify:

- monitoring endpoints remain responsive;
- timeline queries scale efficiently;
- large attendance datasets are handled correctly;
- no N+1 query issues exist.

---

## 12.10 Error Handling Tests

Verify expected responses for:

- invalid attendance state;
- attendance already completed;
- approval pending;
- approval rejected;
- missing attendance record;
- invalid session;
- unauthorized access.

Responses must follow the standard API error format.

---

## 12.11 Acceptance Criteria

Each Phase 2 feature should include tests covering:

| Feature | Required Tests |
|----------|----------------|
| Active Attendance | Lifecycle, retrieval, completion |
| Presence Monitoring | Timeline generation, presence calculation |
| Early Check-out | Request, approval, rejection |
| Administrator Monitoring | Statistics, live attendance, pending approvals |
| Attendance Summary | Summary generation and report accuracy |

---

## 12.12 Coverage Goal

**Phase 2 target: 85% minimum backend coverage**

Priority order:

1. Attendance lifecycle
2. Presence monitoring
3. Early check-out workflow
4. Monitoring services
5. Reporting enhancements

Business logic inside `app/services/` should receive the highest level of test coverage.

# 13. Phase 3 Testing Strategy

Phase 3 introduces activity management, volunteer assignments, evidence management, assignment submission, administrator review, and reusable activity templates.

These features require additional unit tests, integration tests, workflow tests, and performance testing.

---

## 13.1 Test Structure

Extend the existing structure.

```
tests/

├── test_activities.py
├── test_activity_assignments.py
├── test_activity_reviews.py
├── test_activity_templates.py
├── unit/
│   ├── test_activity_service.py
│   ├── test_activity_assignment_service.py
│   ├── test_activity_review_service.py
│   └── test_activity_template_service.py
└── integration/
    └── test_phase3_workflow.py
```

---

## 13.2 Unit Tests

Service layer tests should verify business logic independently of the API.

### Activity Service

- activity creation
- activity updates
- activity publication
- activity cancellation
- activity archival

### Activity Assignment Service

- assignment creation
- duplicate assignment prevention
- assignment validation
- assignment status changes

### Activity Assignment Service

- assignment creation
- duplicate assignment prevention
- assignment validation
- assignment status changes
- assignment start
- evidence upload validation
- evidence limit validation
- assignment submission validation

### Activity Review Service

- verification
- needs changes
- review history
- invalid review transitions

### Activity Template Service

- template creation
- template update
- template retrieval
- activity generation

---

## 13.3 API Integration Tests

Create endpoint tests for:

### Activities

- POST /activities
- GET /activities
- GET /activities/{id}
- PATCH /activities/{id}
- POST /activities/{id}/publish
- POST /activities/{id}/cancel
- POST /activities/{id}/archive

### Assignments

- POST /activities/{id}/assign
- GET /activities/{id}/assignments
- GET /members/me/assignments

### Evidence

- POST /assignments/{id}/photos
- POST /assignments/{id}/videos
- GET /assignments/{id}/evidence
- DELETE /assignments/{id}/evidence/{evidenceId}
- POST /assignments/{id}/submit

### Reviews

- GET /activities/review/pending
- POST /reviews/{id}/verify
- POST /reviews/{id}/needs-changes

### Templates

- POST /activity-templates
- GET /activity-templates
- POST /activity-templates/{id}/apply

---

## 13.4 Activity Workflow Tests

Verify the complete activity lifecycle.

```
Draft

↓

Published

↓

Assigned

↓

In Progress

↓

Submitted

↓

Verified
```

Also verify:

```
Submitted

↓

Needs Changes

↓

In Progress

↓

Submitted

↓

Verified
```

Each transition should be tested.

---

## 13.5 Evidence Tests

Verify:

- photo upload;
- video upload;
- maximum photo limit;
- maximum video limit;
- maximum video duration;
- invalid file types;
- evidence retrieval;
- evidence becomes read-only after submission.
- evidence deletion before submission;
- evidence modification blocked after submission.

---

## 13.6 Assignment Tests

Verify:

- one activity assigned to multiple volunteers;
- duplicate assignment prevention;
- assignment conflict detection;
- independent assignment lifecycle;
- administrator-only assignment creation.

---

## 13.7 Template Tests

Verify:

- template creation;
- template modification;
- template retrieval;
- template application;
- generated activities remain independent of the template.

---

## 13.8 Authorization Tests

Verify:

Members:

- cannot create activities;
- cannot assign volunteers;
- cannot review activities;
- cannot modify another member's assignment.

Administrators:

- can create activities;
- can assign volunteers;
- can review submissions;
- can manage templates.

---

## 13.9 Performance Tests

Verify:

- activity list retrieval remains responsive;
- assignment queries use indexes efficiently;
- review queue scales correctly;
- evidence retrieval performs efficiently;
- template application handles bulk activity generation.

---

## 13.10 Error Handling Tests

Verify expected responses for:

- activity not found;
- duplicate assignment;
- invalid activity state;
- assignment not found;
- submission already completed;
- evidence limit exceeded;
- invalid review state;
- template not found;
- unauthorized access.

Responses must follow the standard API error format.

---

## 13.11 Acceptance Criteria

Each Phase 3 feature should include tests covering:

| Feature | Required Tests |
|----------|----------------|
| Activity Management | Creation, publication, cancellation, archival |
| Assignment | Assignment, duplicate prevention, lifecycle |
| Evidence Submission | Upload, validation, submission |
| Evidence | Upload, limits, retrieval |
| Review Workflow | Verification, needs changes, review history |
| Activity Templates | Creation, application, independence |

---

## 13.12 Coverage Goal

**Phase 3 target: 90% minimum backend coverage**

Priority order:

1. Activity lifecycle
2. Assignment workflow
3. Review workflow
4. Evidence management
5. Template generation

Business logic inside the Activity services should receive the highest level of automated test coverage.

14. Phase 4 Testing Strategy
Phase 4 introduces production hardening through offline synchronization, audit logging, spoofing and suspicious-activity detection, backup and recovery, and production deployment.
These capabilities require testing beyond traditional business workflows to ensure synchronization reliability, audit integrity, security monitoring, recoverability, and deployment readiness.

14.1 Test Structure
Extend the existing structure.
tests/

├── test_sync.py
├── test_audit_logs.py
├── test_spoofing.py
├── test_backups.py
└── test_deployment.py

├── unit/
│   ├── test_synchronization_service.py
│   ├── test_audit_log_service.py
│   ├── test_spoofing_detection_service.py
│   └── test_backup_service.py

└── integration/
    └── test_phase4_workflow.py
Background processing tests may be included with the relevant service tests or in a dedicated test module when implementation requires it.

14.2 Unit Tests
Service layer tests should verify Phase 4 business and infrastructure behavior independently of API endpoints.
Synchronization Service
Required coverage:
- synchronization payload validation;
- client operation ID validation;
- duplicate operation detection;
- idempotent replay;
- required operation ordering;
- delegation to the appropriate business service;
- preservation of existing business rules;
- successful synchronization result generation;
- partial synchronization failure handling;
- synchronization conflict handling.
The backend must remain authoritative during synchronization.

Audit Log Service
Required coverage:
- audit record creation;
- immutable audit records;
- actor recording;
- action recording;
- entity/resource recording;
- previous value recording;
- new value recording;
- timestamp generation;
- retention metadata handling where applicable.

Spoofing Detection Service
Required coverage:
- mock-location detection where supported;
- impossible-travel detection;
- abnormal GPS movement detection;
- GPS accuracy anomaly detection;
- timestamp inconsistency detection;
- suspicious repeated-location behavior;
- security event creation;
- confidence recording.

Detection tests must use only signals reliably available from the supported platform.
Spoofing detection must not automatically:
- ban the user;
- reject authentication;
- invalidate attendance;
- determine disciplinary action.
Backup Service
Required coverage:
- manual backup creation;
- scheduled backup execution;
- Full backup handling;
- Incremental backup handling;
- Differential backup handling;
- backup metadata persistence;
- backup verification;
- failed backup handling;
- failed verification handling;
- preservation of previously verified backups.
Backup files remain external to PostgreSQL while backup metadata is stored in the database.
Background Processing
Background processing is a supporting implementation mechanism rather than a separate Phase 4 capability.
Tests should verify:
- immediate background task execution;
- scheduled background task execution;
- task isolation from request handling;
- task failure handling;
- task retry or recovery behavior where implemented;
- execution ordering where ordering is required.

14.3 API Integration Tests
Create endpoint tests for the Phase 4 API surface.
Synchronization
Test:
- synchronization request processing;
- valid synchronization payloads;
- invalid synchronization payloads;
- duplicate operation handling;
- synchronization result generation;
- synchronization conflict handling;
- repeated synchronization requests;
- required operation ordering.
Audit Logs
Test:
- administrator audit-log retrieval;
- pagination;
- filtering;
- chronological ordering;
- access control;
- preservation of audit history.
Audit records must not expose an API operation that allows modification or deletion.
Spoofing and Suspicious Activity
Test:
- suspicious activity event creation;
- security-event retrieval;
- severity handling;
- event status handling;
- administrator access control;
- event resolution where supported.
Resolving a security event must preserve the corresponding audit history.
Backups
Test:
- administrator backup execution;
- backup status retrieval;
- backup metadata retrieval;
- backup verification results;
- recovery/restore authorization.
Deployment and Health
Test:
- application startup;
- health endpoint availability;
- readiness checks where implemented;
- database connectivity;
- required environment configuration;
- failure behavior when required dependencies are unavailable.

14.4 Offline Synchronization Tests
Verify the complete synchronization lifecycle.
Offline Operation

↓

Frontend Persistent Queue

↓

Synchronization Request

↓

Payload Validation

↓

Idempotency Check

↓

Operation Ordering

↓

Appropriate Business Service

↓

Business Validation

↓

Repository

↓

Database

↓

Synchronization Result

The persistent offline queue is maintained on the frontend using persistent local storage such as IndexedDB. PostgreSQL must not be used as the offline operation queue.
Required scenarios:
- successful synchronization;
- synchronization after temporary connectivity loss;
- duplicate operation submission;
- repeated synchronization request;
- operation ordering;
- dependency ordering;
- evidence synchronization before activity submission;
- partial synchronization failure;
- invalid synchronization payload;
- business-rule rejection;
- synchronization conflict;
- retry after failed synchronization;
- idempotent replay.
Each offline operation must use its unique client-generated operation ID.
A successfully processed operation must not create duplicate records when replayed.
Offline operations must use the same applicable business validation as equivalent online operations.

14.5 Audit Log Tests
Verify:
- audit record creation;
- correct actor;
- correct action;
- correct entity/resource;
- previous values where applicable;
- new values where applicable;
- server-side timestamp;
- immutable records;
- administrator-only retrieval;
- pagination;
- filtering;
- descending timestamp ordering by default;
- retention behavior where configured.
Audit history must remain available after the related business resource is modified or deleted when retention requirements apply.
Audit records must never be modified or deleted through normal application operations.

14.6 Spoofing and Suspicious-Activity Tests
Create simulated scenarios for supported detection signals:
- mock-location detection where available;
- impossible travel;
- abnormal GPS movement;
- GPS accuracy anomalies;
- timestamp inconsistencies;
- suspicious repeated location behavior;
- multiple suspicious events for the same user;
- different confidence levels.
Verify that detected suspicious activity creates a record in spoofing_events.
Verify that the security event contains the available detection information, such as:
- user;
- detection type;
- confidence;
- description;
- device information where available;
- location snapshot where available;
- creation timestamp.
Verify that spoofing detection does not automatically:
- ban the user;
- reject authentication;
- invalidate attendance;
- determine disciplinary action.
The final administrative decision remains outside the spoofing detection service.

14.7 Backup and Recovery Tests
Backup Creation
Verify:
- manual backup creation;
- scheduled backup creation;
- Full backups;
- Incremental backups;
- Differential backups;
- backup metadata persistence;
- successful completion status;
- failed completion status.
Backup Verification
Verify:
- successful verification;
- failed verification;
- corrupted or invalid backup detection;
- verification status persistence;
- administrator visibility of verification results.
Recovery
Verify:
- restore authorization;
- restoration from a valid verified backup;
- rejection of an invalid backup;
- recovery after a failed new backup;
- consistency of backup metadata after recovery operations.
A newly failed or unverified backup must not remove or replace the latest previously verified recovery point.
Previously verified backups must remain available when a newer backup fails.

14.8 Background Processing Tests
Background processing supports Phase 4 operations and must remain isolated from normal request handling.
Immediate Background Processing
Verify applicable immediate tasks such as:
- audit persistence where implemented asynchronously;
- notification generation;
- synchronization-related background work;
- security event recording.
Scheduled Background Processing
Verify applicable scheduled tasks such as:
- scheduled backup execution;
- backup verification;
- retention processing;
- maintenance tasks.
Verify that:
- background failures do not silently corrupt business data;
- scheduled tasks can be retried or recovered where implemented;
- request handling does not depend on long-running scheduled work;
- immediate and scheduled processing remain independently testable.

14.9 Authorization and Security Tests
Verify that Phase 4 administrative capabilities enforce authorization correctly.
Administrators
Verify that authorized administrators can:
- access audit history;
- review spoofing events;
- review security-event information;
- execute authorized backup operations;
- access deployment/operational endpoints where applicable.
Members
Verify that members:
- cannot access administrative audit history;
- cannot modify audit records;
- cannot execute administrative backup operations;
- cannot modify spoofing/security events;
- cannot access restricted production administration endpoints.
Security tests must verify authorization at the API/service boundary and not rely only on frontend restrictions.

14.10 Performance and Reliability Tests
Verify:
- large synchronization batches;
- repeated synchronization requests;
- audit-log retrieval with large datasets;
- spoofing evaluation latency;
- backup execution under expected database size;
- background task responsiveness;
- concurrent synchronization requests;
- database transaction behavior under synchronization load.
Verify that production services remain responsive under expected operational load.
Synchronization tests must ensure that duplicate requests do not create duplicate business records.

14.11 Error Handling Tests
Verify expected responses for:
- invalid synchronization payload;
- duplicate operation;
- synchronization conflict;
- synchronization business-rule rejection;
- synchronization dependency/order failure;
- backup creation failure;
- backup verification failure;
- invalid recovery source;
- unauthorized audit access;
- unauthorized security-event access;
- unauthorized backup operation;
- unavailable database;
- unavailable required production dependency;
- invalid production configuration.
Responses must continue following the standardized API error format.
Security detection events are recorded as security information and must not be treated as a generic automatic business rejection.

14.12 Deployment Tests
Verify production deployment readiness.
Application Startup
Test:
- successful application startup;
- required environment variables;
- database configuration;
- database connectivity;
- required external storage configuration;
- application health checks.
Database
Verify:
- production migrations execute successfully;
- schema matches the expected Phase 4 schema;
- application can connect after deployment;
- migration failure prevents an unsafe deployment state.
Service Availability
Verify:
- API endpoints become available after deployment;
- health checks report the correct state;
- readiness checks fail when required dependencies are unavailable;
- background processing starts correctly where configured.
Rollback
Verify:
- deployment failure is detected;
- application can return to the previous known-good deployment;
- verified backups remain available;
- rollback does not silently discard required production data.
Deployment tests should be performed in a production-like environment before production release.

14.13 Acceptance Criteria
Each Phase 4 capability should include tests covering:
Feature	Required Tests
Offline Synchronization	Validation, idempotency, duplicate prevention, ordering, conflicts, retry and business-rule consistency
Audit Logging	Creation, actor/entity recording, immutability, history, retrieval and retention
Spoofing Detection	Supported signal detection, confidence recording, security-event creation and non-automatic enforcement
Backup and Recovery	Manual, scheduled, verification, failure handling, restore and recovery-point preservation
Production Deployment	Startup, configuration, migrations, health checks, dependency failures and rollback


Background processing must be tested as supporting infrastructure for these capabilities rather than as a separate Phase 4 feature.

14.14 Coverage Goal
Phase 4 target: 95% minimum backend coverage
Priority order:
1. Synchronization
2. Audit logging
3. Spoofing and suspicious-activity detection
4. Backup and recovery
5. Production deployment
6. Supporting background processing
Business logic and production-critical infrastructure inside app/services/ should receive the highest level of automated test coverage.

14.15 Phase 4 Testing Principles
Phase 4 testing follows these principles:
- verify production reliability;
- validate operational recoverability;
- preserve business-rule consistency;
- ensure offline synchronization uses the same applicable business rules as online operations;
- prevent duplicate records during synchronization replay;
- preserve required synchronization ordering;
- verify immutable audit history;
- validate backup integrity through verification;
- preserve previously verified recovery points;
- use only reliable signals for spoofing and suspicious-activity detection;
- do not automatically punish or reject users based solely on spoofing detection;
- isolate background processing from request handling;
- verify production deployment and rollback readiness;
- preserve backward compatibility with all previous phases.


One important correction from your current file: **Phase 4 now ends at `14.15`, not `14.14`**, because deployment testing is being added as a proper section while background processing remains supporting infrastructure. The existing Phase 1–3 content is otherwise left untouched. :contentReference[oaicite:0]{index=0}