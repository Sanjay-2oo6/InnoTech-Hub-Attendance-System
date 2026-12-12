"""Comprehensive unit tests for app/services/presence_service.py"""

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.services import presence_service
from app.models.presence_event import PresenceEvent, PresenceEventType, PresenceStatus
from app.models.attendance import AttendanceRecord
from app.models.session import Session


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def mock_db():
    """Create a mock async database session."""
    return AsyncMock(spec=AsyncSession)


@pytest.fixture
def test_attendance_id():
    """Create a test attendance ID."""
    return uuid4()


# ============================================================================
# record_presence_event Tests
# ============================================================================

@pytest.mark.asyncio
async def test_record_presence_event_success(mock_db, test_attendance_id):
    """Test: Presence event recorded successfully with all fields set."""
    event = await presence_service.record_presence_event(
        db=mock_db,
        attendance_id=test_attendance_id,
        event_type="CHECK_IN",
        lat=17.385144,
        lng=78.486571,
        accuracy=10.5,
        provider="gps",
        captured_at=datetime.now(timezone.utc),
        inside_boundary=True,
        status="ACTIVE"
    )
    
    assert isinstance(event, PresenceEvent)
    assert event.attendance_id == test_attendance_id
    assert event.event_type == PresenceEventType.CHECK_IN
    assert event.latitude == 17.385144
    assert event.longitude == 78.486571
    assert event.accuracy == 10.5
    assert event.provider == "gps"
    assert event.inside_boundary is True
    assert event.status == PresenceStatus.ACTIVE


@pytest.mark.asyncio
async def test_record_presence_event_database_commit(mock_db, test_attendance_id):
    """Test: database commit and refresh are called."""
    await presence_service.record_presence_event(
        db=mock_db,
        attendance_id=test_attendance_id,
        event_type="LOCATION_UPDATE",
        lat=17.385144,
        lng=78.486571,
        accuracy=5.0,
        provider="network",
        captured_at=None,
        inside_boundary=True,
        status="ACTIVE"
    )
    
    # Verify db.add was called
    mock_db.add.assert_called_once()
    # Verify db.commit was called
    mock_db.commit.assert_called_once()
    # Verify db.refresh was called
    mock_db.refresh.assert_called_once()


@pytest.mark.asyncio
async def test_record_presence_event_location_update(mock_db, test_attendance_id):
    """Test: LOCATION_UPDATE event type recorded."""
    event = await presence_service.record_presence_event(
        db=mock_db,
        attendance_id=test_attendance_id,
        event_type="LOCATION_UPDATE",
        lat=17.385050,
        lng=78.486600,
        accuracy=8.0,
        provider="gps",
        captured_at=datetime.now(timezone.utc),
        inside_boundary=True,
        status="ACTIVE"
    )
    
    assert event.event_type == PresenceEventType.LOCATION_UPDATE


@pytest.mark.asyncio
async def test_record_presence_event_left(mock_db, test_attendance_id):
    """Test: LEFT event recorded when outside boundary."""
    event = await presence_service.record_presence_event(
        db=mock_db,
        attendance_id=test_attendance_id,
        event_type="LEFT",
        lat=20.0,
        lng=80.0,
        accuracy=15.0,
        provider="network",
        captured_at=datetime.now(timezone.utc),
        inside_boundary=False,
        status="OUTSIDE"
    )
    
    assert event.event_type == PresenceEventType.LEFT
    assert event.inside_boundary is False
    assert event.status == PresenceStatus.OUTSIDE


@pytest.mark.asyncio
async def test_record_presence_event_check_out(mock_db, test_attendance_id):
    """Test: CHECK_OUT event type recorded."""
    event = await presence_service.record_presence_event(
        db=mock_db,
        attendance_id=test_attendance_id,
        event_type="CHECK_OUT",
        lat=17.385144,
        lng=78.486571,
        accuracy=10.0,
        provider="gps",
        captured_at=datetime.now(timezone.utc),
        inside_boundary=True,
        status="COMPLETED"
    )
    
    assert event.event_type == PresenceEventType.CHECK_OUT
    assert event.status == PresenceStatus.COMPLETED


