"""Fill a deployed database with fictional demo data, once.

start.sh runs this when DEMO_SEED_PASSWORD is set. Every demo account gets that
password, so nothing well known ends up in the repository.

    DEMO_SEED_PASSWORD   at least 12 characters, chosen by the operator
    DEMO_SEED_CENTER     optional "lat,lng" centre for the session boundaries

Everything is written in one transaction: either all of it lands or none. If
the demo admin already exists the script does nothing, so restarts are safe and
later edits to the demo users are never overwritten.
"""

import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

import app.main  # noqa: F401  (registers every model)
from app.core.database import AsyncSessionLocal, engine
from app.core.security import hash_password
from app.models.activity import Activity, ActivityPriority, ActivityStatus
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.activity_history import ActivityHistory, ActivityType, HistoryCategory
from app.models.activity_template import ActivityTemplate, ActivityTemplateItem
from app.models.attendance import AttendanceRecord, AttendanceStatus
from app.models.emergency_ticket import EmergencyTicket
from app.models.notification import Notification, NotificationStatus, NotificationType
from app.models.presence_event import PresenceEvent, PresenceEventType, PresenceStatus
from app.models.progress_update import ProgressUpdate
from app.models.review import Review, ReviewDecision
from app.models.session import BoundaryType, Session, SessionStatus
from app.models.user import User, UserRole

MIN_PASSWORD_LENGTH = 12
IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_CENTER = "17.385044,78.486671"
HALF_SIDE = 0.0009  # degrees; about a 200 m square

ADMIN = ("Demo Admin", "demo.admin@innotech-hub.com")
MEMBERS = [
    ("Aarav Sharma", "aarav@innotech-hub.com"),
    ("Diya Reddy", "diya@innotech-hub.com"),
    ("Kabir Khan", "kabir@innotech-hub.com"),
    ("Meera Iyer", "meera@innotech-hub.com"),
    ("Rohan Das", "rohan@innotech-hub.com"),
    ("Sara Thomas", "sara@innotech-hub.com"),
]

PRESENT, LATE, PENDING = (
    AttendanceStatus.PRESENT, AttendanceStatus.LATE, AttendanceStatus.PENDING_VERIFICATION,
)
# title, purpose, days ago, start hour, hours long,
# [(member, status, minutes after start, minutes spent outside)]
PAST_SESSIONS = [
    ("Volunteer Orientation", "Welcome, roles and safety briefing", 14, 10, 2,
     [(0, PRESENT, 2, 0), (1, PRESENT, 4, 0), (2, LATE, 22, 0), (3, PRESENT, 1, 0), (4, PRESENT, 6, 10)]),
    ("Arduino Workshop", "Hands-on electronics session for beginners", 7, 14, 3,
     [(0, PRESENT, 3, 0), (1, LATE, 25, 0), (3, PRESENT, 5, 15), (4, PENDING, 8, 0), (5, PRESENT, 2, 0)]),
    ("Community Clean-up Drive", "Neighbourhood clean-up with local residents", 1, 8, 3,
     [(0, PRESENT, 1, 0), (1, PRESENT, 3, 0), (2, PRESENT, 7, 0), (3, LATE, 18, 0),
      (4, PRESENT, 4, 20), (5, PRESENT, 6, 0)]),
]


def square(lat: float, lng: float) -> dict:
    d = HALF_SIDE
    corners = [(lng - d, lat + d), (lng + d, lat + d), (lng + d, lat - d), (lng - d, lat - d)]
    return {"type": "Polygon", "coordinates": [[list(c) for c in corners + corners[:1]]]}


