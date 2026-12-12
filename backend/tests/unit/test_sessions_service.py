"""Comprehensive unit tests for sessions_service.py - Tests all service functions."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException, status

from app.services import sessions_service
from app.models.session import Session, SessionStatus, BoundaryType
from app.models.user import User, UserRole
from app.models.attendance import AttendanceRecord


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def test_geojson():
    """Valid GeoJSON boundary."""
    return {
        "type": "Polygon",
        "coordinates": [[
            [78.486571, 17.385144],
            [78.486771, 17.385144],
            [78.486771, 17.384944],
            [78.486571, 17.384944],
            [78.486571, 17.385144],
        ]],
    }


@pytest.fixture
def test_captured_points():
    """Valid captured GPS points."""
    return [
        {"latitude": 17.385144, "longitude": 78.486571},
        {"latitude": 17.385144, "longitude": 78.486771},
        {"latitude": 17.384944, "longitude": 78.486771},
    ]


@pytest.fixture
def test_invalid_boundary_type():
    """Invalid boundary type value."""
    return "INVALID_TYPE"


@pytest.fixture
def test_admin_user():
    """Create a mock admin user."""
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.full_name = "Admin User"
    user.role = UserRole.ADMIN
    return user


@pytest.fixture
def test_member_user():
    """Create a mock member user."""
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.full_name = "Member User"
    user.role = UserRole.MEMBER
    return user


@pytest.fixture
def test_session_id():
    """Generate a test session ID."""
    return uuid4()


# ============================================================================
# COMPUTE_SESSION_STATUS Tests
# ============================================================================

@pytest.mark.asyncio
async def test_compute_session_status_scheduled():
    """Test: Status is SCHEDULED when current time is before start_time."""
    session = MagicMock(spec=Session)
    future_time = datetime.now(timezone.utc) + timedelta(hours=2)
    end_time = future_time + timedelta(hours=2)
    session.start_time = future_time
    session.end_time = end_time
    session.status = SessionStatus.SCHEDULED
    
    with patch('app.services.sessions_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = datetime.now(timezone.utc)
        
        result = sessions_service.compute_session_status(session)
        
        assert result == SessionStatus.SCHEDULED


@pytest.mark.asyncio
async def test_compute_session_status_open():
    """Test: Status is OPEN when current time is between start and end."""
    session = MagicMock(spec=Session)
    now = datetime.now(timezone.utc)
    session.start_time = now - timedelta(hours=1)
    session.end_time = now + timedelta(hours=1)
    session.status = SessionStatus.SCHEDULED
    
    with patch('app.services.sessions_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = now
        
        result = sessions_service.compute_session_status(session)
        
        assert result == SessionStatus.OPEN


@pytest.mark.asyncio
async def test_compute_session_status_closed():
    """Test: Status is CLOSED when current time is after end_time."""
    session = MagicMock(spec=Session)
    past_time = datetime.now(timezone.utc) - timedelta(hours=2)
    session.start_time = past_time - timedelta(hours=1)
    session.end_time = past_time
    session.status = SessionStatus.SCHEDULED
    
    with patch('app.services.sessions_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = datetime.now(timezone.utc)
        
        result = sessions_service.compute_session_status(session)
        
        assert result == SessionStatus.CLOSED


@pytest.mark.asyncio
async def test_compute_session_status_manually_closed_respected():
    """Test: Manually closed status is respected and not overridden."""
    session = MagicMock(spec=Session)
    future_time = datetime.now(timezone.utc) + timedelta(hours=2)
    session.start_time = future_time
    session.end_time = future_time + timedelta(hours=2)
    session.status = SessionStatus.CLOSED  # Manually closed
    
    result = sessions_service.compute_session_status(session)
    
    # Even though it's scheduled in the future, it should stay CLOSED
    assert result == SessionStatus.CLOSED


@pytest.mark.asyncio
@patch('app.services.sessions_service.datetime')
async def test_compute_session_status_naive_datetime(mock_datetime):
    """Test: Handles naive datetime objects (SQLite compatibility) by normalizing to UTC."""
    session = MagicMock(spec=Session)
    # Simulate SQLite behavior: store naive datetimes
    now_utc = datetime.now(timezone.utc)
    session.start_time = (now_utc - timedelta(hours=1)).replace(tzinfo=None)  # Naive
    session.end_time = (now_utc + timedelta(hours=1)).replace(tzinfo=None)    # Naive
    session.status = SessionStatus.SCHEDULED
    
    # Make datetime.now(timezone.utc) return our test time
    mock_datetime.now.return_value = now_utc
    mock_datetime.timezone.utc = timezone.utc
    
    result = sessions_service.compute_session_status(session)
    
    # Function normalizes naive times to UTC, then compares with now_utc
    # Since now_utc is between start and end, result should be OPEN
    assert result == SessionStatus.OPEN


# ============================================================================
# CREATE_SESSION Tests
# ============================================================================

@pytest.mark.asyncio
async def test_create_session_with_geojson_success(test_db, test_admin_user, test_geojson):
    """Test: Session created successfully with GeoJSON boundary."""
    from app.schemas.session import SessionCreate
    
    session_data = SessionCreate(
        title="Test Session",
        purpose="For testing",
        date=datetime.now().date(),
        start_time=datetime.now(timezone.utc),
        end_time=datetime.now(timezone.utc) + timedelta(hours=3),
        grace_period_minutes=10,
        boundary_type="GEOJSON",
        boundary=test_geojson,
        gps_update_interval=15,
        outside_grace_period=15,
        auto_timeout_minutes=30
    )
    
    with patch('app.services.sessions_service.boundary_service.validate_geojson'), \
         patch('app.services.audit_log_service.record_event', new_callable=AsyncMock) as mock_audit:
        
        test_db.add = MagicMock()
        test_db.flush = AsyncMock()
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.create_session(session_data, test_admin_user.id, test_db)
        
        assert result is not None
        assert result.title == "Test Session"
        assert result.boundary_type == "GEOJSON"
        assert result.geojson == test_geojson
        assert result.status == SessionStatus.SCHEDULED
        assert result.created_by == test_admin_user.id
        assert test_db.add.called
        assert test_db.commit.called


@pytest.mark.asyncio
async def test_create_session_with_captured_points_success(test_db, test_admin_user, test_captured_points):
    """Test: Session created successfully with CAPTURED_POINTS boundary."""
    from app.schemas.session import SessionCreate
    
    session_data = SessionCreate(
        title="Captured Points Session",
        purpose="GPS captured boundary",
        date=datetime.now().date(),
        start_time=datetime.now(timezone.utc),
        end_time=datetime.now(timezone.utc) + timedelta(hours=3),
        grace_period_minutes=10,
        boundary_type="CAPTURED_POINTS",
        boundary=test_captured_points,
        gps_update_interval=15,
        outside_grace_period=15,
        auto_timeout_minutes=30
    )
    
    converted_geojson = {
        "type": "Polygon",
        "coordinates": [[
            [78.486571, 17.385144],
            [78.486771, 17.385144],
            [78.486771, 17.384944],
            [78.486571, 17.385144],
        ]]
    }
    
    with patch('app.services.sessions_service.boundary_service.validate_captured_points'), \
         patch('app.services.sessions_service.boundary_service.convert_captured_points_to_geojson', return_value=converted_geojson), \
         patch('app.services.audit_log_service.record_event', new_callable=AsyncMock):
        
        test_db.add = MagicMock()
        test_db.flush = AsyncMock()
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.create_session(session_data, test_admin_user.id, test_db)
        
        assert result is not None
        assert result.boundary_type == "CAPTURED_POINTS"
        assert result.captured_points == test_captured_points
        assert result.geojson == converted_geojson


@pytest.mark.asyncio
async def test_create_session_invalid_boundary_type(test_db, test_admin_user, test_geojson):
    """Test: 422 when boundary_type is invalid."""
    from app.schemas.session import SessionCreate
    
    # This would normally be caught at schema validation, but we test the service too
    session_data = MagicMock(spec=SessionCreate)
    session_data.title = "Bad Session"
    session_data.boundary_type = "INVALID_TYPE"
    session_data.boundary = test_geojson
    
    with pytest.raises(HTTPException) as exc_info:
        await sessions_service.create_session(session_data, test_admin_user.id, test_db)
    
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "INVALID_BOUNDARY_TYPE"


@pytest.mark.asyncio
async def test_create_session_geojson_validation_fails(test_db, test_admin_user, test_geojson):
    """Test: 422 when GeoJSON validation fails."""
    from app.schemas.session import SessionCreate
    
    session_data = SessionCreate(
        title="Bad GeoJSON Session",
        purpose="Invalid boundary",
        date=datetime.now().date(),
        start_time=datetime.now(timezone.utc),
        end_time=datetime.now(timezone.utc) + timedelta(hours=3),
        grace_period_minutes=10,
        boundary_type="GEOJSON",
        boundary=test_geojson,
        gps_update_interval=15,
        outside_grace_period=15,
        auto_timeout_minutes=30
    )
    
    with patch('app.services.sessions_service.boundary_service.validate_geojson') as mock_validate:
        mock_validate.side_effect = HTTPException(
            status_code=422,
            detail={"code": "INVALID_BOUNDARY", "message": "Invalid GeoJSON"}
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await sessions_service.create_session(session_data, test_admin_user.id, test_db)
        
        assert exc_info.value.status_code == 422


@pytest.mark.asyncio
async def test_create_session_audit_logging_called(test_db, test_admin_user, test_geojson):
    """Test: Audit logging is called when session is created."""
    from app.schemas.session import SessionCreate
    
    session_data = SessionCreate(
        title="Audit Test Session",
        purpose="Test audit logging",
        date=datetime.now().date(),
        start_time=datetime.now(timezone.utc),
        end_time=datetime.now(timezone.utc) + timedelta(hours=3),
        grace_period_minutes=10,
        boundary_type="GEOJSON",
        boundary=test_geojson,
        gps_update_interval=15,
        outside_grace_period=15,
        auto_timeout_minutes=30
    )
    
    with patch('app.services.sessions_service.boundary_service.validate_geojson'), \
         patch('app.services.audit_log_service.record_event', new_callable=AsyncMock) as mock_audit:
        
        test_db.add = MagicMock()
        test_db.flush = AsyncMock()
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.create_session(session_data, test_admin_user.id, test_db)
        
        # Verify audit logging was called
        assert mock_audit.called


# ============================================================================
# GET_SESSIONS Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_sessions_admin_sees_all_own(test_db, test_admin_user):
    """Test: Admin sees only their own sessions."""
    session1 = MagicMock(spec=Session)
    session1.id = uuid4()
    session1.created_by = test_admin_user.id
    session1.status = SessionStatus.SCHEDULED
    session1.start_time = datetime.now(timezone.utc) + timedelta(hours=1)
    session1.end_time = datetime.now(timezone.utc) + timedelta(hours=2)
    
    session2 = MagicMock(spec=Session)
    session2.id = uuid4()
    session2.created_by = uuid4()  # Different admin
    session2.status = SessionStatus.SCHEDULED
    session2.start_time = datetime.now(timezone.utc) + timedelta(hours=1)
    session2.end_time = datetime.now(timezone.utc) + timedelta(hours=2)
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status', side_effect=lambda s: s.status):
        
        query_result = MagicMock()
        query_result.scalars.return_value.all.return_value = [session1]  # Only their own
        mock_execute.return_value = query_result
        
        test_db.commit = AsyncMock()
        
        result = await sessions_service.get_sessions(test_admin_user, test_db)
        
        assert len(result) == 1
        assert result[0].id == session1.id


@pytest.mark.asyncio
async def test_get_sessions_member_sees_only_open(test_db, test_member_user):
    """Test: Member sees only OPEN sessions."""
    open_session = MagicMock(spec=Session)
    open_session.id = uuid4()
    open_session.status = SessionStatus.OPEN
    open_session.start_time = datetime.now(timezone.utc) - timedelta(hours=1)
    open_session.end_time = datetime.now(timezone.utc) + timedelta(hours=1)
    
    scheduled_session = MagicMock(spec=Session)
    scheduled_session.id = uuid4()
    scheduled_session.status = SessionStatus.SCHEDULED
    scheduled_session.start_time = datetime.now(timezone.utc) + timedelta(hours=1)
    scheduled_session.end_time = datetime.now(timezone.utc) + timedelta(hours=2)
    
    closed_session = MagicMock(spec=Session)
    closed_session.id = uuid4()
    closed_session.status = SessionStatus.CLOSED
    closed_session.start_time = datetime.now(timezone.utc) - timedelta(hours=2)
    closed_session.end_time = datetime.now(timezone.utc) - timedelta(hours=1)
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status') as mock_compute:
        
        query_result = MagicMock()
        query_result.scalars.return_value.all.return_value = [open_session, scheduled_session, closed_session]
        mock_execute.return_value = query_result
        
        # Return the status from the session
        def compute_status(session):
            return session.status
        
        mock_compute.side_effect = compute_status
        test_db.commit = AsyncMock()
        test_db.add = MagicMock()
        
        result = await sessions_service.get_sessions(test_member_user, test_db)
        
        # Members should only see OPEN sessions
        assert len(result) == 1
        assert result[0].id == open_session.id


@pytest.mark.asyncio
async def test_get_sessions_status_update(test_db, test_admin_user):
    """Test: Session status is updated when computed status differs."""
    session = MagicMock(spec=Session)
    session.id = uuid4()
    session.created_by = test_admin_user.id
    session.status = SessionStatus.SCHEDULED
    session.start_time = datetime.now(timezone.utc) - timedelta(hours=1)
    session.end_time = datetime.now(timezone.utc) + timedelta(hours=1)
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status', return_value=SessionStatus.OPEN):
        
        query_result = MagicMock()
        query_result.scalars.return_value.all.return_value = [session]
        mock_execute.return_value = query_result
        
        test_db.add = MagicMock()
        test_db.commit = AsyncMock()
        
        result = await sessions_service.get_sessions(test_admin_user, test_db)
        
        # Status should be updated
        assert result[0].status == SessionStatus.OPEN
        assert test_db.add.called


# ============================================================================
# GET_SESSION Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_session_success(test_db, test_admin_user, test_session_id):
    """Test: Session retrieved with attendance records and correct status."""
    session = MagicMock(spec=Session)
    session.id = test_session_id
    session.created_by = test_admin_user.id
    session.status = SessionStatus.SCHEDULED
    session.start_time = datetime.now(timezone.utc)
    session.end_time = datetime.now(timezone.utc) + timedelta(hours=2)
    session.attendance_records = []
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status', return_value=SessionStatus.SCHEDULED):
        
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = session
        mock_execute.return_value = query_result
        
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.get_session(test_session_id, test_admin_user, test_db)
        
        assert result.id == test_session_id
        assert result.status == SessionStatus.SCHEDULED


@pytest.mark.asyncio
async def test_get_session_not_found(test_db, test_admin_user, test_session_id):
    """Test: 404 when session doesn't exist."""
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute:
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = None
        mock_execute.return_value = query_result
        
        with pytest.raises(HTTPException) as exc_info:
            await sessions_service.get_session(test_session_id, test_admin_user, test_db)
        
        assert exc_info.value.status_code == 404
        assert exc_info.value.detail["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_get_session_by_another_admin(test_db, test_admin_user, test_session_id):
    """Test: an admin can open a session another admin created."""
    session = MagicMock(spec=Session)
    session.id = test_session_id
    session.created_by = uuid4()  # Different admin
    session.status = SessionStatus.SCHEDULED
    session.attendance_records = []
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status', return_value=SessionStatus.SCHEDULED):
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = session
        mock_execute.return_value = query_result
        
        result = await sessions_service.get_session(test_session_id, test_admin_user, test_db)
    
    assert result is session


@pytest.mark.asyncio
async def test_get_session_member_access(test_db, test_member_user, test_session_id):
    """Test: Member can access session (no ownership check for members)."""
    session = MagicMock(spec=Session)
    session.id = test_session_id
    session.created_by = uuid4()  # Someone else
    session.status = SessionStatus.SCHEDULED
    session.attendance_records = []
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status', return_value=SessionStatus.SCHEDULED):
        
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = session
        mock_execute.return_value = query_result
        
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.get_session(test_session_id, test_member_user, test_db)
        
        assert result.id == test_session_id


@pytest.mark.asyncio
async def test_get_session_status_computation(test_db, test_admin_user, test_session_id):
    """Test: Session status is computed and updated correctly."""
    session = MagicMock(spec=Session)
    session.id = test_session_id
    session.created_by = test_admin_user.id
    session.status = SessionStatus.SCHEDULED
    session.start_time = datetime.now(timezone.utc) - timedelta(hours=1)
    session.end_time = datetime.now(timezone.utc) + timedelta(hours=1)
    session.attendance_records = []
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status', return_value=SessionStatus.OPEN):
        
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = session
        mock_execute.return_value = query_result
        
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.get_session(test_session_id, test_admin_user, test_db)
        
        # Status should be updated to OPEN
        assert result.status == SessionStatus.OPEN


# ============================================================================
# CLOSE_SESSION Tests
# ============================================================================

@pytest.mark.asyncio
async def test_close_session_success(test_db, test_admin_user, test_session_id):
    """Test: Session closed successfully with audit logging."""
    session = MagicMock(spec=Session)
    session.id = test_session_id
    session.created_by = test_admin_user.id
    session.title = "Test Session"
    session.status = SessionStatus.OPEN
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.audit_log_service.record_event', new_callable=AsyncMock) as mock_audit:
        
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = session
        mock_execute.return_value = query_result
        
        test_db.flush = AsyncMock()
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.close_session(test_session_id, test_admin_user.id, test_db)
        
        assert result.status == SessionStatus.CLOSED
        assert mock_audit.called


@pytest.mark.asyncio
async def test_close_session_not_found(test_db, test_admin_user, test_session_id):
    """Test: 404 when session doesn't exist."""
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute:
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = None
        mock_execute.return_value = query_result
        
        with pytest.raises(HTTPException) as exc_info:
            await sessions_service.close_session(test_session_id, test_admin_user.id, test_db)
        
        assert exc_info.value.status_code == 404
        assert exc_info.value.detail["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_close_session_unauthorized(test_db, test_admin_user, test_session_id):
    """Test: 404 when admin doesn't own the session."""
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute:
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = None  # Session not found for this admin
        mock_execute.return_value = query_result
        
        with pytest.raises(HTTPException) as exc_info:
            await sessions_service.close_session(test_session_id, test_admin_user.id, test_db)
        
        assert exc_info.value.status_code == 404
        assert exc_info.value.detail["code"] == "NOT_FOUND"

@pytest.mark.asyncio
async def test_close_session_already_closed(test_db, test_admin_user, test_session_id):
    """Test: 409 when trying to close already closed session."""
    session = MagicMock(spec=Session)
    session.id = test_session_id
    session.created_by = test_admin_user.id
    session.title = "Test Session"
    session.status = SessionStatus.CLOSED
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('sqlalchemy.ext.asyncio.AsyncSession.refresh', new_callable=AsyncMock):
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = session
        mock_execute.return_value = query_result
        
        with pytest.raises(HTTPException) as exc_info:
            await sessions_service.close_session(test_session_id, test_admin_user.id, test_db)
        
        assert exc_info.value.status_code == 409
        assert exc_info.value.detail["code"] == "ALREADY_CLOSED"


@pytest.mark.asyncio
async def test_close_session_audit_logging_records_previous_status(test_db, test_admin_user, test_session_id):
    """Test: Audit logging records previous status in close_session."""
    session = MagicMock(spec=Session)
    session.id = test_session_id
    session.created_by = test_admin_user.id
    session.title = "Test Session"
    session.status = SessionStatus.OPEN
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.audit_log_service.record_event', new_callable=AsyncMock) as mock_audit:
        
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = session
        mock_execute.return_value = query_result
        
        test_db.flush = AsyncMock()
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.close_session(test_session_id, test_admin_user.id, test_db)
        
        # Verify audit was called with previous_values
        mock_audit.assert_called_once()
        call_kwargs = mock_audit.call_args[1]
        assert 'previous_values' in call_kwargs
        assert call_kwargs['previous_values']['status'] == SessionStatus.OPEN.value


# ============================================================================
# Additional Integration-like Tests
# ============================================================================

@pytest.mark.asyncio
async def test_compute_session_status_at_exact_start_time():
    """Test: Session is OPEN at exact start_time."""
    session = MagicMock(spec=Session)
    now = datetime.now(timezone.utc)
    session.start_time = now
    session.end_time = now + timedelta(hours=1)
    session.status = SessionStatus.SCHEDULED
    
    with patch('app.services.sessions_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = now
        
        result = sessions_service.compute_session_status(session)
        
        assert result == SessionStatus.OPEN


@pytest.mark.asyncio
async def test_compute_session_status_at_exact_end_time():
    """Test: Session is CLOSED at exact end_time."""
    session = MagicMock(spec=Session)
    now = datetime.now(timezone.utc)
    session.start_time = now - timedelta(hours=1)
    session.end_time = now
    session.status = SessionStatus.SCHEDULED
    
    with patch('app.services.sessions_service.datetime') as mock_datetime:
        mock_datetime.now.return_value = now
        
        result = sessions_service.compute_session_status(session)
        
        assert result == SessionStatus.CLOSED


@pytest.mark.asyncio
async def test_get_sessions_admin_multiple_sessions(test_db, test_admin_user):
    """Test: Admin retrieves multiple sessions ordered by created_at desc."""
    session1 = MagicMock(spec=Session)
    session1.id = uuid4()
    session1.created_by = test_admin_user.id
    session1.status = SessionStatus.OPEN
    session1.start_time = datetime.now(timezone.utc)
    session1.end_time = datetime.now(timezone.utc) + timedelta(hours=1)
    
    session2 = MagicMock(spec=Session)
    session2.id = uuid4()
    session2.created_by = test_admin_user.id
    session2.status = SessionStatus.SCHEDULED
    session2.start_time = datetime.now(timezone.utc) + timedelta(hours=2)
    session2.end_time = datetime.now(timezone.utc) + timedelta(hours=3)
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status', side_effect=lambda s: s.status):
        
        query_result = MagicMock()
        query_result.scalars.return_value.all.return_value = [session1, session2]
        mock_execute.return_value = query_result
        
        test_db.commit = AsyncMock()
        
        result = await sessions_service.get_sessions(test_admin_user, test_db)
        
        assert len(result) == 2
        assert result[0].id == session1.id
        assert result[1].id == session2.id


@pytest.mark.asyncio
async def test_get_session_with_attendance_records_eager_loaded(test_db, test_admin_user, test_session_id):
    """Test: Attendance records are eagerly loaded with get_session."""
    attendance1 = MagicMock(spec=AttendanceRecord)
    attendance2 = MagicMock(spec=AttendanceRecord)
    
    session = MagicMock(spec=Session)
    session.id = test_session_id
    session.created_by = test_admin_user.id
    session.status = SessionStatus.OPEN
    session.attendance_records = [attendance1, attendance2]
    
    with patch('sqlalchemy.ext.asyncio.AsyncSession.execute') as mock_execute, \
         patch('app.services.sessions_service.compute_session_status', return_value=SessionStatus.OPEN):
        
        query_result = MagicMock()
        query_result.scalar_one_or_none.return_value = session
        mock_execute.return_value = query_result
        
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        result = await sessions_service.get_session(test_session_id, test_admin_user, test_db)
        
        assert len(result.attendance_records) == 2
        assert result.attendance_records[0] == attendance1
        assert result.attendance_records[1] == attendance2


@pytest.mark.asyncio
async def test_create_session_audit_logging_exception_handled(test_db, test_admin_user, test_geojson):
    """Test: Audit logging exception doesn't prevent session creation."""
    from app.schemas.session import SessionCreate
    
    session_data = SessionCreate(
        title="Session Despite Audit Fail",
        purpose="Audit logging will fail",
        date=datetime.now().date(),
        start_time=datetime.now(timezone.utc),
        end_time=datetime.now(timezone.utc) + timedelta(hours=3),
        grace_period_minutes=10,
        boundary_type="GEOJSON",
        boundary=test_geojson,
        gps_update_interval=15,
        outside_grace_period=15,
        auto_timeout_minutes=30
    )
    
    with patch('app.services.sessions_service.boundary_service.validate_geojson'), \
         patch('app.services.audit_log_service.record_event', new_callable=AsyncMock) as mock_audit:
        
        # Make audit logging fail
        mock_audit.side_effect = Exception("Audit service error")
        
        test_db.add = MagicMock()
        test_db.flush = AsyncMock()
        test_db.commit = AsyncMock()
        test_db.refresh = AsyncMock()
        
        # Should not raise, session should still be created
        result = await sessions_service.create_session(session_data, test_admin_user.id, test_db)
        
        assert result is not None
        assert result.title == "Session Despite Audit Fail"



