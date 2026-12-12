"""
Who may see and change what, and the check-in and activity workflows end to end,
exercised through the HTTP API with two admins and two members.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import get_db
from app.main import app
from app.services import evidence_service

ADMIN = {"email": "admin@test.com", "password": "TestPass123!"}
MEMBER = {"email": "member@test.com", "password": "MemberPass123!"}
OTHER = {"email": "other@test.com", "password": "OtherPass123!"}

INSIDE = {"latitude": 17.385, "longitude": 78.485}
BOUNDARY = {
    "type": "Polygon",
    "coordinates": [[[78.48, 17.38], [78.49, 17.38], [78.49, 17.39], [78.48, 17.39], [78.48, 17.38]]],
}
PHOTO = ("photo.jpg", b"\xff\xd8\xff\xe0 not really a photo", "image/jpeg")


@pytest.fixture
async def client(test_db, test_admin_user, test_member_user, tmp_path, monkeypatch):
    maker = async_sessionmaker(test_db.bind, class_=AsyncSession, expire_on_commit=False)

    async def fresh_session():
        async with maker() as session:
            yield session

    # Uploaded files land in a throwaway folder
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(evidence_service, "EVIDENCE_STORAGE_DIR", tmp_path / "evidence")

    app.dependency_overrides[get_db] = fresh_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def sign_in(client, creds):
    response = await client.post("/auth/login", json=creds)
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def people(client, test_db):
    """Headers for the admin who creates everything, a second admin, and two members."""
    from app.core.security import hash_password
    from app.models.user import User, UserRole

    second = {"email": "admin2@test.com", "password": "SecondPass123!"}
    test_db.add(User(full_name="Second Admin", email=second["email"],
                     password_hash=hash_password(second["password"]), role=UserRole.ADMIN))
    await test_db.commit()

    admin = await sign_in(client, ADMIN)
    created = await client.post("/users", json={**OTHER, "full_name": "Other Member"}, headers=admin)
    assert created.status_code == 201, created.text
    return {
        "admin": admin,
        "admin2": await sign_in(client, second),
        "member": await sign_in(client, MEMBER),
        "other": await sign_in(client, OTHER),
    }


@pytest.fixture
async def session_id(client, people):
    # SQLite drops time zones, so the window is wide enough to be open in any of them
    now = datetime.now(timezone.utc)
    response = await client.post("/sessions", headers=people["admin"], json={
        "title": "Workshop",
        "date": now.date().isoformat(),
        "start_time": (now - timedelta(hours=15)).isoformat(),
        "end_time": (now + timedelta(hours=15)).isoformat(),
        "boundary_type": "GEOJSON",
        "boundary": BOUNDARY,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def check_in(client, headers, session_id):
    response = await client.post(
        "/attendance/check-in", headers=headers, files={"photo": PHOTO},
        data={"session_id": session_id, "gps_accuracy_meters": "8",
              "latitude": str(INSIDE["latitude"]), "longitude": str(INSIDE["longitude"])})
    assert response.status_code in (200, 201), response.text
    return response.json()["id"]


async def new_activity(client, headers, publish=True, **extra):
    response = await client.post("/activities", headers=headers, json={
        "title": "Set up the desk", "category": "event_support", "priority": "HIGH", **extra})
    assert response.status_code == 201, response.text
    activity_id = response.json()["id"]
    if publish:
        assert (await client.post(f"/activities/{activity_id}/publish", headers=headers)).status_code == 200
    return activity_id


async def user_id(client, headers):
    return (await client.get("/me", headers=headers)).json()["id"]


# ---------------------------------------------------------------------------
# Privacy
# ---------------------------------------------------------------------------

async def test_location_history_is_private(client, people, session_id):
    mine = await check_in(client, people["member"], session_id)

    # The list of everybody's locations is for admins
    assert (await client.get("/presence", headers=people["member"])).status_code == 403
    # One person's timeline is for them and for admins
    assert (await client.get(f"/presence/{mine}", headers=people["other"])).status_code == 404
    assert (await client.get(f"/presence/{mine}", headers=people["member"])).status_code == 200
    assert (await client.get(f"/presence/{mine}", headers=people["admin2"])).status_code == 200


async def test_member_cannot_report_location_for_somebody_else(client, people, session_id):
    mine = await check_in(client, people["member"], session_id)
    update = {"attendance_id": mine, "accuracy": 5, "provider": "gps", "latitude": 10.0, "longitude": 10.0}

    assert (await client.post("/presence/location", json=update, headers=people["other"])).status_code == 404

    timeline = (await client.get(f"/presence/{mine}", headers=people["admin"])).json()
    assert [e["event_type"] for e in timeline["events"]] == ["CHECK_IN"]

    response = await client.post("/presence/location", json={**update, **INSIDE}, headers=people["member"])
    assert response.json()["data"] == {"status": "ACTIVE", "inside_boundary": True}


async def test_member_sees_only_their_own_attendance_in_a_session(client, people, session_id):
    mine = await check_in(client, people["member"], session_id)
    await check_in(client, people["other"], session_id)

    async def attendees(who):
        response = await client.get(f"/sessions/{session_id}", headers=people[who])
        assert response.status_code == 200
        return [(r["id"], r["member_name"]) for r in response.json()["attendance_records"]]

    assert [record for record, _ in await attendees("member")] == [mine]
    assert "Other Member" not in str(await attendees("member"))
    assert len(await attendees("admin")) == 2


async def test_evidence_file_needs_a_link_issued_to_someone_allowed(client, people):
    member_id = await user_id(client, people["member"])
    activity_id = await new_activity(client, people["admin"])
    await client.post(f"/activities/{activity_id}/assign", headers=people["admin"], json={"member_ids": [member_id]})
    assignment_id = (await client.get("/assignments/me", headers=people["member"])).json()["data"]["items"][0]["assignment_id"]
    await client.post(f"/assignments/{assignment_id}/start", headers=people["member"])
    await client.post(f"/assignments/{assignment_id}/progress", headers=people["member"],
                      json={"title": "Done", "description": "All set"})
    for _ in range(2):
        uploaded = await client.post(f"/assignments/{assignment_id}/photos", headers=people["member"], files={"photos": PHOTO})
        assert uploaded.status_code in (200, 201), uploaded.text

    listing = f"/assignments/{assignment_id}/evidence"
    assert (await client.get(listing, headers=people["other"])).status_code == 403
    for who in ("member", "admin", "admin2"):
        assert len((await client.get(listing, headers=people[who])).json()["data"]["photos"]) == 2

    first, second = [p["url"] for p in (await client.get(listing, headers=people["member"])).json()["data"]["photos"]]
    opened = await client.get(f"/storage/evidence/{first}")
    assert opened.status_code == 200
    assert (opened.content, opened.headers["content-type"]) == (PHOTO[1], "image/jpeg")

    path, _, token = first.partition("?token=")
    other_path = second.partition("?")[0]
    sign_in_token = people["member"]["Authorization"].removeprefix("Bearer ")
    for refused in (path, f"{path}?token=nonsense", f"{other_path}?token={token}", f"{path}?token={sign_in_token}"):
        assert (await client.get(f"/storage/evidence/{refused}")).status_code == 403
    # ...and a file link is not a way to sign in
    assert (await client.get("/me", headers={"Authorization": f"Bearer {token}"})).status_code == 401


def test_evidence_link_expires(monkeypatch):
    monkeypatch.setattr(evidence_service, "EVIDENCE_LINK_LIFETIME", timedelta(seconds=-1))
    path, _, token = evidence_service.create_evidence_link("a/b.jpg").partition("?token=")
    with pytest.raises(evidence_service.HTTPException) as refused:
        evidence_service.open_evidence_link(path, token)
    assert refused.value.status_code == 403


def test_evidence_with_an_unknown_extension_is_not_served_as_a_page(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence_service, "EVIDENCE_STORAGE_DIR", tmp_path)
    (tmp_path / "page.html").write_text("<script>alert(1)</script>")
    path, _, token = evidence_service.create_evidence_link("page.html").partition("?token=")
    assert evidence_service.open_evidence_link(path, token)[1] == "application/octet-stream"


# ---------------------------------------------------------------------------
# Admins share one workspace
# ---------------------------------------------------------------------------

async def test_admins_share_sessions_and_activities(client, people, session_id):
    second = people["admin2"]
    activity_id = await new_activity(client, people["admin"], publish=False, session_id=session_id)

    assert session_id in [s["id"] for s in (await client.get("/sessions", headers=second)).json()]
    assert (await client.get(f"/sessions/{session_id}", headers=second)).status_code == 200
    listed = (await client.get("/activities", headers=second)).json()
    assert [(a["id"], a["created_by_name"]) for a in listed] == [(activity_id, "Test Admin")]

    assert (await client.post(f"/activities/{activity_id}/publish", headers=second)).status_code == 200
    assert (await client.get(f"/activities/{activity_id}/assignments", headers=second)).status_code == 200
    for report in (f"attendance.xlsx?session_id={session_id}", f"activities/{activity_id}.xlsx"):
        assert (await client.get(f"/reports/{report}", headers=second)).status_code == 200, report
    assert (await client.patch(f"/sessions/{session_id}/close", headers=second)).status_code == 200


# ---------------------------------------------------------------------------
# Check-in, monitoring and check-out
# ---------------------------------------------------------------------------

async def test_check_out_from_history_and_live_monitoring(client, people, session_id):
    member = people["member"]
    attendance_id = await check_in(client, member, session_id)

    record = (await client.get("/attendance/history", headers=member)).json()[0]
    assert (record["id"], record["checked_out"]) == (attendance_id, False)

    events = (await client.get("/presence", params={"event_id": session_id}, headers=people["admin"])).json()
    assert [(e["attendance_id"], e["user_name"]) for e in events] == [(attendance_id, "Test Member")]

    where = {"attendance_id": attendance_id, "accuracy": 5, **INSIDE}
    assert (await client.post("/attendance/check-out", json=where, headers=people["other"])).status_code == 403
    done = await client.post("/attendance/check-out", json=where, headers=member)
    assert (done.status_code, done.json()["checked_out"]) == (200, True)

    record = (await client.get("/attendance/history", headers=member)).json()[0]
    assert record["checked_out"] and record["check_out_time"]
    events = (await client.get("/presence", params={"event_id": session_id}, headers=people["admin"])).json()
    assert {e["event_type"]: e["status"] for e in events} == {"CHECK_IN": "ACTIVE", "CHECK_OUT": "COMPLETED"}

    # Nothing more is recorded once they have left
    late = await client.post("/presence/location", json={**where, "provider": "gps"}, headers=member)
    assert late.status_code == 409


async def test_presence_list_accepts_both_filters(client, people, session_id):
    await check_in(client, people["member"], session_id)
    await check_in(client, people["other"], session_id)
    params = {"event_id": session_id, "volunteer_id": await user_id(client, people["other"])}
    events = (await client.get("/presence", params=params, headers=people["admin"])).json()
    assert [e["user_name"] for e in events] == ["Other Member"]


# ---------------------------------------------------------------------------
# Activities
# ---------------------------------------------------------------------------

async def test_edit_draft_activity(client, people):
    admin = people["admin"]
    activity_id = await new_activity(client, admin, publish=False)
    url = f"/activities/{activity_id}"

    assert (await client.patch(url, json={"title": "X"}, headers=people["member"])).status_code == 403
    edited = await client.patch(url, json={"title": "Pack up the desk", "priority": "LOW"}, headers=admin)
    assert edited.status_code == 200
    saved = (await client.get(url, headers=admin)).json()
    assert (saved["title"], saved["priority"], saved["category"]) == ("Pack up the desk", "LOW", "event_support")

    await client.post(f"{url}/publish", headers=admin)
    refused = await client.patch(url, json={"title": "Too late"}, headers=admin)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "ACTIVITY_PUBLISHED")


async def test_activity_schedule_hours_and_instructions_are_kept(client, people):
    admin = people["admin"]
    details = {"start_date": "2026-12-14", "due_date": "2026-12-18", "estimated_hours": 2.5, "instructions": "Bring tape"}

    def kept(activity):
        return {field: activity[field] for field in details}

    activity_id = await new_activity(client, admin, publish=False, **details)
    url = f"/activities/{activity_id}"
    assert kept((await client.get(url, headers=admin)).json()) == details

    # Leaving a field out keeps it; sending null clears it
    changed = await client.patch(url, json={"due_date": None, "estimated_hours": 4}, headers=admin)
    assert kept(changed.json()) == {**details, "due_date": None, "estimated_hours": 4}

    backwards = await client.patch(url, json={"due_date": "2026-12-01"}, headers=admin)
    assert (backwards.status_code, backwards.json()["detail"]["code"]) == (422, "INVALID_SCHEDULE")
    assert (await client.get(url, headers=admin)).json()["due_date"] is None

    copy = (await client.post(f"{url}/duplicate", headers=admin)).json()
    assert kept(copy) == kept(changed.json())


async def test_member_sees_the_due_date_on_their_assignment(client, people):
    activity_id = await new_activity(client, people["admin"], due_date="2026-12-18")
    await client.post(f"/activities/{activity_id}/assign", headers=people["admin"],
                      json={"member_ids": [await user_id(client, people["member"])]})
    mine = (await client.get("/assignments/me", headers=people["member"])).json()["data"]["items"]
    assert mine[0]["due_time"] == "2026-12-18"


@pytest.mark.parametrize("request_args", [
    {"json": {"reason": "Rained off"}}, {"params": {"reason": "Rained off"}},
])
async def test_cancel_activity_with_a_reason(client, people, request_args):
    activity_id = await new_activity(client, people["admin"])
    response = await client.post(f"/activities/{activity_id}/cancel", headers=people["admin"], **request_args)
    assert (response.status_code, response.json()["cancelled_reason"]) == (200, "Rained off")


async def test_cancel_activity_without_a_reason(client, people):
    activity_id = await new_activity(client, people["admin"])
    response = await client.post(f"/activities/{activity_id}/cancel", headers=people["admin"], json={"reason": ""})
    assert response.json()["status"] == "CANCELLED"


async def test_duplicate_activity(client, people):
    activity_id = await new_activity(client, people["admin"])
    response = await client.post(f"/activities/{activity_id}/duplicate", headers=people["admin2"])
    assert (response.status_code, response.json()["status"]) == (201, "DRAFT")


async def test_reviewer_remarks_reach_the_member(client, people):
    member = people["member"]
    activity_id = await new_activity(client, people["admin"])
    assigned = await client.post(f"/activities/{activity_id}/assign", headers=people["admin"],
                                 json={"member_ids": [await user_id(client, member)]})
    assert assigned.status_code == 201
    listed = (await client.get(f"/activities/{activity_id}/assignments", headers=people["admin"])).json()["data"]
    assert [(a["member_name"], a["status"]) for a in listed] == [("Test Member", "ASSIGNED")]

    url = f"/assignments/{listed[0]['assignment_id']}"
    assert (await client.get(url, headers=member)).json()["data"]["latest_review"] is None

    async def submit():
        await client.post(f"{url}/progress", headers=member, json={"title": "Done", "description": "Ready"})
        await client.post(f"{url}/photos", headers=member, files={"photos": PHOTO})
        response = await client.post(f"{url}/submit", headers=member, json={})
        assert response.status_code == 200, response.text

    review = url.replace("/assignments", "/reviews")
    await client.post(f"{url}/start", headers=member)
    await submit()
    # The admin who did not create the activity reviews it
    sent_back = await client.post(f"{review}/needs-changes", headers=people["admin2"], json={"remarks": "Photo is blurred"})
    assert sent_back.status_code == 200, sent_back.text

    assignment = (await client.get(url, headers=member)).json()["data"]
    assert (assignment["status"], assignment["member_name"]) == ("NEEDS_CHANGES", "Test Member")
    assert assignment["latest_review"]["decision"] == "NEEDS_CHANGES"
    assert assignment["latest_review"]["remarks"] == "Photo is blurred"
    assert assignment["latest_review"]["reviewer_name"] == "Second Admin"

    await submit()
    await client.post(f"{review}/verify", headers=people["admin"], json={"remarks": "Good"})
    assignment = (await client.get(url, headers=member)).json()["data"]
    assert (assignment["status"], assignment["latest_review"]["remarks"]) == ("VERIFIED", "Good")


async def test_unknown_attendance_is_not_found(client, people):
    assert (await client.get(f"/presence/{uuid4()}", headers=people["admin"])).status_code == 404
