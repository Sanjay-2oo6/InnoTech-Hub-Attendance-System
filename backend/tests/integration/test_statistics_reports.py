"""Analytics reports: figures worked out by hand from a small, known set of visits."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import get_db
from app.core.security import hash_password
from app.main import app
from app.models.attendance import AttendanceRecord, AttendanceStatus
from app.models.emergency_ticket import EmergencyTicket
from app.models.presence_event import PresenceEvent, PresenceEventType as Event
from app.models.session import BoundaryType, Session, SessionStatus
from app.models.user import User, UserRole
from app.services.statistics_service import _safe_cell, measure_presence

START = datetime(2026, 9, 1, 10, tzinfo=timezone.utc)
SQUARE = {"type": "Polygon", "coordinates": [[[78, 17], [79, 17], [79, 18], [78, 18], [78, 17]]]}


def at(minutes):
    return START + timedelta(minutes=minutes)


def seen(kind, minutes, inside=True):
    return SimpleNamespace(event_type=kind, recorded_at=at(minutes), inside_boundary=inside)


@pytest.mark.parametrize("events, exits, returns, percentage", [
    ([seen(Event.CHECK_IN, 0)], 0, 0, 100),
    # Out from minute 60 to 75 of 100
    ([seen(Event.CHECK_IN, 0), seen(Event.LEFT, 60, False), seen(Event.LEFT, 70, False),
      seen(Event.LOCATION_UPDATE, 75)], 1, 1, 85),
    # Left and never came back
    ([seen(Event.CHECK_IN, 0), seen(Event.LEFT, 40, False)], 1, 0, 40),
    # Checked in from outside, then arrived
    ([seen(Event.CHECK_IN, 0, False), seen(Event.LOCATION_UPDATE, 10)], 0, 1, 90),
    # Checking out from outside is not another exit
    ([seen(Event.CHECK_IN, 0), seen(Event.CHECK_OUT, 100, False)], 0, 0, 100),
])
def test_measure_presence(events, exits, returns, percentage):
    result = measure_presence(events, at(0), at(100))
    assert (result.exits, result.returns) == (exits, returns)
    assert result.percentage == pytest.approx(percentage)


def test_names_cannot_become_spreadsheet_formulas():
    assert _safe_cell('=HYPERLINK("http://x")').startswith("'=")
    assert _safe_cell("Asha") == "Asha"
    assert _safe_cell(-1) == -1


@pytest.fixture
async def reports(test_db, test_admin_user):
    """
    A closed session (100 minutes) and one that has not started. Asha stayed, Ben
    left for 20 minutes and asked for leave, Chitra was absent, Dev joined later.
    """
    def user(name, joined):
        return User(full_name=name, email=f"{name.lower()}@test.com", role=UserRole.MEMBER,
                    password_hash=hash_password("not-used-1"), created_at=joined)
    
    people = [user("Asha", at(-9999)), user("Ben", at(5000)), user("Chitra", at(-9999)), user("Dev", at(5000))]
    
    def session(title, start, end, status):
        return Session(title=title, date=start.date(), start_time=start, end_time=end, status=status,
                       boundary_type=BoundaryType.GEOJSON, geojson=SQUARE, created_by=test_admin_user.id)
    
    now = datetime.now(timezone.utc)
    done = session("Clean-up", at(0), at(100), SessionStatus.CLOSED)
    later = session("Later", now + timedelta(days=1), now + timedelta(days=2), SessionStatus.SCHEDULED)
    test_db.add_all([*people, done, later])
    await test_db.flush()
    
    for person, outs in [(people[0], []), (people[1], [(Event.LEFT, 50, False), (Event.LOCATION_UPDATE, 70, True)])]:
        record = AttendanceRecord(
            session_id=done.id, member_id=person.id, check_in_time=at(0), latitude=17.5, longitude=78.5,
            gps_accuracy_meters=9, distance_meters=0, photo_path="x.jpg", check_out_time=at(100),
            checked_out=True, final_status=AttendanceStatus.PRESENT)
        test_db.add(record)
        await test_db.flush()
        for kind, minutes, inside in [(Event.CHECK_IN, 0, True), *outs, (Event.CHECK_OUT, 100, True)]:
            test_db.add(PresenceEvent(attendance_id=record.id, event_type=kind, latitude=17.5, longitude=78.5,
                                      recorded_at=at(minutes), inside_boundary=inside))
    test_db.add(EmergencyTicket(attendance_id=record.id, user_id=people[1].id, event_id=done.id,
                                reason="PERSONAL", description="Call"))
    await test_db.commit()
    
    maker = async_sessionmaker(test_db.bind, class_=AsyncSession, expire_on_commit=False)
    
    async def fresh_session():
        async with maker() as db:
            yield db
    
    app.dependency_overrides[get_db] = fresh_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        login = await client.post("/auth/login", json={"email": "admin@test.com", "password": "TestPass123!"})
        client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        client.session_id = str(done.id)
        yield client
    app.dependency_overrides.clear()


async def data(client, path, **params):
    response = await client.get(path, params=params)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def test_events_report(reports):
    # Ben attended before his account was made, so he counts; Dev does not
    assert await data(reports, "/reports/events") == [{
        "event_id": reports.session_id, "event_name": "Clean-up", "registered_volunteers": 3,
        "checked_in": 2, "checked_out": 2, "presence_rate": 90.0, "activities_completed": 0,
    }]


async def test_attendance_report(reports):
    expected = {"total_registered": 3, "checked_in": 2, "checked_out": 2, "absent": 1, "pending_verification": 0}
    assert await data(reports, "/reports/attendance", event_id=reports.session_id) == expected
    assert await data(reports, "/reports/attendance") == expected
    after = await data(reports, "/reports/attendance", **{"from": "2026-10-01T00:00:00Z"})
    assert after["checked_in"] == 0


async def test_presence_report(reports):
    assert await data(reports, "/reports/presence", event_id=reports.session_id) == {
        "volunteers_monitored": 2, "boundary_exits": 1, "successful_returns": 1,
        "emergency_requests": 1, "average_presence_percentage": 90.0,
    }


async def test_volunteers_report(reports):
    rows = {r["name"]: r for r in await data(reports, "/reports/volunteers")}
    assert {"Asha", "Ben", "Chitra", "Dev"} <= set(rows)
    ben = rows["Ben"]
    assert (ben["events_attended"], ben["boundary_exits"], ben["emergency_requests"]) == (1, 1, 1)
    assert rows["Chitra"]["events_attended"] == 0
    only = await data(reports, "/reports/volunteers", user_id=ben["user_id"])
    assert [r["name"] for r in only] == ["Ben"]


async def test_exports_contain_the_figures(reports):
    for report, line in [("EVENTS", "Clean-up,3,2,2,90.0,0"), ("PRESENCE", "Clean-up,2,1,1,1,90.0"),
                         ("VOLUNTEERS", "Ben,1,1,1,1,1,0")]:
        csv_file = await reports.get("/reports/export", params={"report": report, "format": "CSV"})
        assert line in csv_file.text.splitlines()
        xlsx = await reports.get("/reports/export", params={"report": report, "format": "XLSX"})
        assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"


async def test_unknown_session(reports):
    response = await reports.get("/reports/presence", params={"event_id": "00000000-0000-0000-0000-000000000000"})
    assert (response.status_code, response.json()["detail"]["code"]) == (404, "EVENT_NOT_FOUND")
