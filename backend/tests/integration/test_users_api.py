"""User management and password change, exercised through the HTTP API."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import get_db
from app.main import app
from app.models.activity_history import ActivityHistory

ADMIN = {"email": "admin@test.com", "password": "TestPass123!"}
MEMBER = {"email": "member@test.com", "password": "MemberPass123!"}
NEW = {"full_name": "  New Person ", "email": "New.Person@Example.com", "password": "temporary-1"}


@pytest.fixture
async def client(test_db, test_admin_user, test_member_user):
    maker = async_sessionmaker(test_db.bind, class_=AsyncSession, expire_on_commit=False)

    async def fresh_session():
        async with maker() as session:
            yield session

    app.dependency_overrides[get_db] = fresh_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def sign_in(client, creds):
    response = await client.post("/auth/login", json=creds)
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def test_admin_creates_member_who_can_sign_in(client, test_db):
    admin = await sign_in(client, ADMIN)
    response = await client.post("/users", json=NEW, headers=admin)
    assert response.status_code == 201
    body = response.json()
    assert (body["full_name"], body["email"], body["role"]) == ("New Person", "new.person@example.com", "member")
    assert not any("password" in key for key in body)

    # Email case must not matter at sign-in (phones capitalise the first letter).
    member = await sign_in(client, {"email": "NEW.person@example.com", "password": NEW["password"]})
    assert (await client.get("/me", headers=member)).json()["full_name"] == "New Person"

    listed = (await client.get("/users", headers=admin)).json()
    assert "new.person@example.com" in [user["email"] for user in listed]

    audit = (await test_db.execute(
        select(ActivityHistory).where(ActivityHistory.title == "Account Created"))).scalar_one()
    assert NEW["password"] not in str(audit.new_values)


async def test_role_in_payload_is_ignored(client):
    admin = await sign_in(client, ADMIN)
    response = await client.post("/users", json={**NEW, "role": "admin"}, headers=admin)
    assert response.json()["role"] == "member"


async def test_duplicate_email_is_rejected_regardless_of_case(client):
    admin = await sign_in(client, ADMIN)
    response = await client.post("/users", json={**NEW, "email": "MEMBER@test.com"}, headers=admin)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "EMAIL_ALREADY_EXISTS"


@pytest.mark.parametrize("change", [
    {"password": "short"}, {"email": "not-an-email"}, {"full_name": "   "},
])
async def test_invalid_input_is_rejected(client, change):
    admin = await sign_in(client, ADMIN)
    assert (await client.post("/users", json={**NEW, **change}, headers=admin)).status_code == 422


async def test_members_and_visitors_cannot_manage_users(client, test_member_user):
    member = await sign_in(client, MEMBER)
    path = f"/users/{test_member_user.id}"
    for headers in (member, {}):
        assert (await client.get("/users", headers=headers)).status_code == 403
        assert (await client.post("/users", json=NEW, headers=headers)).status_code == 403
        assert (await client.patch(path, json={"full_name": "X"}, headers=headers)).status_code == 403


async def test_admin_edits_member_and_reset_password_ends_sessions(client, test_member_user):
    admin, member = await sign_in(client, ADMIN), await sign_in(client, MEMBER)
    path = f"/users/{test_member_user.id}"

    response = await client.patch(path, json={"full_name": "Renamed"}, headers=admin)
    assert (response.json()["full_name"], response.json()["email"]) == ("Renamed", MEMBER["email"])
    assert (await client.get("/me", headers=member)).status_code == 200  # rename keeps the session
    assert (await client.patch(path, json={"email": ADMIN["email"]}, headers=admin)).status_code == 409

    assert (await client.patch(path, json={"password": "brand-new-1"}, headers=admin)).status_code == 200
    assert (await client.post("/auth/login", json=MEMBER)).status_code == 401
    fresh = await sign_in(client, {**MEMBER, "password": "brand-new-1"})
    assert (await client.get("/me", headers=fresh)).status_code == 200


async def test_admin_accounts_cannot_be_edited(client, test_admin_user):
    admin = await sign_in(client, ADMIN)
    response = await client.patch(
        f"/users/{test_admin_user.id}", json={"password": "hijacked-1"}, headers=admin)
    assert response.status_code == 403


async def test_change_own_password(client):
    member = await sign_in(client, MEMBER)
    wrong = await client.post(
        "/auth/change-password", headers=member,
        json={"current_password": "wrong", "new_password": "my-own-pass-1"})
    assert wrong.status_code == 400  # 401 would sign the user out of the app
    assert wrong.json()["detail"]["code"] == "INVALID_CURRENT_PASSWORD"

    same = await client.post(
        "/auth/change-password", headers=member,
        json={"current_password": MEMBER["password"], "new_password": MEMBER["password"]})
    assert same.json()["detail"]["code"] == "PASSWORD_UNCHANGED"

    ok = await client.post(
        "/auth/change-password", headers=member,
        json={"current_password": MEMBER["password"], "new_password": "my-own-pass-1"})
    assert ok.status_code == 204
    assert (await client.post("/auth/login", json=MEMBER)).status_code == 401
    await sign_in(client, {**MEMBER, "password": "my-own-pass-1"})


async def test_tokens_issued_before_a_password_change_are_rejected(client, test_member_user):
    from datetime import datetime, timedelta, timezone

    from app.core.security import create_access_token

    issued = int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp())
    old = {"Authorization": "Bearer " + create_access_token({"sub": str(test_member_user.id), "iat": issued})}
    assert (await client.get("/me", headers=old)).status_code == 200
    await client.post("/auth/change-password", headers=old, json={
        "current_password": MEMBER["password"], "new_password": "my-own-pass-1"})
    assert (await client.get("/me", headers=old)).status_code == 401
