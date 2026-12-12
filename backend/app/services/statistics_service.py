"""Figures behind the JSON reports and their CSV/XLSX exports."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO, StringIO
from typing import Optional
from uuid import UUID

from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity import Activity
from app.models.activity_assignment import ActivityAssignment, AssignmentStatus
from app.models.attendance import AttendanceRecord, AttendanceStatus
from app.models.emergency_ticket import EmergencyTicket
from app.models.presence_event import PresenceEvent, PresenceEventType
from app.models.session import Session, SessionStatus
from app.models.user import User, UserRole
from app.services.sessions_service import compute_session_status


def _utc(value: datetime) -> datetime:
    """SQLite (used by the tests) returns stored times without their UTC offset."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


@dataclass
class Presence:
    exits: int = 0
    returns: int = 0
    percentage: float = 0.0


def measure_presence(events, check_in: datetime, end: datetime) -> Presence:
    """
    Follow one person's location events from check-in to `end`.
    
    Between two events a person is taken to be where the earlier one put them.
    Checking out ends the visit; it is neither an exit nor a return.
    """
    start, end = _utc(check_in), _utc(end)
    result = Presence()
    inside, since, inside_seconds = True, start, 0.0
    
    for event in sorted(events, key=lambda e: _utc(e.recorded_at)):
        if event.event_type == PresenceEventType.CHECK_OUT:
            break
        if event.inside_boundary == inside:
            continue
        at = min(max(_utc(event.recorded_at), start), end)
        if inside:
            inside_seconds += (at - since).total_seconds()
        # A check-in from outside is where the visit starts, not somebody leaving
        if event.event_type != PresenceEventType.CHECK_IN:
            if inside:
                result.exits += 1
            else:
                result.returns += 1
        inside, since = event.inside_boundary, at
    
    if inside:
        inside_seconds += max(0.0, (end - since).total_seconds())
    total = (end - start).total_seconds()
    result.percentage = 100 * inside_seconds / total if total > 0 else 100.0 * inside
    return result


def _average(values: list[float]) -> float:
    return round(sum(values) / len(values), 1) if values else 0.0


