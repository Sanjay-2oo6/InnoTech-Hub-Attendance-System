/**
 * Activity History types — per API_contract.md → Activity History.
 *
 * Activity is a READ-ONLY audit log of volunteer actions.
 * This is NOT task management; it's historical tracking.
 *
 * Action types include: CHECK_IN, CHECK_OUT, LEFT, RETURNED,
 * EMERGENCY_TICKET_CREATED, ACTIVITY_ASSIGNED, ACTIVITY_COMPLETED, etc.
 */

/**
 * Activity action types (per contract activity history).
 * Represents what action a volunteer took or what event occurred.
 */
export type ActivityAction =
  | 'CHECK_IN'
  | 'CHECK_OUT'
  | 'LEFT'
  | 'RETURNED'
  | 'EMERGENCY_TICKET_CREATED'
  | 'EMERGENCY_TICKET_APPROVED'
  | 'EMERGENCY_TICKET_REJECTED'
  | 'ACTIVITY_ASSIGNED'
  | 'ACTIVITY_COMPLETED'
  | 'LOCATION_UPDATE'
  | 'PRESENCE_UPDATE'
  | 'UNKNOWN'

/**
 * Single activity history record.
 * Represents one action or event in a volunteer's history.
 *
 * Per backend schema (ActivityHistoryRead):
 * - id: unique identifier (UUID)
 * - user_id: volunteer who performed the action
 * - event_id: associated session (optional)
 * - attendance_id: associated attendance record (optional)
 * - category: classification (ATTENDANCE, ACTIVITY, EMERGENCY, etc.)
 * - activity_type: specific action type (CHECK_IN, ASSIGNED, etc.)
 * - title: human-readable event title
 * - description: event description
 * - extra_data: additional context (optional dict)
 * - created_at: when the event occurred (ISO 8601)
 */
export interface ActivityHistoryItem {
  id: string
  user_id: string
  event_id?: string
  attendance_id?: string
  category: string // HistoryCategory enum from backend
  activity_type: string // ActivityType enum from backend
  title: string
  description: string
  extra_data?: Record<string, unknown> // Additional context
  created_at: string // ISO 8601
  
  // Deprecated fields (kept for backward compatibility, will be removed)
  /** @deprecated Use created_at instead */
  timestamp?: string
  /** @deprecated Use activity_type instead */
  action?: ActivityAction | string
  /** @deprecated Use event_id instead */
  session_id?: string
  /** @deprecated Use title instead */
  session_title?: string
  /** @deprecated Use extra_data instead */
  details?: Record<string, unknown>
  /** @deprecated Use extra_data.activity_title instead */
  activity_title?: string
  /** @deprecated Use extra_data.metadata instead */
  metadata?: Record<string, unknown>
}

/**
 * Activity history response (paginated list).
 * GET /activity/me, GET /activity/{user_id}, GET /activity/attendance/{attendanceId}
 * all return this type.
 */
export interface ActivityHistoryResponse {
  items: ActivityHistoryItem[]
  total: number
  page: number
  page_size: number
}

/**
 * Activity history filters for querying.
 */
export interface ActivityHistoryFilters {
  skip?: number
  limit?: number
  filter_action?: string
  filter_date_from?: string
  filter_date_to?: string
  sort_by?: 'timestamp' | 'action'
  sort_order?: 'asc' | 'desc'
}

// ============================================================================
// ACTIVITY MANAGEMENT TYPES (Phase 3 — Milestone 12)
// ============================================================================

/**
 * Activity lifecycle status.
 * Defines the state an activity can be in through its lifecycle.
 */
export type ActivityStatus = 'DRAFT' | 'PUBLISHED' | 'CANCELLED' | 'ARCHIVED'

/**
 * Activity priority level.
 * Backend expects uppercase: LOW, MEDIUM, HIGH, CRITICAL per API_contract.md
 */
export type ActivityPriority = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'

/**
 * Activity category classification.
 */
export type ActivityCategory =
  | 'training'
  | 'community_service'
  | 'event_support'
  | 'administrative'
  | 'other'

/**
 * Assignment status for a volunteer assigned to an activity.
 * Per API Contract § Assignment Status.
 */
