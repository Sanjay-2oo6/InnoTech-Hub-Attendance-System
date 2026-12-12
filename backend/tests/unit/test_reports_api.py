"""Comprehensive unit tests for reports API endpoints."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from io import BytesIO

from fastapi import HTTPException, status as http_status
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db
from app.core.security import require_admin, get_current_user
from app.models.user import User
from app.models.session import Session
from app.models.activity import Activity, ActivityStatus, ActivityPriority
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.attendance import AttendanceRecord, AttendanceStatus
from app.models.presence_event import PresenceEvent, PresenceEventType
from app.models.progress_update import ProgressUpdate
from app.models.evidence import Evidence, EvidenceType
from app.models.review import Review, ReviewDecision
from app.services import reports_service


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_admin_user():
    """Create mock admin user."""
    return User(
        id=uuid4(),
        full_name="Test Admin",
        email="admin@test.com",
        password_hash="hashed",
        role="admin"
    )


@pytest.fixture
def mock_member_user():
    """Create mock member user."""
    return User(
        id=uuid4(),
        full_name="Test Member",
        email="member@test.com",
        password_hash="hashed",
        role="member"
    )


@pytest.fixture
def mock_session(mock_admin_user):
    """Create mock session."""
    return Session(
        id=uuid4(),
        title="Test Session",
        date=datetime.now(timezone.utc).date(),
        created_by=mock_admin_user.id,
        created_at=datetime.now(timezone.utc)
    )


@pytest.fixture
def mock_activity(mock_admin_user):
    """Create mock activity."""
    return Activity(
        id=uuid4(),
        title="Test Activity",
        description="Test description",
        category="Testing",
        priority=ActivityPriority.MEDIUM,
        status=ActivityStatus.PUBLISHED,
        created_by=mock_admin_user.id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )


@pytest.fixture
def mock_session_param(mock_admin_user):
    """Create another mock session."""
    return Session(
        id=uuid4(),
        title="Another Session",
        date=datetime.now(timezone.utc).date(),
        created_by=mock_admin_user.id,
        created_at=datetime.now(timezone.utc)
    )


@pytest.fixture
def client(mock_admin_user):
    """Create test client with dependency overrides."""
    client = TestClient(app)
    
    async def override_get_db():
        db = AsyncMock()
        db.execute = AsyncMock()
        db.commit = AsyncMock()
        db.rollback = AsyncMock()
        return db
    
    async def override_require_admin():
        return mock_admin_user
    
    async def override_get_current_user():
        return mock_admin_user
    
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_admin] = override_require_admin
    app.dependency_overrides[get_current_user] = override_get_current_user
    
    yield client
    app.dependency_overrides.clear()


# ============================================================================
# Tests: export_attendance
# ============================================================================

def test_export_attendance_success(client, mock_session):
    """Test successful attendance export."""
    session_id = mock_session.id
    
    with patch.object(reports_service, 'generate_attendance_excel', new_callable=AsyncMock) as mock_generate:
        mock_excel = BytesIO(b"fake excel data")
        mock_generate.return_value = mock_excel
        
        response = client.get(f"/reports/attendance.xlsx?session_id={session_id}")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        assert f"attendance_{session_id}" in response.headers.get("content-disposition", "")
        mock_generate.assert_called_once()


def test_export_attendance_session_not_found(client):
    """Test attendance export with nonexistent session."""
    session_id = uuid4()
    
    with patch.object(reports_service, 'generate_attendance_excel', new_callable=AsyncMock) as mock_generate:
        mock_generate.side_effect = HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Session not found"})
        
        response = client.get(f"/reports/attendance.xlsx?session_id={session_id}")
        
        assert response.status_code == 404


def test_export_attendance_requires_session_id(client):
    """Test attendance export requires session_id parameter."""
    response = client.get("/reports/attendance.xlsx")
    assert response.status_code == 422


def test_export_attendance_admin_only(mock_member_user):
    """Test attendance export requires admin role."""
    client = TestClient(app)
    
    async def override_get_db():
        return AsyncMock()
    
    async def override_require_admin():
        raise HTTPException(status_code=403, detail="Forbidden")
    
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[require_admin] = override_require_admin
    
    try:
        response = client.get(f"/reports/attendance.xlsx?session_id={uuid4()}")
        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()


# ============================================================================
# Tests: export_activities_report
# ============================================================================

def test_export_activities_report_success(client):
    """Test successful bulk activities report export."""
    with patch.object(reports_service, 'generate_activities_bulk_excel', new_callable=AsyncMock) as mock_generate:
        mock_excel = BytesIO(b"fake excel data")
        mock_generate.return_value = mock_excel
        
        response = client.get("/reports/activities.xlsx")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        assert "activities_report" in response.headers.get("content-disposition", "")
        mock_generate.assert_called_once()


def test_export_activities_report_with_filters(client):
    """Test activities report with combined filters."""
    event_id = uuid4()
    
    with patch.object(reports_service, 'generate_activities_bulk_excel', new_callable=AsyncMock) as mock_generate:
        mock_excel = BytesIO(b"fake excel data")
        mock_generate.return_value = mock_excel
        
        response = client.get(
            f"/reports/activities.xlsx?event_id={event_id}&category=Testing&priority=HIGH&status=PUBLISHED"
        )
        
        assert response.status_code == 200
        call_kwargs = mock_generate.call_args[1]
        assert call_kwargs['event_id'] == event_id
        assert call_kwargs['category'] == "Testing"
        assert call_kwargs['priority'] == "HIGH"
        assert call_kwargs['status'] == "PUBLISHED"


# ============================================================================
# Tests: export_activity_report
# ============================================================================

def test_export_activity_report_success(client, mock_activity):
    """Test successful activity report export."""
    activity_id = mock_activity.id
    
    with patch.object(reports_service, 'generate_activity_report_excel', new_callable=AsyncMock) as mock_generate:
        mock_excel = BytesIO(b"fake excel data")
        mock_generate.return_value = mock_excel
        
        response = client.get(f"/reports/activities/{activity_id}.xlsx")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        assert f"activity_report_{activity_id}" in response.headers.get("content-disposition", "")
        mock_generate.assert_called_once()


def test_export_activity_report_not_found(client):
    """Test activity report with nonexistent activity."""
    activity_id = uuid4()
    
    with patch.object(reports_service, 'generate_activity_report_excel', new_callable=AsyncMock) as mock_generate:
        mock_generate.side_effect = HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Activity not found"})
        
        response = client.get(f"/reports/activities/{activity_id}.xlsx")
        
        assert response.status_code == 404


def test_export_activity_report_invalid_uuid(client):
    """Test activity report with invalid UUID format."""
    response = client.get("/reports/activities/invalid-uuid.xlsx")
    assert response.status_code == 422


# ============================================================================
# Tests: get_activity_statistics
# ============================================================================

def test_get_activity_statistics_success(client):
    """Test get_activity_statistics returns correct structure."""
    async def override_get_db():
        db = AsyncMock()
        
        # Create async mock results
        mock_assignment_result = MagicMock()
        mock_assignment_result.all = MagicMock(return_value=[
            (AssignmentStatus.ASSIGNED, 5),
            (AssignmentStatus.IN_PROGRESS, 3),
            (AssignmentStatus.UNDER_REVIEW, 2),
            (AssignmentStatus.VERIFIED, 4),
            (AssignmentStatus.NEEDS_CHANGES, 1),
        ])
        
        mock_total_result = MagicMock()
        mock_total_result.scalar = MagicMock(return_value=20)
        
        mock_cancelled_result = MagicMock()
        mock_cancelled_result.scalar = MagicMock(return_value=1)
        
        # Set up mock to return different results for each execute call
        results = [mock_assignment_result, mock_total_result, mock_cancelled_result]
        call_count = [0]
        
        async def mock_execute_func(query):
            result = results[call_count[0]]
            call_count[0] += 1
            return result
        
        db.execute = mock_execute_func
        return db
    
    app.dependency_overrides[get_db] = override_get_db
    
    try:
        test_client = TestClient(app)
        response = test_client.get("/reports/activity-statistics")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["total_activities"] == 20
        assert data["data"]["assigned"] == 5
        assert data["data"]["in_progress"] == 3
        assert data["data"]["under_review"] == 2
        assert data["data"]["verified"] == 4
        assert data["data"]["needs_changes"] == 1
        assert data["data"]["cancelled"] == 1
    finally:
        app.dependency_overrides.clear()


def test_get_activity_statistics_empty(client):
    """Test get_activity_statistics with no assignments."""
    async def override_get_db():
        db = AsyncMock()
        
        mock_assignment_result = MagicMock()
        mock_assignment_result.all = MagicMock(return_value=[])
        
        mock_total_result = MagicMock()
        mock_total_result.scalar = MagicMock(return_value=0)
        
        mock_cancelled_result = MagicMock()
        mock_cancelled_result.scalar = MagicMock(return_value=0)
        
        results = [mock_assignment_result, mock_total_result, mock_cancelled_result]
        call_count = [0]
        
        async def mock_execute_func(query):
            result = results[call_count[0]]
            call_count[0] += 1
            return result
        
        db.execute = mock_execute_func
        return db
    
    app.dependency_overrides[get_db] = override_get_db
    
    try:
        test_client = TestClient(app)
        response = test_client.get("/reports/activity-statistics")
        
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["total_activities"] == 0
        assert data["data"]["assigned"] == 0
    finally:
        app.dependency_overrides.clear()


# ============================================================================
# The report figures are tested in integration/test_statistics_reports.py
# ============================================================================

def test_get_attendance_report_with_date_filters(client):
    """Test get_attendance_report with date filters."""
    from_date = "2026-01-01"
    to_date = "2026-01-31"
    
    async def override_get_db():
        db = AsyncMock()
        mock_result = MagicMock()
        mock_scalars = MagicMock()
        mock_scalars.all = MagicMock(return_value=[])
        mock_result.scalars = MagicMock(return_value=mock_scalars)
        
        async def mock_execute_func(query):
            return mock_result
        
        db.execute = mock_execute_func
        return db
    
    app.dependency_overrides[get_db] = override_get_db
    
    try:
        test_client = TestClient(app)
        response = test_client.get(f"/reports/attendance?from={from_date}&to={to_date}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
    finally:
        app.dependency_overrides.clear()


# ============================================================================
# Tests: get_presence_report
# ============================================================================

def test_get_presence_report_requires_event_id(client):
    """Test get_presence_report requires event_id parameter."""
    response = client.get("/reports/presence")
    assert response.status_code == 422


# ============================================================================
# Tests: export_report
# ============================================================================

def test_export_report_invalid_format(client):
    """Test export_report with invalid format."""
    response = client.get("/reports/export?report=ATTENDANCE&format=INVALID")
    assert response.status_code == 422


def test_export_report_invalid_report_type(client):
    """Test export_report with invalid report type."""
    response = client.get("/reports/export?report=INVALID&format=CSV")
    assert response.status_code == 422


def test_export_report_attendance_csv_success(client):
    """Test export_report attendance as CSV."""
    event_id = uuid4()
    
    async def override_get_db():
        db = AsyncMock()
        
        from types import SimpleNamespace
        mock_session = SimpleNamespace(
            id=event_id,
            title="Test Session",
            date="2026-01-15"
        )
        
        mock_user = SimpleNamespace(
            full_name="John Doe",
            id=uuid4()
        )
        
        mock_attendance = SimpleNamespace(
            member_id=uuid4(),
            session_id=event_id,
            check_in_time=datetime.now(timezone.utc),
            check_out_time=datetime.now(timezone.utc) + timedelta(hours=2),
            attendance_duration_minutes=120,
            gps_accuracy_meters=10.5,
            final_status=SimpleNamespace(value="COMPLETED"),
            checked_out=True
        )
        
        results = []
        
        # First call: session query
        session_result = MagicMock()
        session_result.scalar_one_or_none = MagicMock(return_value=mock_session)
        results.append(session_result)
        
        # Second call: attendance records query
        attendance_result = MagicMock()
        attendance_result.all = MagicMock(return_value=[(mock_attendance, mock_user)])
        results.append(attendance_result)
        
        call_count = [0]
        
        async def mock_execute_func(query):
            result = results[call_count[0]]
            call_count[0] += 1
            return result
        
        db.execute = mock_execute_func
        return db
    
    app.dependency_overrides[get_db] = override_get_db
    
    try:
        test_client = TestClient(app)
        response = test_client.get(f"/reports/export?report=ATTENDANCE&format=CSV&event_id={event_id}")
        
        assert response.status_code == 200
        # CSV can have charset in content-type
        assert "text/csv" in response.headers["content-type"]
        assert "attachment" in response.headers.get("content-disposition", "")
    finally:
        app.dependency_overrides.clear()


def test_export_report_attendance_xlsx_success(client):
    """Test export_report attendance as XLSX."""
    event_id = uuid4()
    
    with patch.object(reports_service, 'generate_attendance_excel_without_owner_check', new_callable=AsyncMock) as mock_generate:
        mock_excel = BytesIO(b"fake excel data")
        mock_generate.return_value = mock_excel
        
        test_client = TestClient(app)
        response = test_client.get(f"/reports/export?report=ATTENDANCE&format=XLSX&event_id={event_id}")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def test_export_report_attendance_requires_event_id(client):
    """Test export_report attendance requires event_id."""
    response = client.get("/reports/export?report=ATTENDANCE&format=CSV")
    assert response.status_code == 422


def test_export_report_requires_report_param(client):
    """Test export_report requires report parameter."""
    response = client.get("/reports/export?format=CSV")
    assert response.status_code == 422


def test_export_report_requires_format_param(client):
    """Test export_report requires format parameter."""
    response = client.get("/reports/export?report=ATTENDANCE")
    assert response.status_code == 422