class Statistics:
    """Loads what the reports need once, then answers questions about it."""
    
    @classmethod
    async def load(
        cls,
        db: AsyncSession,
        event_id: Optional[UUID] = None,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> "Statistics":
        """Sessions that have started, newest first, narrowed by the filters."""
        self = cls()
        self.now = datetime.now(timezone.utc)
        
        sessions = (await db.execute(select(Session).order_by(Session.start_time.desc()))).scalars().all()
        if event_id:
            sessions = [s for s in sessions if s.id == event_id]
            if not sessions:
                raise HTTPException(404, detail={"code": "EVENT_NOT_FOUND", "message": "Event not found"})
        self.sessions = [
            s for s in sessions
            if _utc(s.start_time) <= self.now
            and (from_date is None or _utc(s.start_time) >= _utc(from_date))
            and (to_date is None or _utc(s.start_time) <= _utc(to_date))
        ]
        started = {s.id: s for s in self.sessions}
        
        self.members = (await db.execute(
            select(User).where(User.role == UserRole.MEMBER).order_by(User.full_name)
        )).scalars().all()
        all_records = (await db.execute(
            select(AttendanceRecord).where(AttendanceRecord.final_status != AttendanceStatus.REJECTED)
        )).scalars().all()
        self.records = [r for r in all_records if r.session_id in started]
        
        # Somebody who attended was a member by then, whenever their account was made
        self.member_since = {m.id: _utc(m.created_at) for m in self.members}
        for record in all_records:
            if record.member_id in self.member_since:
                self.member_since[record.member_id] = min(
                    self.member_since[record.member_id], _utc(record.check_in_time))
        
        record_ids = {r.id for r in self.records}
        events = defaultdict(list)
        for event in (await db.execute(select(PresenceEvent))).scalars():
            if event.attendance_id in record_ids:
                events[event.attendance_id].append(event)
        self.presence = {}
        for record in self.records:
            session_end = min(_utc(started[record.session_id].end_time), self.now)
            end = record.check_out_time or max(session_end, _utc(record.check_in_time))
            self.presence[record.id] = measure_presence(events[record.id], record.check_in_time, end)
        
        self.tickets = [
            t for t in (await db.execute(select(EmergencyTicket))).scalars()
            if t.attendance_id in record_ids
        ]
        # (member, session) of every finished activity
        verified = (await db.execute(
            select(ActivityAssignment.user_id, Activity.session_id)
            .join(Activity, ActivityAssignment.activity_id == Activity.id)
            .where(ActivityAssignment.status == AssignmentStatus.VERIFIED)
        )).all()
        narrowed = event_id or from_date or to_date
        self.finished = [(user, session) for user, session in verified
                         if session in started or not narrowed]
        return self
    
    def _expected(self, session: Session) -> set[UUID]:
        """Everybody who was a member by the end: there is no sign-up for a session."""
        end = _utc(session.end_time)
        attended = {r.member_id for r in self.records if r.session_id == session.id}
        return attended | {m for m, since in self.member_since.items() if since <= end}
    
    def events(self) -> list[dict]:
        rows = []
        for session in self.sessions:
            records = [r for r in self.records if r.session_id == session.id]
            rows.append({
                "event_id": str(session.id),
                "event_name": session.title,
                "registered_volunteers": len(self._expected(session)),
                "checked_in": len(records),
                "checked_out": sum(1 for r in records if r.checked_out),
                "presence_rate": _average([self.presence[r.id].percentage for r in records]),
                "activities_completed": sum(1 for _, s in self.finished if s == session.id),
            })
        return rows
    
    def attendance(self) -> dict:
        expected = {s.id: len(self._expected(s)) for s in self.sessions}
        closed = {s.id for s in self.sessions if compute_session_status(s) == SessionStatus.CLOSED}
        return {
            "total_registered": sum(expected.values()),
            "checked_in": len(self.records),
            "checked_out": sum(1 for r in self.records if r.checked_out),
            # Nobody is absent while they can still arrive
            "absent": sum(expected[s] for s in closed)
            - sum(1 for r in self.records if r.session_id in closed),
            "pending_verification": sum(
                1 for r in self.records if r.final_status == AttendanceStatus.PENDING_VERIFICATION),
        }
    
    def presence_summary(self, session_id: Optional[UUID] = None) -> dict:
        records = [r for r in self.records if session_id is None or r.session_id == session_id]
        measured = [self.presence[r.id] for r in records]
        ids = {r.id for r in records}
        return {
            "volunteers_monitored": len(records),
            "boundary_exits": sum(p.exits for p in measured),
            "successful_returns": sum(p.returns for p in measured),
            "emergency_requests": sum(1 for t in self.tickets if t.attendance_id in ids),
            "average_presence_percentage": _average([p.percentage for p in measured]),
        }
    
    def volunteers(self, user_id: Optional[UUID] = None) -> list[dict]:
        rows = []
        for member in self.members:
            if user_id and member.id != user_id:
                continue
            records = [r for r in self.records if r.member_id == member.id]
            rows.append({
                "user_id": str(member.id),
                "name": member.full_name,
                "events_attended": len({r.session_id for r in records}),
                "check_in_count": len(records),
                "check_out_count": sum(1 for r in records if r.checked_out),
                "boundary_exits": sum(self.presence[r.id].exits for r in records),
                "emergency_requests": sum(1 for t in self.tickets if t.user_id == member.id),
                "completed_activities": sum(1 for user, _ in self.finished if user == member.id),
                "block_status": "NONE",  # blocking members is not implemented yet
            })
        return rows


def _safe_cell(value):
    """Stop a name such as `=HYPERLINK(...)` from running as a spreadsheet formula."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def export_table(statistics: Statistics, report: str) -> list[list]:
    """The report as a header row followed by its data rows."""
    if report == "EVENTS":
        columns = {
            "event_name": "Session", "registered_volunteers": "Members", "checked_in": "Checked in",
            "checked_out": "Checked out", "presence_rate": "Time on site (%)",
            "activities_completed": "Activities completed",
        }
        rows = statistics.events()
    elif report == "VOLUNTEERS":
        columns = {
            "name": "Name", "events_attended": "Sessions attended", "check_in_count": "Check-ins",
            "check_out_count": "Check-outs", "boundary_exits": "Boundary exits",
            "emergency_requests": "Emergency requests", "completed_activities": "Activities completed",
        }
        rows = statistics.volunteers()
    else:
        columns = {
            "event_name": "Session", "volunteers_monitored": "Monitored",
            "boundary_exits": "Boundary exits", "successful_returns": "Returns",
            "emergency_requests": "Emergency requests",
            "average_presence_percentage": "Average time on site (%)",
        }
        rows = [{"event_name": s.title, **statistics.presence_summary(s.id)} for s in statistics.sessions]
    return [list(columns.values())] + [[_safe_cell(row[key]) for key in columns] for row in rows]


def to_csv(table: list[list]) -> bytes:
    output = StringIO()
    csv.writer(output).writerows(table)
    # The byte-order mark makes Excel read names in any language correctly
    return output.getvalue().encode("utf-8-sig")


def to_xlsx(table: list[list], title: str) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = title
    for row in table:
        sheet.append(row)
    for index, cell in enumerate(sheet[1]):
        cell.font = Font(bold=True)
        width = max(len(str(row[index])) for row in table)
        sheet.column_dimensions[cell.column_letter].width = min(width + 2, 50)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
