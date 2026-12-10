# enhancements.md — Suggested Changes & Deferred Ideas

> When an AI agent (Claude Code, Kiro) or a developer notices a better approach, a missing
> feature, or a piece of Phase 2+ scope while working in Phase 1, it goes **here**, not directly
> into the code. This keeps agents from silently expanding scope or changing architecture
> decisions mid-flight. A developer reviews this list and marks entries Accepted/Rejected/Deferred.

## How to add an entry

Append a new row to the table below (don't rewrite history). Keep the suggestion itself to 1-2
sentences — put longer reasoning in the Rationale column.

| Date | Suggested by | Area | Suggestion | Rationale | Status |
|---|---|---|---|---|---|
| 2026-07-20 | Claude (docs setup) | Backend | Add `check-out` + duration calculation | Full Working Book workflow includes it, but Pitch slide 8 scopes it to Phase 2 | Deferred — Phase 2 |
| 2026-07-20 | Claude (docs setup) | Backend | Add left-venue / returned presence monitoring | Requires periodic location polling, out of Phase 1's single check-in scope | Deferred — Phase 2 |
| 2026-07-20 | Claude (docs setup) | Backend | Add activity submission + reviewer approval flow | Depends on sessions/attendance being stable first (Working Book §7) | Deferred — Phase 3 |
| 2026-07-20 | Claude (docs setup) | Backend | Add offline check-in queue/sync | Needs a working online flow first; adds significant complexity for two new devs | Deferred — Phase 4 |
| 2026-07-20 | Claude (docs setup) | Backend | Add full audit log table (append-only action history) | Rulebook requires it eventually, but Phase 1 already gets minimal traceability via `created_at`/`check_in_time` fields | Deferred — Phase 4 |
| 2026-07-20 | Claude (docs setup) | Backend | Add correction/dispute request workflow | Depends on there being real attendance data to dispute first | Deferred — Phase 4 |
| 2026-07-20 | Claude (docs setup) | Product | Consider adding face-matching to photo evidence | Rulebook §7.2 explicitly says this "must remain subject to consent, legal review, bias testing and human oversight" — not a Phase 1 or even a lightweight decision | Deferred — needs separate legal/product review before any phase |
| 2026-07-20 | Claude (docs setup) | Frontend | Consider adding Flutter mobile client | Explicitly deferred per project decision — web-first for now | Deferred — later phase |
| 2026-10-29 | Kiro (My Activities Fix) | Backend / Frontend | Add GET /attendance/current-session endpoint | Enables automatic active session detection for My Activities workflow; backend authoritative | Accepted |
| 2026-10-29 | Kiro (My Activities Fix) | Backend / Frontend | Add GET /attendance/current-session endpoint | Enables automatic active session detection for My Activities workflow without URL query parameters; backend authoritative about session membership | Accepted |

## Status definitions

| Status | Meaning |
|---|---|
| Proposed | Just logged, not yet reviewed |
| Accepted | Approved — move into `development_roadmap.md` under the right phase |
| Rejected | Reviewed and declined — keep the row so it isn't re-suggested without context |
| Deferred — Phase N | Good idea, correct idea even, just not now |


Future Enhancement

Volunteer Progress Tracking

Description:
Allow members to create multiple progress updates while completing an assigned activity.

Potential Features:
- Progress timeline
- Progress journal
- Intermediate status updates
- Progress comments
- Progress-specific evidence
- Administrator progress monitoring
- Real-time activity tracking

Reason Deferred:
Not required for the current volunteer management workflow.
Can be introduced in a future version if operational requirements evolve.


---

## THREE CRITICAL ISSUES — API CONTRACT CHANGES REQUIRED

These issues were discovered during integration testing and require API contract modifications or new endpoint implementations.

### ISSUE 2 — Activity History Endpoints (Missing Backend Implementation)

**Date:** 2026-08-11  
**Suggested by:** Kiro (Integration Testing)  
**Area:** Backend API  
**Status:** ⏸️ **BLOCKED — Awaiting Approval**

**Problem:**
The API Contract (`API_contract.md`) documents Activity History endpoints, but they are **NOT implemented** in the backend:
- `GET /activity/me` — Member's own activity history
- `GET /activity/{user_id}` — Admin viewing member's history
- `GET /activity/attendance/{attendanceId}` — Attendance-specific history

Frontend calls these endpoints (correctly per documentation), but receives **HTTP 404 Not Found** because no `/activity` router is registered in `backend/app/main.py`.

**Proposed Implementation:**

1. **Create** `backend/app/api/history.py` (or `activity_history.py`):
   ```python
   @router.get("/activity/me", response_model=ActivityHistoryResponse)
   async def get_my_activity_history(
       skip: int = Query(0, ge=0),
       limit: int = Query(20, ge=1, le=100),
       filter_action: Optional[str] = Query(None),
       filter_date_from: Optional[str] = Query(None),
       filter_date_to: Optional[str] = Query(None),
       current_user: User = Depends(get_current_user),
       db: AsyncSession = Depends(get_db)
   ):
       """Retrieve authenticated member's complete activity history."""
       return await history_service.get_member_history(
           user_id=current_user.id,
           db=db,
           skip=skip,
           limit=limit,
           filter_action=filter_action,
           filter_date_from=filter_date_from,
           filter_date_to=filter_date_to
       )

   @router.get("/activity/{user_id}", response_model=ActivityHistoryResponse)
   async def get_user_activity_history(
       user_id: UUID,
       skip: int = Query(0, ge=0),
       limit: int = Query(20, ge=1, le=100),
       current_user: User = Depends(require_admin),
       db: AsyncSession = Depends(get_db)
   ):
       """Retrieve another member's activity history (admin only)."""
       return await history_service.get_member_history(
           user_id=user_id,
           db=db,
           skip=skip,
           limit=limit
       )

   @router.get("/activity/attendance/{attendanceId}", response_model=ActivityHistoryResponse)
   async def get_attendance_activity_history(
       attendanceId: UUID,
       skip: int = Query(0, ge=0),
       limit: int = Query(20, ge=1, le=100),
       current_user: User = Depends(get_current_user),
       db: AsyncSession = Depends(get_db)
   ):
       """Retrieve activity history for a specific attendance record."""
       return await history_service.get_attendance_history(
           attendance_id=attendanceId,
           db=db,
           skip=skip,
           limit=limit,
           requesting_user_id=current_user.id,
           requesting_user_role=current_user.role
       )
   ```

2. **Create** `backend/app/services/history_service.py`:
   - Query activity audit log from database
   - Support pagination (skip, limit)
   - Support filtering (action type, date range)
   - Enforce authorization (members see own history, admins see all)

3. **Register** router in `backend/app/main.py`:
   ```python
   app.include_router(history.router, tags=["Activity History"])
   ```

4. **Clarify** in `API_contract.md` that these endpoints are now implemented

**Frontend Changes Required:** NONE — Frontend already calls the correct documented endpoints.

**Acceptance Criteria:**
- ✅ Volunteer → Activity History loads successfully without 404
- ✅ If no history records exist, show empty state (not "Failed to load history")
- ✅ Pagination and filtering work correctly
- ✅ Admin can view member's history via `/activity/{user_id}`
- ✅ Member can view own history via `/activity/me`

**Rationale:**
The API contract documents these endpoints as part of the audit trail feature. The frontend was implemented according to the contract, but the backend implementation is missing. This creates a contract violation that blocks a documented feature.

---

### ISSUE 3 — Activity Volunteer Selection Workflow (API Behavior Change)

**Date:** 2026-08-11  
**Suggested by:** Kiro (Integration Testing)  
**Area:** Backend API + Frontend  
**Status:** ⏸️ **BLOCKED — Awaiting Approval**

**Problem:**
The system currently implements **ADMIN-ASSIGNMENT ONLY** workflow:
1. Admin creates activity
2. Admin assigns activity to specific members
3. Members see ONLY assigned activities in `GET /activities`

User has confirmed **VOLUNTEER SELECTION** workflow is required:
1. Admin creates and publishes activity
2. **Volunteers browse ALL published activities** (not just assigned)
3. **Volunteers select/apply for activities** they want to do
4. (Optional) Admin approves volunteer selection

**Current Behavior:**
- `GET /activities` (member role) → Returns ONLY activities with existing assignments
- Published activities with NO assignments → **NOT VISIBLE** to volunteers
- Result: Volunteers cannot see/select published activities

**Proposed Solution:**

**Backend Changes:**

1. **Modify** `backend/app/services/activity_service.py` → `list_activities()`:
   ```python
   async def list_activities(
       db: AsyncSession,
       user_id: UUID,
       user_role: str,
       session_id: Optional[UUID] = None,
       include_published: bool = False  # ← NEW PARAMETER
   ) -> List[Activity]:
       """
       List activities (filtered by role and session).
       
       Args:
           include_published: If True (member only), include all PUBLISHED activities
                             in addition to assigned activities.
       """
       # Build base query
       query = select(Activity)
       
       # Apply role-based filtering
       if user_role == "admin":
           # Admin sees all activities they created
           query = query.where(Activity.created_by == user_id)
       elif user_role == "member":
           if include_published:
               # Member sees ALL PUBLISHED activities (for volunteer selection)
               query = query.where(Activity.status == ActivityStatus.PUBLISHED)
           else:
               # Member sees only assigned activities (existing behavior)
               query = (
                   select(Activity)
                   .join(ActivityAssignment, ActivityAssignment.activity_id == Activity.id)
                   .where(ActivityAssignment.user_id == user_id)
               )
       
       # Apply optional session filter
       if session_id is not None:
           query = query.where(Activity.session_id == session_id)
       
       # Order by creation date (newest first)
       query = query.order_by(Activity.created_at.desc())
       
       # Execute query
       result = await db.execute(query)
       activities = result.scalars().all()
       
       return list(activities)
   ```

2. **Modify** `backend/app/api/activities.py` → `list_activities()`:
   ```python
   @router.get("", response_model=List[ActivityRead])
   async def list_activities(
       session_id: Optional[UUID] = Query(None),
       include_published: bool = Query(False, description="Include all published activities (members only)"),
       current_user = Depends(get_current_user),
       db: AsyncSession = Depends(get_db)
   ):
       """List activities (role-based filtering)."""
       activities = await activity_service.list_activities(
           db, current_user.id, current_user.role, session_id, include_published
       )
       return activities
   ```

3. **Document** in `API_contract.md`:
   ```markdown
   ### GET /activities
   
   **Query Parameters:**
   - `session_id` (uuid, optional) — Filter by session
   - `include_published` (boolean, optional, default: false) — For members: include all published activities (volunteer browsing mode)
   
   **Behavior:**
   - Admin: Returns all activities created by the admin
   - Member (include_published=false): Returns only assigned activities
   - Member (include_published=true): Returns ALL published activities (for volunteer selection)
   ```

**Frontend Changes:**

1. **Create** new hook: `src/hooks/use-published-activities.ts`:
   ```typescript
   export function usePublishedActivities(): UseQueryResult<Activity[], Error> {
     return useQuery({
       queryKey: ['published-activities'],
       queryFn: async () => {
         const { data } = await api.get<Activity[]>('/activities', {
           params: { include_published: true }
         })
         return data
       },
       staleTime: 30_000,
       gcTime: 5 * 60_000,
       retry: 2,
     })
   }
   ```

2. **Modify** `src/pages/member/MemberActivitiesPage.tsx`:
   - Add two tabs: "My Activities" (assigned) and "Browse Activities" (published)
   - Use `useMemberActivities()` for "My Activities" tab
   - Use `usePublishedActivities()` for "Browse Activities" tab

3. **Add** volunteer selection UI:
   - "Apply" or "Select" button on published activities
   - (Future) Admin approval workflow for volunteer applications

**Alternative Approach:**
If modifying the existing endpoint is not preferred, create a new dedicated endpoint:
- `GET /activities/published` — Returns all published activities for volunteer browsing
- Requires new route registration
- Keeps `GET /activities` behavior unchanged

**Acceptance Criteria:**
- ✅ Admin can create and publish activities with `session_id = null`
- ✅ Published activities appear in volunteer's "Browse Activities" tab
- ✅ Volunteers can view details of published activities
- ✅ Volunteers can apply/select activities (future feature)
- ✅ Assigned activities still appear in "My Activities" tab
- ✅ No impact on admin activity list
- ✅ Backend tests pass (93/93)

**Rationale:**
The current implementation only supports an admin-driven assignment workflow where volunteers passively wait for assignments. The user has confirmed that volunteers should be able to browse and select activities proactively. This requires exposing published activities to members, not just activities they've already been assigned to.

The proposed solution adds a query parameter to the existing endpoint rather than creating a new endpoint, minimizing API surface area. The default behavior (include_published=false) preserves backward compatibility for any existing assignment-only workflows.

---

---

## Phase 4 Deferred / Future Enhancements

| Date | Suggested by | Area | Suggestion | Rationale | Status |
|---|---|---|---|---|---|
| 2026-09-06 | Project documentation review | Product | Add a dedicated task-management feature for creating, organizing, assigning, tracking, and managing tasks beyond the current activity-assignment workflow | The current Activity Layer provides assignment and progress workflows, but a broader task-management system would introduce additional product scope and should be considered separately | Deferred — future enhancement |
| 2026-09-06 | Project documentation review | Security | Add advanced spoofing analysis using additional reliable platform/device signals | Phase 4 only defines supported suspicious-activity and spoofing signals; stronger detection requires further platform capability, validation, and security review | Deferred — future enhancement |
| 2026-09-06 | Project documentation review | Operations | Add advanced backup automation and recovery orchestration beyond the documented backup and verification workflow | Phase 4 establishes verified recovery points and administrator-controlled recovery; more advanced automation can be evaluated after production experience | Deferred — future enhancement |
| 2026-09-06 | Project documentation review | Operations | Add expanded production observability such as advanced metrics, dashboards, and alerting | Phase 4 establishes operational monitoring and production verification, while more extensive observability can be introduced based on real operational requirements | Deferred — future enhancement |