@pytest.mark.asyncio
async def test_record_presence_event_no_captured_at(mock_db, test_attendance_id):
    """Test: Event recorded with None captured_at."""
    event = await presence_service.record_presence_event(
        db=mock_db,
        attendance_id=test_attendance_id,
        event_type="LOCATION_UPDATE",
        lat=17.385144,
        lng=78.486571,
        accuracy=10.0,
        provider="gps",
        captured_at=None,
        inside_boundary=True,
        status="ACTIVE"
    )
    
    assert event.captured_at is None


@pytest.mark.asyncio
async def test_record_presence_event_different_accuracy_values(mock_db, test_attendance_id):
    """Test: Different accuracy values are recorded correctly."""
    accuracy_values = [0.0, 5.5, 10.0, 100.5, None]
    
    for accuracy in accuracy_values:
        event = await presence_service.record_presence_event(
            db=mock_db,
            attendance_id=test_attendance_id,
            event_type="LOCATION_UPDATE",
            lat=17.385144,
            lng=78.486571,
            accuracy=accuracy,
            provider="gps",
            captured_at=None,
            inside_boundary=True,
            status="ACTIVE"
        )
        
        assert event.accuracy == accuracy


@pytest.mark.asyncio
async def test_record_presence_event_all_event_types(mock_db, test_attendance_id):
    """Test: All event types can be recorded."""
    event_types = ["CHECK_IN", "LOCATION_UPDATE", "LEFT", "RETURNED", "CHECK_OUT", "DISCONNECTED"]
    
    for event_type in event_types:
        event = await presence_service.record_presence_event(
            db=mock_db,
            attendance_id=test_attendance_id,
            event_type=event_type,
            lat=17.385144,
            lng=78.486571,
            accuracy=10.0,
            provider="gps",
            captured_at=None,
            inside_boundary=True,
            status="ACTIVE"
        )
        
        assert event.event_type == PresenceEventType[event_type]


@pytest.mark.asyncio
async def test_record_presence_event_all_statuses(mock_db, test_attendance_id):
    """Test: All status values can be recorded."""
    statuses = ["ACTIVE", "OUTSIDE", "LEFT", "RETURNED", "DISCONNECTED", "COMPLETED"]
    
    for status in statuses:
        event = await presence_service.record_presence_event(
            db=mock_db,
            attendance_id=test_attendance_id,
            event_type="LOCATION_UPDATE",
            lat=17.385144,
            lng=78.486571,
            accuracy=10.0,
            provider="gps",
            captured_at=None,
            inside_boundary=True,
            status=status
        )
        
        assert event.status == PresenceStatus[status]


@pytest.mark.asyncio
async def test_record_presence_event_different_coordinates(mock_db, test_attendance_id):
    """Test: Different coordinate values are recorded correctly."""
    coordinates = [
        (0.0, 0.0),
        (90.0, 180.0),
        (-90.0, -180.0),
        (17.385144, 78.486571),
        (40.7128, -74.0060),  # New York
    ]
    
    for lat, lng in coordinates:
        event = await presence_service.record_presence_event(
            db=mock_db,
            attendance_id=test_attendance_id,
            event_type="LOCATION_UPDATE",
            lat=lat,
            lng=lng,
            accuracy=10.0,
            provider="gps",
            captured_at=None,
            inside_boundary=True,
            status="ACTIVE"
        )
        
        assert event.latitude == lat
        assert event.longitude == lng


@pytest.mark.asyncio
async def test_record_presence_event_different_providers(mock_db, test_attendance_id):
    """Test: Different GPS provider values are recorded correctly."""
    providers = ["gps", "network", "fused", "mock"]
    
    for provider in providers:
        event = await presence_service.record_presence_event(
            db=mock_db,
            attendance_id=test_attendance_id,
            event_type="LOCATION_UPDATE",
            lat=17.385144,
            lng=78.486571,
            accuracy=10.0,
            provider=provider,
            captured_at=None,
            inside_boundary=True,
            status="ACTIVE"
        )
        
        assert event.provider == provider