class Seeder:
    def __init__(self, db, password: str, lat: float, lng: float):
        self.db, self.password, self.lat, self.lng = db, password, lat, lng
        self.now = datetime.now(timezone.utc)

    async def add(self, obj):
        self.db.add(obj)
        await self.db.flush()
        return obj

    async def users(self) -> None:
        async def user(name, email, role):
            return await self.add(User(
                full_name=name, email=email, role=role, password_hash=hash_password(self.password)))

        self.admin = await user(*ADMIN, UserRole.ADMIN)
        self.members = [await user(name, email, UserRole.MEMBER) for name, email in MEMBERS]

    async def session(self, title, purpose, start, end, status) -> Session:
        return await self.add(Session(
            title=title, purpose=purpose, date=start.astimezone(IST).date(),
            start_time=start, end_time=end, grace_period_minutes=15,
            boundary_type=BoundaryType.GEOJSON, geojson=square(self.lat, self.lng),
            status=status, created_by=self.admin.id,
        ))

    async def event(self, record, kind, when, inside=True, status=PresenceStatus.ACTIVE) -> None:
        offset = 0 if inside else HALF_SIDE * 2
        await self.add(PresenceEvent(
            attendance_id=record.id, event_type=kind, latitude=self.lat + offset,
            longitude=self.lng, accuracy=9.0, provider="gps", recorded_at=when,
            inside_boundary=inside, status=status,
        ))

    async def history(self, user, category, kind, title, description, when, record=None) -> None:
        await self.add(ActivityHistory(
            user_id=user.id, actor_id=user.id, category=category, activity_type=kind,
            title=title, description=description, created_at=when,
            event_id=record.session_id if record else None,
            attendance_id=record.id if record else None,
        ))

    async def check_in(self, session, member, status, when) -> AttendanceRecord:
        pending = status == PENDING
        record = await self.add(AttendanceRecord(
            session_id=session.id, member_id=member.id, check_in_time=when,
            latitude=self.lat, longitude=self.lng,
            gps_accuracy_meters=65.0 if pending else 9.0, distance_meters=95.0,
            photo_path="demo/no-photo.jpg",  # placeholder: demo records have no real photo
            final_status=status, flag_reason="GPS_ACCURACY_TOO_LOW" if pending else None,
        ))
        await self.event(record, PresenceEventType.CHECK_IN, when, inside=not pending)
        await self.history(
            member, HistoryCategory.ATTENDANCE, ActivityType.CHECK_IN, "Check-In Recorded",
            f"Checked in to {session.title} (status: {status.value})", when, record)
        return record

    async def check_out(self, session, member, record, when, outside=0) -> None:
        record.check_out_time, record.checked_out = when, True
        record.attendance_duration_minutes = int((when - record.check_in_time).total_seconds() // 60)
        record.outside_duration_minutes = outside
        await self.event(record, PresenceEventType.CHECK_OUT, when, status=PresenceStatus.COMPLETED)
        await self.history(
            member, HistoryCategory.ATTENDANCE, ActivityType.CHECK_OUT, "Check-Out Recorded",
            f"Checked out of {session.title}", when, record)

    async def past_sessions(self) -> None:
        self.past = []
        for title, purpose, days, hour, hours, people in PAST_SESSIONS:
            day = self.now.astimezone(IST) - timedelta(days=days)
            start = day.replace(hour=hour, minute=0, second=0, microsecond=0)
            end = start + timedelta(hours=hours)
            session = await self.session(title, purpose, start, end, SessionStatus.CLOSED)
            self.past.append(session)
            for index, status, after, outside in people:
                member = self.members[index]
                arrived = start + timedelta(minutes=after)
                record = await self.check_in(session, member, status, arrived)
                await self.event(
                    record, PresenceEventType.LOCATION_UPDATE, arrived + timedelta(minutes=20))
                if outside:
                    left = start + timedelta(minutes=60)
                    await self.event(record, PresenceEventType.LEFT, left, False, PresenceStatus.LEFT)
                    await self.event(
                        record, PresenceEventType.RETURNED, left + timedelta(minutes=outside),
                        status=PresenceStatus.RETURNED)
                await self.check_out(session, member, record, end - timedelta(minutes=2), outside)
                if outside == 20:
                    await self.add(EmergencyTicket(
                        attendance_id=record.id, user_id=member.id, event_id=session.id,
                        reason="PERSONAL", description="Had to take an urgent phone call from home",
                        status="APPROVED", admin_notes="Approved, please report back on return",
                        reviewed_by=self.admin.id, reviewed_at=start + timedelta(minutes=58),
                        created_at=start + timedelta(minutes=55)))

    async def current_sessions(self) -> None:
        start = self.now - timedelta(minutes=50)
        self.live = await self.session(
            "Open House Week", "Walk-in tours and project demos", start,
            self.now + timedelta(days=3), SessionStatus.OPEN)
        recent = self.now - timedelta(minutes=2)
        for index, status, after in [(0, PRESENT, 2), (1, PRESENT, 5), (2, LATE, 20), (3, PRESENT, 8)]:
            member = self.members[index]
            record = await self.check_in(self.live, member, status, start + timedelta(minutes=after))
            if index == 2:
                await self.event(record, PresenceEventType.LEFT, recent, False, PresenceStatus.LEFT)
                await self.add(EmergencyTicket(
                    attendance_id=record.id, user_id=member.id, event_id=self.live.id,
                    reason="MEDICAL", description="Feeling unwell, need to leave early"))
            elif index == 3:
                await self.check_out(self.live, member, record, recent)
            else:
                await self.event(record, PresenceEventType.LOCATION_UPDATE, recent)

        later = self.now.astimezone(IST) + timedelta(days=5)
        upcoming = later.replace(hour=11, minute=0, second=0, microsecond=0)
        await self.session(
            "Hackathon Briefing", "Teams, rules and mentor introductions", upcoming,
            upcoming + timedelta(hours=2), SessionStatus.SCHEDULED)

    async def activities(self) -> None:
        s, p, live = AssignmentStatus, ActivityPriority, self.live
        # title, description, category, priority, status, session, [(member, assignment status)]
        rows = [
            ("Welcome desk", "Greet visitors and hand out badges", "event_support", p.HIGH,
             live, [(0, s.IN_PROGRESS), (1, s.ASSIGNED)]),
            ("Photograph the open house", "Take photos of the tours and demos", "event_support",
             p.MEDIUM, live, [(1, s.UNDER_REVIEW)]),
            ("Set up demo stations", "Prepare laptops, boards and power", "training", p.CRITICAL,
             live, [(3, s.VERIFIED), (0, s.NEEDS_CHANGES)]),
            ("Sort recyclables", "Separate and weigh collected material", "community_service",
             p.MEDIUM, self.past[2], [(4, s.VERIFIED), (5, s.VERIFIED)]),
            ("Update the component inventory", "Count parts left after the workshop",
             "administrative", p.LOW, self.past[1], [(5, s.UNDER_REVIEW)]),
        ]
        worked = {s.IN_PROGRESS, s.UNDER_REVIEW, s.VERIFIED, s.NEEDS_CHANGES}
        for title, description, category, priority, session, people in rows:
            created = session.start_time
            activity = await self.add(Activity(
                session_id=session.id, title=title, description=description, category=category,
                priority=priority, status=ActivityStatus.PUBLISHED, created_by=self.admin.id,
                created_at=created))
            for index, status in people:
                member = self.members[index]
                await self.assignment(activity, member, status, created, status in worked)
        await self.add(Activity(
            title="Design the hackathon poster", description="Draft for print and social media",
            category="other", priority=p.LOW, status=ActivityStatus.DRAFT, created_by=self.admin.id))

    async def assignment(self, activity, member, status, created, worked) -> None:
        s = AssignmentStatus
        submitted = status in {s.UNDER_REVIEW, s.VERIFIED, s.NEEDS_CHANGES}
        reviewed = created + timedelta(minutes=40)
        row = await self.add(ActivityAssignment(
            activity_id=activity.id, user_id=member.id, assigned_by=self.admin.id, status=status,
            started_at=created + timedelta(minutes=10) if worked else None,
            submitted_at=created + timedelta(minutes=30) if submitted else None,
            verified_at=reviewed if status == s.VERIFIED else None, created_at=created))
        if worked:
            await self.add(ProgressUpdate(
                assignment_id=row.id, title="Started", created_at=created + timedelta(minutes=12),
                description="Collected what I need and started work"))
        if submitted:
            await self.add(ProgressUpdate(
                assignment_id=row.id, title="Finished", created_at=created + timedelta(minutes=28),
                description="All done and ready for review"))
        if status in {s.VERIFIED, s.NEEDS_CHANGES}:
            ok = status == s.VERIFIED
            await self.add(Review(
                assignment_id=row.id, reviewer_id=self.admin.id, reviewed_at=reviewed,
                decision=ReviewDecision.VERIFIED if ok else ReviewDecision.NEEDS_CHANGES,
                remarks="Great work, thank you" if ok else "Please add details for station 3",
                created_at=reviewed))
        await self.add(Notification(
            user_id=member.id, event_id=activity.session_id, type=NotificationType.ACTIVITY_ASSIGNED,
            title="New activity assigned", message=f"You have been assigned: {activity.title}",
            status=NotificationStatus.UNREAD, created_at=created))

    async def templates(self) -> None:
        p = ActivityPriority
        for name, event_type, items in [
            ("Workshop basics", "training", [
                ("Prepare the room", "Tables, projector and power", "event_support", p.HIGH),
                ("Register participants", "Check names at the door", "administrative", p.MEDIUM),
                ("Collect feedback", "Share the form before closing", "other", p.LOW)]),
            ("Outdoor drive", "community_service", [
                ("Distribute safety kits", "Gloves, masks and water", "community_service", p.CRITICAL),
                ("Record the results", "Photos and weights", "administrative", p.MEDIUM)]),
        ]:
            template = await self.add(ActivityTemplate(
                name=name, event_type=event_type, created_by=self.admin.id))
            for order, (title, description, category, priority) in enumerate(items, 1):
                await self.add(ActivityTemplateItem(
                    template_id=template.id, title=title, description=description,
                    category=category, priority=priority.value, display_order=order))

    async def run(self) -> None:
        await self.users()
        await self.past_sessions()
        await self.current_sessions()
        await self.activities()
        await self.templates()


async def main() -> int:
    password = os.getenv("DEMO_SEED_PASSWORD", "")
    if not password:
        print("[seed_demo] DEMO_SEED_PASSWORD not set; skipping")
        return 0
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"[seed_demo] password shorter than {MIN_PASSWORD_LENGTH} characters; refusing")
        return 1
    lat, lng = map(float, (os.getenv("DEMO_SEED_CENTER") or DEFAULT_CENTER).split(","))

    try:
        async with AsyncSessionLocal() as db:
            if await db.scalar(select(User.id).where(User.email == ADMIN[1])):
                print("[seed_demo] demo data already present; nothing to do")
                return 0
            await Seeder(db, password, lat, lng).run()
            await db.commit()  # the only commit: any error above rolls everything back
    finally:
        await engine.dispose()
    print(f"[seed_demo] created 1 admin, {len(MEMBERS)} members, "
          f"{len(PAST_SESSIONS) + 2} sessions, activities, tickets and templates")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