export type AssignmentStatus = 'ASSIGNED' | 'IN_PROGRESS' | 'UNDER_REVIEW' | 'VERIFIED' | 'NEEDS_CHANGES'

/**
 * Progress status for activity completion tracking.
 */
export type ProgressStatus = 'not_started' | 'in_progress' | 'blocked' | 'completed'

/**
 * Evidence type classifications.
 */
export type EvidenceType = 'document' | 'photo' | 'video' | 'attendance' | 'certification'

/**
 * Review decision outcomes. Per API Contract § Review Decision.
 * The assignment's main status field (AssignmentStatus) carries the full lifecycle;
 * this type is used only for Review records and the review_status field on Assignment.
 */
export type ReviewStatus = 'VERIFIED' | 'NEEDS_CHANGES'

/**
 * Submission status for activity assignments.
 */
export type SubmissionStatus = 'not_submitted' | 'submitted' | 'verified'

/**
 * Activity assignment record.
 * Links a volunteer to an activity with status and timeline.
 */
export interface Assignment {
  id: string
  activity_id: string
  assigned_to_user_id: string
  assigned_to_name: string
  assigned_by_user_id: string
  assigned_by_name: string
  status: AssignmentStatus
  assigned_date: string // ISO 8601
  start_date?: string // ISO 8601
  due_date?: string // ISO 8601 - from activity
  completion_date?: string // ISO 8601
  notes?: string
  admin_notes?: string // Notes from admin to member
  hours_estimated?: number
  hours_completed?: number
  // Submission & Review fields (Milestone 16)
  submission_date?: string // ISO 8601, when member submitted
  review_status?: ReviewStatus
  admin_remarks?: string // Admin feedback on submission/review
  revision_required_by?: string // ISO 8601, deadline to resubmit if needs_revision
  verified_date?: string // ISO 8601, when marked as verified
  verified_by_user_id?: string // Admin who verified
  verified_by_name?: string // Admin name
  // Member view fields (optional, populated from activity)
  activity_title?: string
  activity_category?: ActivityCategory
  activity_priority?: ActivityPriority
}

/**
 * Activity progress tracking record.
 * Tracks the progress of an activity toward completion.
 * 
 * Per API Contract: Activity Execution section
 * GET /assignments/{assignmentId}/progress returns items array
 * POST /assignments/{assignmentId}/progress creates progress update
 */
export interface Progress {
  progress_id: string
  title: string
  description: string
  created_at: string // ISO 8601
}

/**
 * Evidence submission for activity completion.
 * Proves that work was done or requirements met.
 */
export interface Evidence {
  id: string
  activity_id: string
  type: EvidenceType
  title: string
  description?: string
  url?: string // File/document URL
  file_name?: string
  submitted_by_user_id: string
  submitted_by_name: string
  submitted_date: string // ISO 8601
  metadata?: {
    file_size_bytes?: number
    mime_type?: string
    [key: string]: unknown
  }
}

/**
 * Review record for submitted evidence or activity.
 * Approval/rejection of activity submissions (Milestone 16).
 */
export interface Review {
  id: string
  activity_id: string
  assignment_id: string // Which member's submission
  reviewed_by_user_id: string
  reviewed_by_name: string
  status: ReviewStatus
  reviewed_date: string // ISO 8601
  remarks?: string // Detailed admin feedback
  evidence_ids?: string[] // Evidence being reviewed
  revision_required_by?: string // ISO 8601 deadline for resubmission
  verified_date?: string // ISO 8601, when verified
  previous_reviews?: Review[] // Review history for resubmissions
}

/**
 * Activity template detail returned by GET /activity-templates/{templateId}.
 * Per API Contract: template has name, event_type, and activities array.
 */
export interface ActivityTemplate {
  template_id: string
  name: string
  event_type: string
  activities: Array<{
    title: string
    category: string
    priority: string
  }>
}

/**
 * Activity template list item returned by GET /activity-templates.
 * In the list response, activities is a count (number), not an array.
 */
export interface ActivityTemplateListItem {
  template_id: string
  name: string
  event_type: string
  activities: number
  created_at: string // ISO 8601
}

/**
 * Full Activity record with all related data.
 * Main entity for activity management.
 */