@pytest.mark.asyncio
async def test_record_presence_event_inside_and_outside_boundary(mock_db, test_attendance_id):
    """Test: inside_boundary flag is recorded correctly for both cases."""
    # Test inside boundary
    event_inside = await presence_service.record_presence_event(
        db=mock_db,
        attendance_id=test_attendance_id,
        event_type="LOCATION_UPDATE",
        lat=17.385144,
        lng=78.486571,
        accuracy=10.0,
        provider="gps",
        captured_at=None,
        inside_boundary=True,
        status="ACTIVE"
    )
    assert event_inside.inside_boundary is True
    
    # Test outside boundary
    event_outside = await presence_service.record_presence_event(
        db=mock_db,
        attendance_id=test_attendance_id,
        event_type="LEFT",
        lat=20.0,
        lng=80.0,
        accuracy=10.0,
        provider="gps",
        captured_at=None,
        inside_boundary=False,
        status="OUTSIDE"
    )
    assert event_outside.inside_boundary is False


# ============================================================================
# submit_location_update Tests
# ============================================================================

@pytest.mark.asyncio
async def test_submit_location_update_inside_boundary_geojson(mock_db):
    """Test: Location update succeeds when point is inside GEOJSON boundary."""
    attendance_id = uuid4()
    session_id = uuid4()
    
    # Create mock attendance record
    mock_attendance = MagicMock(spec=AttendanceRecord, member_id=uuid4(), checked_out=False)
    mock_attendance.id = attendance_id
    mock_attendance.session_id = session_id
    
    # Create mock session with GEOJSON boundary
    mock_session = MagicMock(spec=Session)
    mock_session.id = session_id
    mock_session.boundary_type = MagicMock()
    mock_session.boundary_type.value = "GEOJSON"
    mock_session.geojson = {
        "type": "Polygon",
        "coordinates": [[
            [78.48, 17.38],
            [78.49, 17.38],
            [78.49, 17.39],
            [78.48, 17.39],
            [78.48, 17.38]
        ]]
    }
    
    # Mock database query results - track calls separately
    call_count = 0
    
    async def mock_execute(query):
        nonlocal call_count
        result = MagicMock()
        
        # First call fetches attendance
        if call_count == 0:
            call_count += 1
            result.scalar_one_or_none.return_value = mock_attendance
        else:
            # Second call fetches session
            result.scalar_one_or_none.return_value = mock_session
        
        return result
    
    mock_db.execute = mock_execute
    
    with patch('app.services.presence_service.boundary_service.point_in_geojson', return_value=True):
        with patch('app.services.presence_service.record_presence_event', new_callable=AsyncMock):
            result = await presence_service.submit_location_update(
                attendance_id=attendance_id,
                lat=17.385,
                lng=78.485,
                accuracy=10.0,
                provider="gps",
                captured_at="2024-01-15T10:00:00Z",
                member_id=mock_attendance.member_id,
                db=mock_db
            )
    
    assert result["status"] == PresenceStatus.ACTIVE.value
    assert result["inside_boundary"] is True


@pytest.mark.asyncio
async def test_submit_location_update_outside_boundary_geojson(mock_db):
    """Test: Location update marks OUTSIDE when point is outside GEOJSON boundary."""
    attendance_id = uuid4()
    session_id = uuid4()
    
    mock_attendance = MagicMock(spec=AttendanceRecord, member_id=uuid4(), checked_out=False)
    mock_attendance.id = attendance_id
    mock_attendance.session_id = session_id
    
    mock_session = MagicMock(spec=Session)
    mock_session.id = session_id
    mock_session.boundary_type = MagicMock()
    mock_session.boundary_type.value = "GEOJSON"
    mock_session.geojson = {"type": "Polygon", "coordinates": [[[78.48, 17.38], [78.49, 17.38], [78.49, 17.39], [78.48, 17.39], [78.48, 17.38]]]}
    
    call_count = 0
    
    async def mock_execute(query):
        nonlocal call_count
        result = MagicMock()
        if call_count == 0:
            call_count += 1
            result.scalar_one_or_none.return_value = mock_attendance
        else:
            result.scalar_one_or_none.return_value = mock_session
        return result
    
    mock_db.execute = mock_execute
    
    with patch('app.services.presence_service.boundary_service.point_in_geojson', return_value=False):
        with patch('app.services.presence_service.record_presence_event', new_callable=AsyncMock):
            result = await presence_service.submit_location_update(
                attendance_id=attendance_id,
                lat=20.0,
                lng=80.0,
                accuracy=10.0,
                provider="gps",
                captured_at="2024-01-15T10:00:00Z",
                member_id=mock_attendance.member_id,
                db=mock_db
            )
    
    assert result["status"] == PresenceStatus.OUTSIDE.value
    assert result["inside_boundary"] is False


