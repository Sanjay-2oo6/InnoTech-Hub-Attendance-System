"""Unit tests for app/api/presence.py - Presence API endpoints."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from types import SimpleNamespace
from fastapi.testclient import TestClient

from app.main import app
from app.core.security import get_current_user, require_member
from app.models.user import User, UserRole
from app.models.presence_event import PresenceEvent, PresenceStatus
from app.models.attendance import AttendanceRecord


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_admin_user():
    """Create mock admin user."""
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.role = UserRole.ADMIN
    return user


@pytest.fixture
def mock_member_user():
    """Create mock member user."""
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.role = UserRole.MEMBER
    return user


def create_mock_presence_event(attendance_id: uuid4, status: str = "ACTIVE", inside: bool = True):
    """Helper to create a PresenceEvent-like object for Pydantic validation.
    
    The returned object has:
    - All fields as proper types (not MagicMock)
    - status as a PresenceStatus enum member (has .value for API access, serializes to str)
    - Uses SimpleNamespace so from_attributes=True works correctly
    """
    # Convert string to PresenceStatus enum
    status_enum = PresenceStatus(status)
    
    return SimpleNamespace(
        id=uuid4(),
        attendance_id=attendance_id,
        attendance_record=SimpleNamespace(member=SimpleNamespace(full_name="Asha Rao")),
        latitude=40.7128,
        longitude=-74.0060,
        accuracy=10.0,
        provider="gps",
        captured_at=datetime.now(timezone.utc),
        recorded_at=datetime.now(timezone.utc),
        inside_boundary=inside,
        event_type="LOCATION_UPDATE",
        status=status_enum  # PresenceStatus enum member with .value attribute
    )


def create_mock_attendance(session_id: uuid4, member_id: uuid4):
    """Helper to create an AttendanceRecord-like object."""
    return SimpleNamespace(
        id=uuid4(),
        session_id=session_id,
        member_id=member_id
    )


# ============================================================================
# Tests: list_presence_events (LINES 24-29)
# ============================================================================

def test_list_presence_events_empty(mock_admin_user):
    """Test list_presence_events returns empty list (LINES 24-29)."""
    async def override_get_current_user():
        return mock_admin_user
    
    async def mock_get_db():
        class MockDB:
            async def execute(self, query):
                class MockResult:
                    def scalars(self):
                        class MockScalars:
                            def all(self):
                                return []
                        return MockScalars()
                return MockResult()
        return MockDB()
    
    from app.core.database import get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_db] = mock_get_db
    
    try:
        client = TestClient(app)
        response = client.get("/presence")
        
        # COVERAGE: Lines 24-29 - empty list
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 0
    finally:
        app.dependency_overrides.clear()


def test_list_presence_events_returns_events(mock_admin_user):
    """Test list_presence_events returns events (LINES 24-29)."""
    attendance_id = uuid4()
    event1 = create_mock_presence_event(attendance_id, "ACTIVE", True)
    event2 = create_mock_presence_event(attendance_id, "OUTSIDE", False)
    
    async def override_get_current_user():
        return mock_admin_user
    
    async def mock_get_db():
        class MockDB:
            async def execute(self, query):
                class MockResult:
                    def scalars(self):
                        class MockScalars:
                            def all(self):
                                return [event1, event2]
                        return MockScalars()
                return MockResult()
        return MockDB()
    
    from app.core.database import get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_db] = mock_get_db
    
    try:
        client = TestClient(app)
        response = client.get("/presence")
        
        # COVERAGE: Lines 24-29 - list events
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
    finally:
        app.dependency_overrides.clear()


def test_list_presence_events_with_filters(mock_admin_user):
    """Test list_presence_events with session and member filters (LINES 24-29)."""
    session_id = uuid4()
    member_id = uuid4()
    attendance_id = uuid4()
    event = create_mock_presence_event(attendance_id)
    
    async def override_get_current_user():
        return mock_admin_user
    
    async def mock_get_db():
        class MockDB:
            async def execute(self, query):
                class MockResult:
                    def scalars(self):
                        class MockScalars:
                            def all(self):
                                return [event]
                        return MockScalars()
                return MockResult()
        return MockDB()
    
    from app.core.database import get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_db] = mock_get_db
    
    try:
        client = TestClient(app)
        # Test with both session and member filters
        response = client.get(f"/presence?event_id={session_id}&volunteer_id={member_id}")
        
        # COVERAGE: Lines 24-29 - with filters
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
    finally:
        app.dependency_overrides.clear()


def test_list_presence_events_requires_auth():
    """Test list_presence_events requires authentication."""
    client = TestClient(app)
    response = client.get("/presence")
    assert response.status_code in [401, 403, 422]


# ============================================================================
# Tests: submit_location (LINES 39-48)
# ============================================================================

def test_submit_location_success(mock_member_user):
    """Test submit_location succeeds (LINES 39-48)."""
    attendance_id = uuid4()
    
    async def override_require_member():
        return mock_member_user
    
    async def mock_get_db():
        class MockDB:
            pass
        return MockDB()
    
    from app.core.database import get_db
    app.dependency_overrides[require_member] = override_require_member
    app.dependency_overrides[get_db] = mock_get_db
    
    try:
        with patch('app.api.presence.presence_service.submit_location_update') as mock_submit:
            mock_submit.return_value = {
                "status": "ACTIVE",
                "inside_boundary": True
            }
            
            client = TestClient(app)
            response = client.post("/presence/location", json={
                "attendance_id": str(attendance_id),
                "latitude": 40.7128,
                "longitude": -74.0060,
                "accuracy": 10.0,
                "provider": "gps"
            })
            
            # COVERAGE: Lines 39-48 - success
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["message"] == "Location received."
            assert data["data"]["status"] == "ACTIVE"
    finally:
        app.dependency_overrides.clear()


def test_submit_location_outside_boundary(mock_member_user):
    """Test submit_location outside boundary (LINES 39-48)."""
    attendance_id = uuid4()
    
    async def override_require_member():
        return mock_member_user
    
    async def mock_get_db():
        class MockDB:
            pass
        return MockDB()
    
    from app.core.database import get_db
    app.dependency_overrides[require_member] = override_require_member
    app.dependency_overrides[get_db] = mock_get_db
    
    try:
        with patch('app.api.presence.presence_service.submit_location_update') as mock_submit:
            mock_submit.return_value = {
                "status": "OUTSIDE",
                "inside_boundary": False
            }
            
            client = TestClient(app)
            response = client.post("/presence/location", json={
                "attendance_id": str(attendance_id),
                "latitude": 50.0,
                "longitude": 0.0,
                "accuracy": 15.0,
                "provider": "network"
            })
            
            # COVERAGE: Lines 39-48 - outside boundary
            assert response.status_code == 200
            data = response.json()
            assert data["data"]["inside_boundary"] is False
    finally:
        app.dependency_overrides.clear()


def test_submit_location_validation():
    """Test submit_location validates input."""
    attendance_id = uuid4()
    
    async def mock_member():
        user = MagicMock(spec=User)
        return user
    
    app.dependency_overrides[require_member] = mock_member
    
    try:
        client = TestClient(app)
        # Invalid latitude (> 90)
        response = client.post("/presence/location", json={
            "attendance_id": str(attendance_id),
            "latitude": 91.0,
            "longitude": -74.0,
            "accuracy": 10.0,
            "provider": "gps"
        })
        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_submit_location_requires_member():
    """Test submit_location requires member auth."""
    client = TestClient(app)
    response = client.post("/presence/location", json={
        "attendance_id": str(uuid4()),
        "latitude": 40.7,
        "longitude": -74.0,
        "accuracy": 10.0,
        "provider": "gps"
    })
    assert response.status_code in [401, 403, 422]


# ============================================================================
# Tests: get_presence_timeline (LINES 62-79)
# ============================================================================

def test_get_presence_timeline_success(mock_admin_user):
    """Test get_presence_timeline returns timeline (LINES 62-79)."""
    attendance_id = uuid4()
    session_id = uuid4()
    member_id = uuid4()
    
    event1 = create_mock_presence_event(attendance_id, "ACTIVE", True)
    event2 = create_mock_presence_event(attendance_id, "OUTSIDE", False)
    
    attendance = create_mock_attendance(session_id, member_id)
    attendance.id = attendance_id
    
    async def override_get_current_user():
        return mock_admin_user
    
    async def mock_get_db():
        class MockDB:
            async def execute(self, query):
                class MockResult:
                    def scalar_one_or_none(self):
                        return attendance
                return MockResult()
        return MockDB()
    
    from app.core.database import get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_db] = mock_get_db
    
    try:
        with patch('app.api.presence.presence_service.get_presence_timeline') as mock_timeline:
            mock_timeline.return_value = [event1, event2]
            
            client = TestClient(app)
            response = client.get(f"/presence/{attendance_id}")
            
            # COVERAGE: Lines 62-79 - success
            assert response.status_code == 200
            data = response.json()
            assert data["attendance_id"] == str(attendance_id)
            assert data["member_id"] == str(member_id)
            assert data["session_id"] == str(session_id)
            assert data["current_status"] == "OUTSIDE"
    finally:
        app.dependency_overrides.clear()


def test_get_presence_timeline_empty(mock_admin_user):
    """A check-in with no presence events still has a (blank) timeline."""
    from app.core.database import get_db
    attendance = create_mock_attendance(uuid4(), uuid4())
    
    async def mock_get_db():
        db = MagicMock()
        db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=attendance)
        ))
        return db
    
    app.dependency_overrides[get_current_user] = lambda: mock_admin_user
    app.dependency_overrides[get_db] = mock_get_db
    
    try:
        with patch('app.api.presence.presence_service.get_presence_timeline') as mock_timeline:
            mock_timeline.return_value = []
            response = TestClient(app).get(f"/presence/{attendance.id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["member_id"] == str(attendance.member_id)
        assert data["events"] == []
        assert data["current_status"] is None
    finally:
        app.dependency_overrides.clear()


def test_get_presence_timeline_invalid_uuid(mock_admin_user):
    """Test get_presence_timeline with invalid UUID."""
    async def override_get_current_user():
        return mock_admin_user
    
    app.dependency_overrides[get_current_user] = override_get_current_user
    
    try:
        client = TestClient(app)
        response = client.get("/presence/not-a-uuid")
        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_get_presence_timeline_requires_auth():
    """Test get_presence_timeline requires auth."""
    client = TestClient(app)
    response = client.get(f"/presence/{uuid4()}")
    assert response.status_code in [401, 403, 422]