export interface Activity {
  id: string
  title: string
  description: string
  category: ActivityCategory
  priority: ActivityPriority
  status: ActivityStatus
  session_id?: string  // Backend: session association (optional)
  session_title?: string  // Backend: session name for display (NEW)
  event_id?: string // Associated event (optional)
  event_title?: string
  template_id?: string // From which template (if any)
  created_by_user_id: string
  created_by_name: string
  created_date: string // ISO 8601
  published_date?: string // ISO 8601
  start_date?: string // ISO 8601
  due_date?: string // ISO 8601
  completed_date?: string // ISO 8601
  estimated_hours?: number
  actual_hours?: number
  instructions?: string
  success_criteria?: string[]
  assignments?: Assignment[]
  progress?: Progress
  evidence?: Evidence[]
  reviews?: Review[]
  metadata?: {
    [key: string]: unknown
  }
}

/**
 * Activity list item (lighter version for list display).
 */
export interface ActivityListItem {
  id: string
  title: string
  category: ActivityCategory
  priority: ActivityPriority
  status: ActivityStatus
  session_id?: string
  session_title?: string
  event_id?: string
  event_title?: string
  created_by_name: string
  created_date: string
  due_date?: string
  assignment_count: number
  progress_percent?: number
}

/**
 * Create activity request payload.
 * Matches backend ActivityCreate schema (backend/app/schemas/activity.py):
 * - session_id (not event_id)
 * - title, description, category, priority
 * - optional schedule, estimated hours and instructions
 */
export interface CreateActivityRequest {
  session_id?: string  // Backend expects session_id (optional UUID)
  title: string
  description?: string  // Backend expects optional string
  category: string  // Backend expects required string
  priority: ActivityPriority  // Backend expects uppercase: LOW|MEDIUM|HIGH|CRITICAL
  start_date?: string | null  // YYYY-MM-DD
  due_date?: string | null  // YYYY-MM-DD
  estimated_hours?: number | null
  instructions?: string | null
}

/**
 * Update activity request payload. Omitted fields are left unchanged; null
 * clears a date, the hours or the instructions.
 */
export type UpdateActivityRequest = Partial<Omit<CreateActivityRequest, 'session_id'>>

/**
 * Publish activity request (move from draft to published).
 */
export interface PublishActivityRequest {
  publish_date?: string // ISO 8601, defaults to now
}

/**
 * Archive activity request (move to archived status).
 */
export interface ArchiveActivityRequest {
  reason?: string
}

/**
 * Cancel activity request.
 */
export interface CancelActivityRequest {
  reason: string
}

/**
 * Progress update payload for member progress submissions.
 * Submitted by members to track their work on an activity.
 * 
 * Per API Contract: POST /assignments/{assignmentId}/progress
 * Request body: { title, description }
 */
export interface ProgressUpdatePayload {
  title: string
  description: string
}

/**
 * Activity list response with pagination.
 */
export interface ActivityListResponse {
  items: ActivityListItem[]
  total: number
  skip: number
  limit: number
}

/**
 * Activity filters for list queries.
 */
export interface ActivityFilters {
  skip?: number
  limit?: number
  status?: ActivityStatus[]
  priority?: ActivityPriority[]
  category?: ActivityCategory[]
  event_id?: string
  created_by?: string
  search?: string // Search in title/description
  sort_by?: 'created_date' | 'due_date' | 'title'
  sort_order?: 'asc' | 'desc'
}

// ============================================================================
// MEMBER ASSIGNMENT TYPES (Phase 3 — Milestone 13)
// ============================================================================

/**
 * Member's view of an assignment (simplified).
 * Returned to member to show their assignments.
 */
export interface MemberAssignmentView {
  id: string
  activity_id: string
  activity_title?: string // May be populated from API activity relationship
  activity_category?: ActivityCategory
  activity_priority?: ActivityPriority
  status: AssignmentStatus
  assigned_date: string // ISO 8601
  start_date?: string // ISO 8601
  due_date?: string // ISO 8601 (from activity)
  hours_estimated?: number
  hours_completed?: number
  notes?: string
  admin_notes?: string
}

/**
 * Member assignment list item from GET /assignments/me.
 * Per API Contract: 6-field response per assignment in the list.
 */