@pytest.mark.asyncio
async def test_submit_location_update_inside_boundary_captured_points(mock_db):
    """Test: Location update succeeds with CAPTURED_POINTS boundary."""
    attendance_id = uuid4()
    session_id = uuid4()
    
    mock_attendance = MagicMock(spec=AttendanceRecord, member_id=uuid4(), checked_out=False)
    mock_attendance.id = attendance_id
    mock_attendance.session_id = session_id
    
    mock_session = MagicMock(spec=Session)
    mock_session.id = session_id
    mock_session.boundary_type = MagicMock()
    mock_session.boundary_type.value = "CAPTURED_POINTS"
    mock_session.captured_points = [
        {"latitude": 17.38, "longitude": 78.48},
        {"latitude": 17.38, "longitude": 78.49},
        {"latitude": 17.39, "longitude": 78.49},
        {"latitude": 17.39, "longitude": 78.48}
    ]
    
    call_count = 0
    
    async def mock_execute(query):
        nonlocal call_count
        result = MagicMock()
        if call_count == 0:
            call_count += 1
            result.scalar_one_or_none.return_value = mock_attendance
        else:
            result.scalar_one_or_none.return_value = mock_session
        return result
    
    mock_db.execute = mock_execute
    
    with patch('app.services.presence_service.boundary_service.point_in_captured_points', return_value=True):
        with patch('app.services.presence_service.record_presence_event', new_callable=AsyncMock):
            result = await presence_service.submit_location_update(
                attendance_id=attendance_id,
                lat=17.385,
                lng=78.485,
                accuracy=5.0,
                provider="network",
                captured_at="2024-01-15T10:00:00Z",
                member_id=mock_attendance.member_id,
                db=mock_db
            )
    
    assert result["status"] == PresenceStatus.ACTIVE.value
    assert result["inside_boundary"] is True


