/**
 * Activity Management Service — Phase 3 Milestone 12
 *
 * Provides API integration for activity lifecycle management including:
 * - Activity CRUD operations
 * - Assignment management
 * - Progress tracking
 * - Evidence submission and review
 * - Activity templates
 * - Lifecycle transitions (publish, cancel, archive)
 *
 * Note: Backend must provide these endpoints and enforce authorization.
 * Frontend will never determine transitions independently.
 */

import { api } from '@/lib/api'
import { logger } from '@/lib/logger'
import type {
  Activity,
  CreateActivityRequest,
  UpdateActivityRequest,
  PublishActivityRequest,
  ArchiveActivityRequest,
  CancelActivityRequest,
  ProgressUpdatePayload,
  ActivityFilters,
  Assignment,
  AssignmentStatus,
  Progress,
  Review,
  ReviewStatus,
  ActivityTemplate,
  ActivityTemplateListItem,
  ActivityListResponse,
  PendingReviewItem,
  ReviewDetail,
  ReviewHistoryItem,
  MemberAssignmentListItem,
} from '@/types/activity'

export const activityManagementService = {
  // ========================================================================
  // ACTIVITY CRUD OPERATIONS
  // ========================================================================

  /**
   * GET /activities
   * List all activities with optional filtering and pagination.
   * Filtered by user role: admins see all, members see assigned activities.
   *
   * Backend returns a bare array: List[ActivityRead] → [{...}, {...}]
   * Frontend expects pagination envelope: { items: [...], total, skip, limit }
   * This wrapper transforms the bare array into the expected shape.
   *
   * @param filters - Query filters and pagination
   * @returns Paginated list of activities
   */
  async listActivities(filters?: ActivityFilters): Promise<ActivityListResponse> {
    const { data } = await api.get<
      Array<Activity & { created_at: string; assignment_count?: number }>
    >('/activities', { params: filters })
    
    // Backend returns bare array - wrap it in pagination envelope
    // Transform Activity[] to ActivityListItem[] by extracting list fields
    const items = data.map((activity) => ({
      id: activity.id,
      title: activity.title,
      category: activity.category,
      priority: activity.priority,
      status: activity.status,
      session_id: activity.session_id,
      session_title: activity.session_title,
      event_id: activity.event_id,
      event_title: activity.event_title,
      created_by_name: activity.created_by_name,
      created_date: activity.created_date ?? activity.created_at,
      due_date: activity.due_date,
      assignment_count: activity.assignment_count ?? 0,
      progress: 0, // Simplified - backend may provide actual progress
    }))

    return {
      items,
      total: data.length,
      skip: filters?.skip ?? 0,
      limit: filters?.limit ?? 10,
    }
  },

  /**
   * GET /activities/{id}
   * Retrieve a single activity with all related data.
   *
   * @param activityId - Activity ID
   * @returns Full activity record
   */
  async getActivity(activityId: string): Promise<Activity> {
    const { data } = await api.get<Activity & { created_at: string }>(`/activities/${activityId}`)
    return { ...data, created_date: data.created_date ?? data.created_at }
  },

  /**
   * POST /activities
   * Create a new activity (admin only).
   *
   * @param request - Activity creation payload
   * @returns Created activity record
   */
  async createActivity(request: CreateActivityRequest): Promise<Activity> {
    const { data } = await api.post<Activity>('/activities', request)
    return data
  },

  /**
   * PATCH /activities/{id}
   * Update an existing activity (admin only).
   *
   * @param activityId - Activity ID
   * @param request - Update payload
   * @returns Updated activity record
   */
  async updateActivity(activityId: string, request: UpdateActivityRequest): Promise<Activity> {
    const { data } = await api.patch<Activity>(`/activities/${activityId}`, request)
    return data
  },

  /**
   * DELETE /activities/{id}
   * Delete an activity (admin only, usually only draft activities).
   *
   * @deprecated This endpoint is NOT in the API Contract and will be removed.
   * The API Contract does not support deleting activities.
   * Use archive or cancel functionality instead.
   *
   * @param activityId - Activity ID
   */
  async deleteActivity(activityId: string): Promise<void> {
    logger.warn('deleteActivity is deprecated - not in API Contract. Use archive or cancel instead.')
    await api.delete(`/activities/${activityId}`)
  },

  // ========================================================================
  // ACTIVITY LIFECYCLE TRANSITIONS
  // ========================================================================

  /**
   * POST /activities/{id}/publish
   * Publish activity from draft to published status.
   * Backend validates the activity is in draft status.
   *
   * @param activityId - Activity ID
   * @param request - Publish payload (optional publish_date)
   * @returns Updated activity with published status
   */
  async publishActivity(
    activityId: string,
    request?: PublishActivityRequest,
  ): Promise<Activity> {
    const { data } = await api.post<Activity>(`/activities/${activityId}/publish`, request || {})
    return data
  },

  /**
   * POST /activities/{id}/cancel
   * Cancel an activity. Backend determines if cancellation is allowed
   * based on current status and running assignments.
   *
   * @param activityId - Activity ID
   * @param request - Cancellation request with reason
   * @returns Updated activity with cancelled status
   */
  async cancelActivity(activityId: string, request: CancelActivityRequest): Promise<Activity> {
    const { data } = await api.post<Activity>(`/activities/${activityId}/cancel`, request)
    return data
  },

  /**
   * POST /activities/{id}/archive
   * Archive a completed or cancelled activity.
   *
   * @param activityId - Activity ID
   * @param request - Archive request with optional reason
   * @returns Updated activity with archived status
   */
  async archiveActivity(activityId: string, request?: ArchiveActivityRequest): Promise<Activity> {
    const { data } = await api.post<Activity>(`/activities/${activityId}/archive`, request || {})
    return data
  },

  /**
   * POST /activities/{activityId}/duplicate
   * Creates a new activity by copying the selected activity.
   * Assignments, evidence, progress, reviews, notifications, and history are NOT copied.
   * Response shape is unspecified in the contract — response is discarded.
   */
  async duplicateActivity(activityId: string): Promise<void> {
    await api.post(`/activities/${activityId}/duplicate`, {})
  },

  // ========================================================================
  // ASSIGNMENT MANAGEMENT
  // ========================================================================

  /**
   * GET /activities/{id}/assignments
   * List all assignments for an activity.
   *
   * @param activityId - Activity ID
   * @returns Array of assignments
   */
  async getActivityAssignments(activityId: string): Promise<Assignment[]> {
    const { data } = await api.get<{
      data: Array<{
        assignment_id: string
        member_id: string
        member_name: string
        status: string
        assigned_at: string
      }>
    }>(`/activities/${activityId}/assignments`)

    return data.data.map((item) => ({
      id: item.assignment_id,
      activity_id: activityId,
      assigned_to_user_id: item.member_id,
      assigned_to_name: item.member_name,
      assigned_by_user_id: '', // Not provided by this endpoint
      assigned_by_name: '', // Not provided by this endpoint
      status: item.status as AssignmentStatus,
      assigned_date: item.assigned_at,
    }))
  },

  /**
   * POST /activities/{activityId}/assign
   * Assign members to a published activity (admin only). Members who already
   * have the activity are skipped.
   *
   * @returns How many members were newly assigned
   */
  async assignMembers(activityId: string, memberIds: string[]): Promise<number> {
    const { data } = await api.post<{ data: { assigned_members: number } }>(
      `/activities/${activityId}/assign`,
      { member_ids: memberIds },
    )
    return data.data.assigned_members
  },

  /**
   * PATCH /assignments/{assignmentId}
   * Update an assignment (e.g., change due date, notes).
   * Per API Contract: only dueDate and notes are updateable.
   *
   * @param assignmentId - Assignment ID
   * @param payload - Update payload (dueDate, notes)
   * @returns Updated assignment
   */
  async updateAssignment(
    assignmentId: string,
    payload: {
      dueDate?: string
      notes?: string
    },
  ): Promise<{ assignmentId: string; message: string }> {
    const { data } = await api.patch<{ assignmentId: string; message: string }>(
      `/assignments/${assignmentId}`,
      payload,
    )
    return data
  },

  // ========================================================================
  // REVIEW MANAGEMENT
  // ========================================================================

  /**
   * GET /activities/{id}/reviews
   * Get all reviews for an activity.
   *
   * @param activityId - Activity ID
   * @returns Array of review records
   */
  async getActivityReviews(activityId: string): Promise<Review[]> {
    const { data } = await api.get<Review[]>(`/activities/${activityId}/reviews`)
    return data
  },

  // ========================================================================
  // ACTIVITY SUBMISSION (Milestone 16 — Phase 1)
  // ========================================================================

  /**
   * POST /assignments/{id}/submit
   * Member submits completed activity for review (member only).
   *
   * @param assignmentId - Assignment ID
   * @param payload - Submission details
   * @returns Updated assignment with submission_date and review_status
   */
  async submitActivity(
    assignmentId: string,
    payload: {
      notes?: string
      hours_completed?: number
    },
  ): Promise<{ assignment_id: string; status: string; submitted_at: string }> {
    // ISSUE #2 FIX: Backend returns { success, message, data: { assignment_id, status, submitted_at } }
    // Return the data directly instead of trying to fetch full assignment
    const { data } = await api.post<{ success: boolean; message: string; data: { assignment_id: string; status: string; submitted_at: string } }>(
      `/assignments/${assignmentId}/submit`,
      payload,
    )
    return data.data
  },

  /**
   * GET /reviews/pending
   * Retrieve all submissions awaiting administrator review (admin only).
   *
   * @returns List of pending review items
   */
  async getSubmissionsForReview(): Promise<{ items: PendingReviewItem[] }> {
    const { data } = await api.get<{ success: boolean; message: string; data: { items: PendingReviewItem[] } }>(
      '/reviews/pending',
    )
    return data.data
  },

  /**
   * GET /reviews/{assignmentId}
   * Retrieve a complete submission for review (admin only).
   *
   * @param assignmentId - Assignment ID
   * @returns Full submission record for review
   */
  async getReviewDetail(assignmentId: string): Promise<ReviewDetail> {
    const { data } = await api.get<{ success: boolean; message: string; data: ReviewDetail }>(
      `/reviews/${assignmentId}`,
    )
    return data.data
  },

  /**
   * POST /reviews/{assignmentId}/needs-changes
   * Request corrections before approving an activity (admin only).
   * Remarks are mandatory per contract.
   *
   * @param assignmentId - Assignment ID
   * @param payload - Remarks explaining required changes
   * @returns Status confirming changes were requested
   */
  async reviewSubmission(
    assignmentId: string,
    payload: {
      remarks: string
    },
  ): Promise<{ status: 'NEEDS_CHANGES' }> {
    const { data } = await api.post<{ success: boolean; message: string; data: { status: 'NEEDS_CHANGES' } }>(
      `/reviews/${assignmentId}/needs-changes`,
      payload,
    )
    return data.data
  },

  /**
   * GET /reviews/history
   * Retrieve completed review history (admin only).
   *
   * @param filters - Optional query filters
   * @returns List of completed review history items
   */
  async getAssignmentReviews(filters?: {
    reviewer?: string
    member?: string
    event?: string
    session?: string
    status?: string
    category?: string
  }): Promise<ReviewHistoryItem[]> {
    const { data } = await api.get<{ success: boolean; message: string; data: { items: ReviewHistoryItem[] } }>(
      '/reviews/history',
      { params: filters },
    )
    return data.data.items
  },

  /**
   * POST /reviews/{assignmentId}/verify
   * Verify a completed activity (admin only).
   * Remarks are optional per contract.
   *
   * @param assignmentId - Assignment ID
   * @param payload - Optional reviewer remarks
   * @returns Status confirming verification
   */
  async verifyReview(
    assignmentId: string,
    payload: {
      remarks?: string
    },
  ): Promise<{ status: 'VERIFIED' }> {
    const { data } = await api.post<{ success: boolean; message: string; data: { status: 'VERIFIED' } }>(
      `/reviews/${assignmentId}/verify`,
      payload,
    )
    return data.data
  },

  // ========================================================================
  // ACTIVITY TEMPLATES (Milestone 17 — Phase 3)
  // ========================================================================

  /**
   * GET /activity-templates
   * List all activity templates with optional filters.
   *
   * @param filters - event_type, category, status per API Contract
   * @returns Array of template list items
   */
  async listTemplates(filters?: {
    event_type?: string
    category?: string
    status?: string
  }): Promise<ActivityTemplateListItem[]> {
    const { data } = await api.get<{
      success: boolean
      message: string
      data: { items: ActivityTemplateListItem[] }
    }>('/activity-templates', { params: filters })
    return data.data.items
  },

  /**
   * GET /activity-templates/{templateId}
   * Get a single template with full details.
   *
   * @param templateId - Template ID
   * @returns Template record
   */
  async getTemplate(templateId: string): Promise<ActivityTemplate> {
    const { data } = await api.get<{
      success: boolean
      message: string
      data: ActivityTemplate
    }>(`/activity-templates/${templateId}`)
    return data.data
  },

  /**
   * POST /activity-templates
   * Create a new activity template (admin only).
   *
   * @param payload - name, event_type, items[] per API Contract
   * @returns Created template id
   */
  async createTemplate(payload: {
    name: string
    event_type: string
    items: Array<{ title: string; category: string; priority: string; display_order: number }>
  }): Promise<{ template_id: string }> {
    const { data } = await api.post<{
      success: boolean
      message: string
      data: { template_id: string }
    }>('/activity-templates', payload)
    return data.data
  },

  /**
   * PATCH /activity-templates/{templateId}
   * Update an activity template (admin only).
   *
   * @param templateId - Template ID
   * @param payload - Update data
   * @returns Success/message confirmation
   */
  async updateTemplate(
    templateId: string,
    payload: { name?: string; event_type?: string },
  ): Promise<{ success: boolean; message: string }> {
    const { data } = await api.patch<{ success: boolean; message: string }>(
      `/activity-templates/${templateId}`,
      payload,
    )
    return data
  },

  /**
   * DELETE /activity-templates/{templateId}
   * Delete an activity template (admin only).
   *
   * @param templateId - Template ID
   * @returns Success/message confirmation
   */
  async deleteTemplate(templateId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await api.delete<{ success: boolean; message: string }>(
      `/activity-templates/${templateId}`,
    )
    return data
  },

  /**
   * POST /activity-templates/{templateId}/apply
   * Apply a template to generate activities (admin only).
   *
   * @param templateId - Template ID (in path per API Contract)
   * @param payload - { event_id } per API Contract
   * @returns Number of activities created
   */
  async applyTemplate(
    templateId: string,
    payload: { event_id: string },
  ): Promise<{ activities_created: number }> {
    const { data } = await api.post<{
      success: boolean
      message: string
      data: { activities_created: number }
    }>(`/activity-templates/${templateId}/apply`, payload)
    return data.data
  },

  // ========================================================================
  // MEMBER ASSIGNMENT OPERATIONS (Phase 3 — Milestone 13)
  // ========================================================================

  /**
   * POST /assignments/{id}/accept
   * Member accepts an assignment (member only).
   * Status transitions from 'pending' to 'accepted'.
   * 
   * @deprecated This endpoint is NOT in the API Contract and will be removed.
   * The API Contract does not support POST /assignments/{id}/accept.
   *
   * @param assignmentId - Assignment ID
   * @returns Updated assignment
   */
  async memberAcceptAssignment(assignmentId: string): Promise<Assignment> {
    logger.warn('memberAcceptAssignment is deprecated - not in API Contract')
    const { data } = await api.post<Assignment>(`/assignments/${assignmentId}/accept`, {})
    return data
  },

  /**
   * POST /assignments/{id}/decline
   * Member declines an assignment (member only).
   * Status transitions from 'pending' to 'declined'.
   * 
   * @deprecated This endpoint is NOT in the API Contract and will be removed.
   * The API Contract does not support POST /assignments/{id}/decline.
   *
   * @param assignmentId - Assignment ID
   * @returns Updated assignment
   */
  async memberDeclineAssignment(assignmentId: string): Promise<Assignment> {
    logger.warn('memberDeclineAssignment is deprecated - not in API Contract')
    const { data } = await api.post<Assignment>(`/assignments/${assignmentId}/decline`, {})
    return data
  },

  /**
   * GET /activities/{id}/check-conflicts?user_id={userId}
   * Check for conflicts before assigning a member to an activity.
   * Detects: duplicate assignment, time conflicts, status conflicts.
   * 
   * @deprecated This endpoint is NOT in the API Contract and will be removed.
   * The API Contract does not support GET /activities/{id}/check-conflicts.
   *
   * @param activityId - Activity ID
   * @param userId - User ID to check
   * @returns Conflict information
   */
  async getAssignmentConflicts(
    activityId: string,
    userId: string,
  ): Promise<{
    has_conflict: boolean
    reason?: string
    details?: {
      assignment_id?: string
      existing_status?: string
      conflicting_dates?: string[]
      current_status?: string
      [key: string]: unknown
    }
  }> {
    logger.warn('getAssignmentConflicts is deprecated - not in API Contract')
    const { data} = await api.get(`/activities/${activityId}/check-conflicts`, {
      params: { user_id: userId },
    })
    return data
  },

  /**
   * GET /assignments/me
   * Get the authenticated member's own assignments.
   * Per API Contract: response envelope { success, message, data: { items, pagination } }
   *
   * @returns Array of MemberAssignmentListItem
   */
  async getMemberAssignments(): Promise<MemberAssignmentListItem[]> {
    const { data } = await api.get<{
      success: boolean
      message: string
      data: { items: MemberAssignmentListItem[]; pagination: unknown }
    }>('/assignments/me')
    return data.data.items
  },

  /**
   * GET /assignments/{id}
   * Get single assignment detail (member or admin).
   *
   * Per API Contract Response: { success, message, data: { assignment_id, activity_id, member_id, status, started_at, submitted_at, verified_at, assigned_at } }
   * Frontend needs to map backend snake_case to camelCase Assignment interface.
   *
   * @param assignmentId - Assignment ID
   * @returns Assignment record
   */
  async getAssignmentDetail(assignmentId: string): Promise<Assignment> {
    const { data } = await api.get<{
      success: boolean
      message: string
      data: {
        assignment_id: string
        activity_id: string
        member_id: string
        member_name: string
        status: string
        started_at: string | null
        submitted_at: string | null
        verified_at: string | null
        assigned_at: string
        latest_review: {
          decision: ReviewStatus
          remarks: string | null
          reviewed_at: string
          reviewer_name: string
        } | null
      }
    }>(`/assignments/${assignmentId}`)

    // Map backend response to frontend Assignment interface
    const backendAssignment = data.data
    const review = backendAssignment.latest_review
    return {
      id: backendAssignment.assignment_id,
      activity_id: backendAssignment.activity_id,
      assigned_to_user_id: backendAssignment.member_id,
      assigned_to_name: backendAssignment.member_name,
      assigned_by_user_id: '', // Not provided by this endpoint
      assigned_by_name: '', // Not provided by this endpoint
      status: backendAssignment.status as AssignmentStatus,
      assigned_date: backendAssignment.assigned_at,
      start_date: backendAssignment.started_at || undefined,
      due_date: undefined, // Not provided by this endpoint
      completion_date: backendAssignment.verified_at || undefined,
      notes: undefined,
      admin_notes: undefined,
      hours_estimated: undefined,
      hours_completed: undefined,
      submission_date: backendAssignment.submitted_at || undefined,
      review_status: review?.decision,
      admin_remarks: review?.remarks || undefined,
      revision_required_by: undefined,
      verified_date: backendAssignment.verified_at || undefined,
      verified_by_user_id: undefined,
      verified_by_name: review?.decision === 'VERIFIED' ? review.reviewer_name : undefined,
    }
  },

  /**
   * DELETE /assignments/{assignmentId}
   * Remove an assignment. Only allowed if activity has not yet started.
   * Per API Contract: { success: true, message: string }
   *
   * @param assignmentId - Assignment ID
   * @returns Success message
   */
  async deleteAssignment(assignmentId: string): Promise<{ success: boolean; message: string }> {
    const { data } = await api.delete<{ success: boolean; message: string }>(
      `/assignments/${assignmentId}`,
    )
    return data
  },

  /**
   * POST /assignments/{assignmentId}/cancel
   * Cancel an assignment with a reason (admin only).
   * Per API Contract: requires { reason: string }
   * Response: { assignmentId, status: "CANCELLED", message }
   *
   * @param assignmentId - Assignment ID
   * @param payload - Cancellation reason
   * @returns Updated assignment status
   */
  async cancelAssignment(
    assignmentId: string,
    payload: { reason: string },
  ): Promise<{ assignmentId: string; status: 'CANCELLED'; message: string }> {
    const { data } = await api.post<{ assignmentId: string; status: 'CANCELLED'; message: string }>(
      `/assignments/${assignmentId}/cancel`,
      payload,
    )
    return data
  },

  // ========================================================================
  // PROGRESS TRACKING & ACTIVITY HISTORY (Phase 4 — Milestone 14)
  // ========================================================================

  /**
   * POST /assignments/{id}/start
   * Member starts an assigned activity (member only).
   * Status transitions from 'pending' or 'accepted' to 'in_progress'.
   * 
   * Per API Contract:
   * Response: { success: true, message: "...", data: { assignment_id, status, started_at } }
   *
   * @param assignmentId - Assignment ID
   * @returns Updated assignment with confirmed status
   */
  async startActivity(assignmentId: string): Promise<Assignment> {
    const { data } = await api.post<Assignment>(
      `/assignments/${assignmentId}/start`,
      {},
    )
    return data
  },

  /**
   * POST /assignments/{id}/progress
   * Add a progress update to an assignment (member only).
   * Member submits progress updates to track work completion.
   * 
   * Per API Contract:
   * Request: { title: string, description: string }
   * Response: { success: true, message: "...", data: { progress_id: "uuid" } }
   *
   * @param assignmentId - Assignment ID
   * @param payload - Progress update payload (title, description)
   * @returns Created progress record with progress_id
   */
  async addProgressUpdate(
    assignmentId: string,
    payload: ProgressUpdatePayload,
  ): Promise<{ progress_id: string }> {
    const { data } = await api.post<{ success: boolean; message: string; data: { progress_id: string } }>(
      `/assignments/${assignmentId}/progress`,
      payload,
    )
    return data.data
  },

  /**
   * GET /assignments/{id}/progress
   * Get progress timeline for an assignment.
   * Returns all progress updates for this assignment.
   * 
   * Per API Contract:
   * Response: { success: true, message: "...", data: { items: [{ progress_id, title, description, created_at }] } }
   *
   * @param assignmentId - Assignment ID
   * @returns Array of progress records
   */
  async getProgressTimeline(assignmentId: string): Promise<Progress[]> {
    const { data } = await api.get<{ success: boolean; message: string; data: { items: Progress[] } }>(
      `/assignments/${assignmentId}/progress`,
    )
    return data.data.items
  },

  /**
   * GET /activity/{user_id}
   * Get member's complete activity history (audit trail).
   * Returns chronological list of all activities/events for member.
   *
   * @param userId - User ID
   * @param filters - Optional pagination and filtering
   * @returns Activity history response
   */
  async getActivityHistory(
    userId: string,
    filters?: {
      skip?: number
      limit?: number
      category?: string
      start_date?: string
      end_date?: string
    },
  ): Promise<{
    items: Array<{
      id: string
      activity_id: string
      activity_title: string
      category: string
      activity_type: string
      title: string
      description: string
      timestamp: string
      metadata?: Record<string, unknown>
    }>
    total: number
    skip: number
    limit: number
  }> {
    const { data } = await api.get(`/activity/${userId}`, { params: filters })
    return data
  },

  // ========================================================================
  // SESSION-SCOPED ACTIVITY DISCOVERY (NEW ENDPOINTS)
  // ========================================================================

  /**
   * GET /sessions/{sessionId}/activities
   * Get all activities linked to a session.
   * Member role: returns only PUBLISHED activities
   * Admin role: returns ALL activities (any status)
   *
   * @param sessionId - Session ID
   * @returns Array of activities linked to this session
   */
  async getSessionActivities(sessionId: string): Promise<Activity[]> {
    const { data } = await api.get<Activity[]>(`/sessions/${sessionId}/activities`)
    return data
  },

  /**
   * POST /activities/{activityId}/choose
   * Member self-assigns to an activity (member only).
   * Creates an ActivityAssignment with assigned_by = member_id.
   *
   * @param activityId - Activity ID
   * @returns Created assignment record
   */
  async chooseActivity(activityId: string): Promise<Assignment> {
    const { data } = await api.post<Assignment>(`/activities/${activityId}/choose`, {})
    return data
  },

}