export interface MemberAssignmentListItem {
  assignment_id: string
  activity_id: string
  title: string
  priority: string
  status: AssignmentStatus
  due_time?: string // ISO 8601
}

/**
 * Assignment conflict information.
 * Returned when checking if a member can be assigned.
 * 
 * @deprecated This type is for an endpoint NOT in the API Contract and will be removed.
 * The API Contract does not support GET /activities/{id}/check-conflicts.
 */
export interface AssignmentConflict {
  has_conflict: boolean
  reason?: string // Human-readable conflict reason
  details?: {
    assignment_id?: string
    existing_status?: string
    conflicting_activity?: string
    conflicting_dates?: string[]
    current_activity_status?: string
    [key: string]: unknown
  }
}

/**
 * Assignment filters for member queries.
 */
export interface AssignmentFilters {
  status?: AssignmentStatus[]
  skip?: number
  limit?: number
  sort_by?: 'assigned_date' | 'due_date' | 'title'
  sort_order?: 'asc' | 'desc'
}

// ============================================================================
// TEMPLATE MANAGEMENT TYPES (Phase 3 — Module 13)
// ============================================================================

/**
 * Create template request payload.
 * Per API Contract: POST /activity-templates body.
 */
export interface CreateTemplateRequest {
  name: string
  event_type: string
  items: Array<{
    title: string
    category: string
    priority: string
    display_order: number
  }>
}

/**
 * Update template request payload.
 * Per API Contract: PATCH /activity-templates/{templateId} body.
 */
export interface UpdateTemplateRequest {
  name?: string
  event_type?: string
}

/**
 * Template filters for GET /activity-templates.
 * Per API Contract: filters are event_type, category, status.
 */
export interface TemplateFilters {
  event_type?: string
  category?: string
  status?: string
}

/**
 * Apply template request payload.
 * Per API Contract: POST /activity-templates/{templateId}/apply body.
 */
export interface ApplyTemplateRequest {
  event_id: string
}

// ============================================================================
// REVIEW WORKFLOW TYPES (Module 12 — API Contract)
// ============================================================================

/**
 * Pending review item returned by GET /reviews/pending.
 * Represents a submission awaiting administrator review.
 */
export interface PendingReviewItem {
  assignment_id: string
  activity_title: string
  member_name: string
  submitted_at: string // ISO 8601
  priority: string
}

/**
 * Review submission detail returned by GET /reviews/{assignmentId}.
 * Full submission record for a single assignment under review.
 */
export interface ReviewDetail {
  assignment_id: string
  activity: {
    title: string
    category: string
  }
  evidence: unknown[]
  submitted_at: string // ISO 8601
}

/**
 * Review history item returned by GET /reviews/history.
 * Represents a single completed review action in the audit trail.
 */
export interface ReviewHistoryItem {
  assignment_id: string
  member_name: string
  review_status: ReviewStatus
  reviewed_at: string // ISO 8601
}

// ============================================================================
// REPORTING TYPES (Phase 3 — Milestone 17)
// ============================================================================

/**
 * Report type enumeration.
 */
export type ReportType = 'completion' | 'performance' | 'member_summary' | 'trend'

/**
 * Report status.
 */
export type ReportStatus = 'generating' | 'ready' | 'failed'

/**
 * Report format.
 */
export type ReportFormat = 'pdf' | 'csv' | 'xlsx'

/**
 * Report metadata and availability.
 */
export interface Report {
  id: string
  type: ReportType
  generated_date: string // ISO 8601
  generated_by_user_id: string
  generated_by_name?: string
  status: ReportStatus
  error_message?: string
  formats_available: ReportFormat[]
  expires_at?: string // ISO 8601
  metadata?: {
    activity_count?: number
    completion_rate?: number
    [key: string]: unknown
  }
}

/**
 * Report generation request.
 */
export interface GenerateReportRequest {
  type: ReportType
  format?: ReportFormat
  options?: {
    date_from?: string // ISO 8601
    date_to?: string // ISO 8601
    category?: ActivityCategory
    priority?: ActivityPriority
    [key: string]: unknown
  }
}

/**
 * Report list response with pagination.
 */
export interface ReportListResponse {
  items: Report[]
  total: number
  skip: number
  limit: number
}