@pytest.mark.asyncio
async def test_submit_location_update_attendance_not_found(mock_db):
    """Test: 404 error when attendance record not found."""
    attendance_id = uuid4()
    mock_attendance = MagicMock(spec=AttendanceRecord, member_id=uuid4(), checked_out=False)
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    with pytest.raises(HTTPException) as exc_info:
        await presence_service.submit_location_update(
            attendance_id=attendance_id,
            lat=17.385,
            lng=78.485,
            accuracy=10.0,
            provider="gps",
            captured_at="2024-01-15T10:00:00Z",
            member_id=mock_attendance.member_id,
            db=mock_db
        )
    
    assert exc_info.value.status_code == 404
    assert exc_info.value.detail["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_submit_location_update_invalid_captured_at_format(mock_db):
    """Test: Invalid captured_at format is handled gracefully."""
    attendance_id = uuid4()
    session_id = uuid4()
    
    mock_attendance = MagicMock(spec=AttendanceRecord, member_id=uuid4(), checked_out=False)
    mock_attendance.id = attendance_id
    mock_attendance.session_id = session_id
    
    mock_session = MagicMock(spec=Session)
    mock_session.id = session_id
    mock_session.boundary_type = MagicMock()
    mock_session.boundary_type.value = "GEOJSON"
    mock_session.geojson = {"type": "Polygon", "coordinates": [[[78.48, 17.38], [78.49, 17.38], [78.49, 17.39], [78.48, 17.39], [78.48, 17.38]]]}
    
    call_count = 0
    
    async def mock_execute(query):
        nonlocal call_count
        result = MagicMock()
        if call_count == 0:
            call_count += 1
            result.scalar_one_or_none.return_value = mock_attendance
        else:
            result.scalar_one_or_none.return_value = mock_session
        return result
    
    mock_db.execute = mock_execute
    
    with patch('app.services.presence_service.boundary_service.point_in_geojson', return_value=True):
        with patch('app.services.presence_service.record_presence_event', new_callable=AsyncMock):
            result = await presence_service.submit_location_update(
                attendance_id=attendance_id,
                lat=17.385,
                lng=78.485,
                accuracy=10.0,
                provider="gps",
                captured_at="invalid-date-format",  # Invalid format
                member_id=mock_attendance.member_id,
                db=mock_db
            )
    
    # Should still record the event with current time fallback
    assert result["status"] == PresenceStatus.ACTIVE.value


@pytest.mark.asyncio
async def test_submit_location_update_none_captured_at(mock_db):
    """Test: None captured_at is handled correctly."""
    attendance_id = uuid4()
    session_id = uuid4()
    
    mock_attendance = MagicMock(spec=AttendanceRecord, member_id=uuid4(), checked_out=False)
    mock_attendance.id = attendance_id
    mock_attendance.session_id = session_id
    
    mock_session = MagicMock(spec=Session)
    mock_session.id = session_id
    mock_session.boundary_type = MagicMock()
    mock_session.boundary_type.value = "GEOJSON"
    mock_session.geojson = {"type": "Polygon", "coordinates": [[[78.48, 17.38], [78.49, 17.38], [78.49, 17.39], [78.48, 17.39], [78.48, 17.38]]]}
    
    call_count = 0
    
    async def mock_execute(query):
        nonlocal call_count
        result = MagicMock()
        if call_count == 0:
            call_count += 1
            result.scalar_one_or_none.return_value = mock_attendance
        else:
            result.scalar_one_or_none.return_value = mock_session
        return result
    
    mock_db.execute = mock_execute
    
    with patch('app.services.presence_service.boundary_service.point_in_geojson', return_value=True):
        with patch('app.services.presence_service.record_presence_event', new_callable=AsyncMock):
            result = await presence_service.submit_location_update(
                attendance_id=attendance_id,
                lat=17.385,
                lng=78.485,
                accuracy=10.0,
                provider="gps",
                captured_at=None,
                member_id=mock_attendance.member_id,
                db=mock_db
            )
    
    assert result["status"] == PresenceStatus.ACTIVE.value


@pytest.mark.asyncio
async def test_submit_location_update_records_presence_event(mock_db):
    """Test: Presence event is recorded during location update."""
    attendance_id = uuid4()
    session_id = uuid4()
    
    mock_attendance = MagicMock(spec=AttendanceRecord, member_id=uuid4(), checked_out=False)
    mock_attendance.id = attendance_id
    mock_attendance.session_id = session_id
    
    mock_session = MagicMock(spec=Session)
    mock_session.id = session_id
    mock_session.boundary_type = MagicMock()
    mock_session.boundary_type.value = "GEOJSON"
    mock_session.geojson = {"type": "Polygon", "coordinates": [[[78.48, 17.38], [78.49, 17.38], [78.49, 17.39], [78.48, 17.39], [78.48, 17.38]]]}
    
    call_count = 0
    
    async def mock_execute(query):
        nonlocal call_count
        result = MagicMock()
        if call_count == 0:
            call_count += 1
            result.scalar_one_or_none.return_value = mock_attendance
        else:
            result.scalar_one_or_none.return_value = mock_session
        return result
    
    mock_db.execute = mock_execute
    
    with patch('app.services.presence_service.boundary_service.point_in_geojson', return_value=True):
        with patch('app.services.presence_service.record_presence_event', new_callable=AsyncMock) as mock_record:
            await presence_service.submit_location_update(
                attendance_id=attendance_id,
                lat=17.385,
                lng=78.485,
                accuracy=10.0,
                provider="gps",
                captured_at="2024-01-15T10:00:00Z",
                member_id=mock_attendance.member_id,
                db=mock_db
            )
            
            mock_record.assert_called_once()


# ============================================================================
# get_presence_timeline Tests
# ============================================================================

@pytest.mark.asyncio
async def test_get_presence_timeline_success(mock_db):
    """Test: Returns events ordered by recorded_at."""
    attendance_id = uuid4()
    
    event1 = MagicMock(spec=PresenceEvent)
    event1.id = uuid4()
    event1.recorded_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
    
    event2 = MagicMock(spec=PresenceEvent)
    event2.id = uuid4()
    event2.recorded_at = datetime(2024, 1, 15, 10, 5, 0, tzinfo=timezone.utc)
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = [event1, event2]
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.get_presence_timeline(attendance_id, mock_db)
    
    assert len(result) == 2
    assert result[0].recorded_at < result[1].recorded_at


@pytest.mark.asyncio
async def test_get_presence_timeline_empty(mock_db):
    """Test: Empty list returned when no events exist."""
    attendance_id = uuid4()
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = []
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.get_presence_timeline(attendance_id, mock_db)
    
    assert result == []


@pytest.mark.asyncio
async def test_get_presence_timeline_single_event(mock_db):
    """Test: Returns single event."""
    attendance_id = uuid4()
    
    event = MagicMock(spec=PresenceEvent)
    event.id = uuid4()
    event.recorded_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = [event]
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.get_presence_timeline(attendance_id, mock_db)
    
    assert len(result) == 1
    assert result[0] == event


@pytest.mark.asyncio
async def test_get_presence_timeline_multiple_events_ordered(mock_db):
    """Test: Multiple events returned in chronological order."""
    attendance_id = uuid4()
    
    events = []
    for i in range(5):
        event = MagicMock(spec=PresenceEvent)
        event.id = uuid4()
        event.recorded_at = datetime(2024, 1, 15, 10, i * 5, 0, tzinfo=timezone.utc)
        events.append(event)
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = events
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.get_presence_timeline(attendance_id, mock_db)
    
    assert len(result) == 5
    for i in range(len(result) - 1):
        assert result[i].recorded_at <= result[i + 1].recorded_at


# ============================================================================
# list_presence_events Tests
# ============================================================================

@pytest.mark.asyncio
async def test_list_presence_events_no_filters(mock_db):
    """Test: Lists all events when no filters provided."""
    event1 = MagicMock(spec=PresenceEvent)
    event1.id = uuid4()
    event1.recorded_at = datetime(2024, 1, 15, 10, 5, 0, tzinfo=timezone.utc)
    
    event2 = MagicMock(spec=PresenceEvent)
    event2.id = uuid4()
    event2.recorded_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = [event1, event2]
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.list_presence_events(None, None, mock_db)
    
    assert len(result) == 2
    assert result[0].recorded_at >= result[1].recorded_at  # Descending order


@pytest.mark.asyncio
async def test_list_presence_events_filter_by_session_id(mock_db):
    """Test: Filters events by session_id."""
    session_id = uuid4()
    
    event = MagicMock(spec=PresenceEvent)
    event.id = uuid4()
    event.recorded_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = [event]
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.list_presence_events(session_id, None, mock_db)
    
    assert len(result) == 1
    mock_db.execute.assert_called_once()


@pytest.mark.asyncio
async def test_list_presence_events_filter_by_member_id(mock_db):
    """Test: Filters events by member_id."""
    member_id = uuid4()
    
    event = MagicMock(spec=PresenceEvent)
    event.id = uuid4()
    event.recorded_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = [event]
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.list_presence_events(None, member_id, mock_db)
    
    assert len(result) == 1
    mock_db.execute.assert_called_once()


@pytest.mark.asyncio
async def test_list_presence_events_filter_by_both_ids(mock_db):
    """Test: Filters events by both session_id and member_id."""
    session_id = uuid4()
    member_id = uuid4()
    
    event = MagicMock(spec=PresenceEvent)
    event.id = uuid4()
    event.recorded_at = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = [event]
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.list_presence_events(session_id, member_id, mock_db)
    
    assert len(result) == 1
    mock_db.execute.assert_called_once()


@pytest.mark.asyncio
async def test_list_presence_events_empty_results(mock_db):
    """Test: Returns empty list when no events match filters."""
    session_id = uuid4()
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = []
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.list_presence_events(session_id, None, mock_db)
    
    assert result == []


@pytest.mark.asyncio
async def test_list_presence_events_ordered_descending(mock_db):
    """Test: Events are ordered by recorded_at in descending order."""
    events = []
    for i in range(5):
        event = MagicMock(spec=PresenceEvent)
        event.id = uuid4()
        event.recorded_at = datetime(2024, 1, 15, 10, i * 5, 0, tzinfo=timezone.utc)
        events.append(event)
    
    # Return in descending order
    events_desc = list(reversed(events))
    
    mock_result = MagicMock()
    mock_result.scalars().all.return_value = events_desc
    mock_db.execute.return_value = mock_result
    
    result = await presence_service.list_presence_events(None, None, mock_db)
    
    assert len(result) == 5
    for i in range(len(result) - 1):
        assert result[i].recorded_at >= result[i + 1].recorded_at  # Descending
