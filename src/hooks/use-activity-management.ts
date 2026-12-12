/**
 * Activity Management Hooks — Phase 3 Milestone 12
 *
 * TanStack Query hooks for activity management endpoints.
 * Provides query and mutation hooks for all activity operations.
 *
 * Query hooks: useActivityList, useActivity, useActivityAssignments, etc.
 * Mutation hooks: useCreateActivity, useUpdateActivity, usePublishActivity, etc.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { activityManagementService } from '@/services/activity-management-service'
import { reportingService } from '@/services/reporting-service'
import type {
  CreateActivityRequest,
  UpdateActivityRequest,
  PublishActivityRequest,
  ArchiveActivityRequest,
  CancelActivityRequest,
  ActivityFilters,
} from '@/types/activity'
import { normalizeApiError } from '@/lib/api'
import { logger } from '@/lib/logger'
import { cacheActivity, getCachedActivity } from '@/lib/db/offline-db'
import { useOfflineState } from '@/lib/connectivity'

// ============================================================================
// QUERY KEY FACTORY (for cache management)
// ============================================================================

const activityKeys = {
  all: ['activities'] as const,
  lists: () => [...activityKeys.all, 'list'] as const,
  list: (filters?: ActivityFilters) => [...activityKeys.lists(), filters] as const,
  details: () => [...activityKeys.all, 'detail'] as const,
  detail: (id: string) => [...activityKeys.details(), id] as const,
  assignments: () => [...activityKeys.all, 'assignments'] as const,
  assignment: (activityId: string) => [...activityKeys.assignments(), activityId] as const,
  progress: () => [...activityKeys.all, 'progress'] as const,
  progressDetail: (activityId: string) => [...activityKeys.progress(), activityId] as const,
  evidence: () => [...activityKeys.all, 'evidence'] as const,
  evidenceDetail: (activityId: string) => [...activityKeys.evidence(), activityId] as const,
  reviews: () => [...activityKeys.all, 'reviews'] as const,
  reviewsDetail: (activityId: string) => [...activityKeys.reviews(), activityId] as const,
  templates: ['activity-templates'] as const,
  templatesList: () => [...activityKeys.templates, 'list'] as const,
  templatesDetail: () => [...activityKeys.templates, 'detail'] as const,
  template: (id: string) => [...activityKeys.templatesDetail(), id] as const,
}

// ============================================================================
// QUERY HOOK FACTORY (for member assignment queries - Milestone 13)
// ============================================================================

const memberKeys = {
  all: ['member-assignments'] as const,
  lists: () => [...memberKeys.all, 'list'] as const,
  list: (userId: string, filters?: { status?: string[]; skip?: number; limit?: number }) =>
    [...memberKeys.lists(), userId, filters] as const,
  details: () => [...memberKeys.all, 'detail'] as const,
  detail: (assignmentId: string) => [...memberKeys.details(), assignmentId] as const,
  conflicts: () => [...memberKeys.all, 'conflicts'] as const,
  conflict: (activityId: string, userId: string) =>
    [...memberKeys.conflicts(), activityId, userId] as const,
}

// ============================================================================
// QUERY HOOKS (Read operations) — Milestone 13
// ============================================================================

/**
 * Fetch the authenticated member's own assignments.
 * Per API Contract: GET /assignments/me (auth header identifies user; no userId param).
 */
export function useMemberAssignments(options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: memberKeys.list('me'),
    queryFn: () => activityManagementService.getMemberAssignments(),
    enabled: options?.enabled !== false,
    staleTime: 30000,
    gcTime: 300000,
  })
}

/**
 * Fetch a single assignment detail (member perspective).
 */
export function useMemberAssignment(
  assignmentId: string | undefined,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: memberKeys.detail(assignmentId || ''),
    queryFn: () => activityManagementService.getAssignmentDetail(assignmentId!),
    enabled: !!assignmentId && (options?.enabled !== false),
    staleTime: 30000,
    gcTime: 300000,
  })
}

/**
 * Check for conflicts before assigning a member to an activity.
 * 
 * @deprecated This hook uses an endpoint NOT in the API Contract and will be removed.
 * The API Contract does not support GET /activities/{activityId}/conflicts.
 * Assignment validation should be handled by the backend when creating assignments.
 */
export function useCheckAssignmentConflicts(
  activityId: string | undefined,
  userId: string | undefined,
  options?: { enabled?: boolean },
) {
  logger.warn('useCheckAssignmentConflicts is deprecated - not in API Contract. Backend handles conflict validation.')
  return useQuery({
    queryKey: memberKeys.conflict(activityId || '', userId || ''),
    queryFn: () =>
      activityManagementService.getAssignmentConflicts(activityId!, userId!),
    enabled: !!activityId && !!userId && (options?.enabled !== false),
    staleTime: 10000,
    gcTime: 60000,
  })
}


/**
 * Fetch paginated list of activities with optional filtering.
 */
export function useActivityList(
  filters?: ActivityFilters,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: activityKeys.list(filters),
    queryFn: () => activityManagementService.listActivities(filters),
    staleTime: 30000, // 30 seconds
    gcTime: 300000, // 5 minutes
    ...options,
  })
}

/**
 * Fetch a single activity with all related data.
 * 
 * Layer 1: Offline fallback support.
 * - Online: fetches from API and caches to IndexedDB
 * - Offline with React Query cache: returns cached data
 * - Offline, cache expired: falls back to IndexedDB
 * - Offline, no IndexedDB: returns user-friendly error
 */
export function useActivity(
  activityId: string | undefined,
  options?: { enabled?: boolean; refetchInterval?: number },
) {
  const isOffline = useOfflineState()

  return useQuery({
    queryKey: activityKeys.detail(activityId || ''),
    queryFn: async () => {
      if (!activityId) return Promise.reject(new Error('No activity ID'))

      try {
        // Online: fetch from API
        const activity = await activityManagementService.getActivity(activityId)
        
        // Persist to IndexedDB for offline access
        try {
          await cacheActivity(activity)
          logger.info(`Cached activity ${activityId} for offline access`)
        } catch (cacheErr) {
          logger.warn(`Failed to cache activity ${activityId}:`, cacheErr)
          // Don't fail the API request if caching fails
        }

        return activity
      } catch (apiErr) {
        // API failed — if offline, try IndexedDB fallback
        if (isOffline) {
          logger.info(`API fetch failed, trying IndexedDB fallback for activity ${activityId}`)
          const cachedActivity = await getCachedActivity(activityId)
          if (cachedActivity) {
            logger.info(`Using cached activity ${activityId} for offline fallback`)
            return cachedActivity
          }
          // No cache available
          throw new Error(`Activity details unavailable. Please check your connection and try again.`)
        }
        // Re-throw original error (maintains existing error UI)
        throw apiErr
      }
    },
    enabled: !!activityId && (options?.enabled !== false),
    staleTime: 30000,
    gcTime: 300000,
    refetchInterval: options?.refetchInterval, // Allow admin pages to auto-refresh
  })
}

/**
 * Fetch assignments for a specific activity.
 */
export function useActivityAssignments(activityId: string | undefined) {
  return useQuery({
    queryKey: activityKeys.assignment(activityId || ''),
    queryFn: () => activityManagementService.getActivityAssignments(activityId!),
    enabled: !!activityId,
    staleTime: 30000,
    gcTime: 300000,
  })
}

/**
 * Fetch all pending submissions for admin review.
 * GET /reviews/pending
 */
export function useSubmissionsForReview(
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: ['pending-reviews'],
    queryFn: () => activityManagementService.getSubmissionsForReview(),
    enabled: options?.enabled !== false,
    staleTime: 30000,
    gcTime: 300000,
  })
}

/**
 * Fetch a single submission for admin review.
 * GET /reviews/{assignmentId}
 */
export function useReviewDetail(
  assignmentId: string | undefined,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: ['review-detail', assignmentId],
    queryFn: () => activityManagementService.getReviewDetail(assignmentId!),
    enabled: !!assignmentId && (options?.enabled !== false),
    staleTime: 30000,
    gcTime: 300000,
  })
}

/**
 * Fetch completed review history.
 * GET /reviews/history
 */
export function useAssignmentReviews(
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: ['review-history'],
    queryFn: () => activityManagementService.getAssignmentReviews(),
    enabled: options?.enabled !== false,
    staleTime: 30000,
    gcTime: 300000,
  })
}

/**
 * Fetch all activity templates.
 */
export function useActivityTemplates(options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: activityKeys.templatesList(),
    queryFn: () => activityManagementService.listTemplates(),
    staleTime: 300000, // 5 minutes
    gcTime: 600000, // 10 minutes
    ...options,
  })
}

/**
 * Fetch a single activity template.
 */
export function useActivityTemplate(
  templateId: string | undefined,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: activityKeys.template(templateId || ''),
    queryFn: () => activityManagementService.getTemplate(templateId!),
    enabled: !!templateId && (options?.enabled !== false),
    staleTime: 300000,
    gcTime: 600000,
    ...options,
  })
}

// ============================================================================
// MUTATION HOOKS (Write operations)
// ============================================================================

/**
 * Create a new activity.
 */
export function useCreateActivity() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (request: CreateActivityRequest) => activityManagementService.createActivity(request),
    onSuccess: (newActivity) => {
      // Invalidate lists to refetch
      queryClient.invalidateQueries({ queryKey: activityKeys.lists() })
      // Add to cache
      queryClient.setQueryData(activityKeys.detail(newActivity.id), newActivity)
    },
    onError: (error) => {
      logger.error('Failed to create activity:', normalizeApiError(error))
    },
  })
}

/**
 * Update an existing activity.
 */
export function useUpdateActivity(activityId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (request: UpdateActivityRequest) =>
      activityManagementService.updateActivity(activityId, request),
    onSuccess: (updatedActivity) => {
      // Update cache
      queryClient.setQueryData(activityKeys.detail(activityId), updatedActivity)
      // Invalidate lists
      queryClient.invalidateQueries({ queryKey: activityKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to update activity:', normalizeApiError(error))
    },
  })
}

/**
 * Delete an activity.
 * 
 * @deprecated This hook uses an endpoint NOT in the API Contract and will be removed.
 * The API Contract does not support DELETE /activities/{id}.
 * Use archive (useArchiveActivity) or cancel (useCancelActivity) functionality instead.
 */
export function useDeleteActivity() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (activityId: string) => {
      logger.warn('useDeleteActivity is deprecated - not in API Contract. Use useArchiveActivity or useCancelActivity instead.')
      return activityManagementService.deleteActivity(activityId)
    },
    onSuccess: () => {
      // Invalidate lists to refetch
      queryClient.invalidateQueries({ queryKey: activityKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to delete activity:', normalizeApiError(error))
    },
  })
}

/**
 * Publish an activity (draft → published).
 */
export function usePublishActivity(activityId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (request?: PublishActivityRequest | undefined) =>
      activityManagementService.publishActivity(activityId, request),
    onSuccess: (updatedActivity) => {
      queryClient.setQueryData(activityKeys.detail(activityId), updatedActivity)
      queryClient.invalidateQueries({ queryKey: activityKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to publish activity:', normalizeApiError(error))
    },
  })
}

/**
 * Cancel an activity.
 */
export function useCancelActivity(activityId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (request: CancelActivityRequest) =>
      activityManagementService.cancelActivity(activityId, request),
    onSuccess: (updatedActivity) => {
      queryClient.setQueryData(activityKeys.detail(activityId), updatedActivity)
      queryClient.invalidateQueries({ queryKey: activityKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to cancel activity:', normalizeApiError(error))
    },
  })
}

/**
 * Archive an activity.
 */
export function useArchiveActivity(activityId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (request?: ArchiveActivityRequest | undefined) =>
      activityManagementService.archiveActivity(activityId, request),
    onSuccess: (updatedActivity) => {
      queryClient.setQueryData(activityKeys.detail(activityId), updatedActivity)
      queryClient.invalidateQueries({ queryKey: activityKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to archive activity:', normalizeApiError(error))
    },
  })
}

/**
 * Duplicate an activity.
 * POST /activities/{activityId}/duplicate
 * Copies the activity; does NOT copy assignments, evidence, progress, reviews, or history.
 */
export function useDuplicateActivity() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (activityId: string) =>
      activityManagementService.duplicateActivity(activityId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: activityKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to duplicate activity:', normalizeApiError(error))
    },
  })
}

/**
 * Assign members to an activity.
 * POST /activities/{activityId}/assign
 */
export function useAssignMembers(activityId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (memberIds: string[]) =>
      activityManagementService.assignMembers(activityId, memberIds),
    onSuccess: () => {
      // Covers the assignment list, the activity and every list's counts
      queryClient.invalidateQueries({ queryKey: activityKeys.all })
    },
    onError: (error) => {
      logger.error('Failed to assign members:', normalizeApiError(error))
    },
  })
}

/**
 * Delete (remove) an assignment.
 * Per API Contract: DELETE /assignments/{assignmentId}
 */
export function useDeleteAssignment() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (assignmentId: string) =>
      activityManagementService.deleteAssignment(assignmentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: memberKeys.all })
      queryClient.invalidateQueries({ queryKey: activityKeys.all })
    },
    onError: (error) => {
      logger.error('Failed to delete assignment:', normalizeApiError(error))
    },
  })
}

/**
 * Cancel an assignment with a reason (admin only).
 * Per API Contract: POST /assignments/{assignmentId}/cancel
 * Requires { reason: string } in payload.
 */
export function useCancelAssignment() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: { assignmentId: string; reason: string }) =>
      activityManagementService.cancelAssignment(payload.assignmentId, {
        reason: payload.reason,
      }),
    onSuccess: (_data, variables) => {
      // Invalidate member assignments and assignment detail
      queryClient.invalidateQueries({ queryKey: memberKeys.all })
      queryClient.invalidateQueries({
        queryKey: memberKeys.detail(variables.assignmentId),
      })
      // Also invalidate activity assignments
      queryClient.invalidateQueries({ queryKey: activityKeys.assignments() })
    },
    onError: (error) => {
      logger.error('Failed to cancel assignment:', normalizeApiError(error))
    },
  })
}

/**
 * Update an assignment.
 * Per API Contract: only dueDate and notes can be updated.
 * PATCH /assignments/{assignmentId} with { dueDate?, notes? }
 */
export function useUpdateAssignment(activityId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      assignmentId,
      payload,
    }: {
      assignmentId: string
      payload: {
        dueDate?: string
        notes?: string
      }
    }) => activityManagementService.updateAssignment(assignmentId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: activityKeys.assignment(activityId) })
      queryClient.invalidateQueries({ queryKey: memberKeys.all })
    },
    onError: (error) => {
      logger.error('Failed to update assignment:', normalizeApiError(error))
    },
  })
}

// ============================================================================
// SUBMISSION MUTATIONS (Milestone 16)
// ============================================================================

/**
 * Member submits completed activity for review.
 */
export function useSubmitActivity() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      assignmentId,
      payload,
    }: {
      assignmentId: string
      payload: {
        notes?: string
        hours_completed?: number
      }
    }) => activityManagementService.submitActivity(assignmentId, payload),
    onSuccess: (data) => {
      // ISSUE #2 FIX: Data now contains { assignment_id, status, submitted_at }
      // Invalidate member assignments to refetch updated state
      queryClient.invalidateQueries({ queryKey: memberKeys.all })
      // Invalidate assignment detail
      queryClient.invalidateQueries({
        queryKey: memberKeys.detail(data.assignment_id),
      })
      // Invalidate pending reviews so admin sees new submission
      queryClient.invalidateQueries({ queryKey: ['pending-reviews'] })
    },
    onError: (error) => {
      logger.error('Failed to submit activity:', normalizeApiError(error))
    },
  })
}

/**
 * Admin requests changes on a member submission.
 * POST /reviews/{assignmentId}/needs-changes
 */
export function useReviewSubmission() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      assignmentId,
      payload,
    }: {
      assignmentId: string
      payload: {
        remarks: string
      }
    }) => activityManagementService.reviewSubmission(assignmentId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pending-reviews'] })
      queryClient.invalidateQueries({ queryKey: ['review-history'] })
      queryClient.invalidateQueries({ queryKey: memberKeys.all })
    },
    onError: (error) => {
      logger.error('Failed to request review changes:', normalizeApiError(error))
    },
  })
}

/**
 * Admin verifies a completed submission.
 * POST /reviews/{assignmentId}/verify
 */
export function useVerifyReview() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      assignmentId,
      payload,
    }: {
      assignmentId: string
      payload: {
        remarks?: string
      }
    }) => activityManagementService.verifyReview(assignmentId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pending-reviews'] })
      queryClient.invalidateQueries({ queryKey: ['review-history'] })
      queryClient.invalidateQueries({ queryKey: memberKeys.all })
    },
    onError: (error) => {
      logger.error('Failed to verify review:', normalizeApiError(error))
    },
  })
}

/**
 * Create an activity template.
 */
export function useCreateActivityTemplate() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: {
      name: string
      event_type: string
      items: Array<{ title: string; category: string; priority: string; display_order: number }>
    }) => activityManagementService.createTemplate(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: activityKeys.templatesList() })
    },
    onError: (error) => {
      logger.error('Failed to create template:', normalizeApiError(error))
    },
  })
}

/**
 * Update an activity template.
 */
export function useUpdateActivityTemplate(templateId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: { name?: string; event_type?: string }) =>
      activityManagementService.updateTemplate(templateId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: activityKeys.template(templateId) })
      queryClient.invalidateQueries({ queryKey: activityKeys.templatesList() })
    },
    onError: (error) => {
      logger.error('Failed to update template:', normalizeApiError(error))
    },
  })
}

/**
 * Delete an activity template.
 */
export function useDeleteActivityTemplate() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (templateId: string) => activityManagementService.deleteTemplate(templateId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: activityKeys.templatesList() })
    },
    onError: (error) => {
      logger.error('Failed to delete template:', normalizeApiError(error))
    },
  })
}

// ============================================================================
// MUTATION HOOKS (Member Assignment Operations — Milestone 13)
// ============================================================================

/**
 * Member accepts an assignment.
 * 
 * @deprecated This hook uses an endpoint NOT in the API Contract and will be removed.
 * The API Contract does not support POST /assignments/{assignmentId}/accept.
 * Assignment acceptance workflow is not required - assignments are auto-accepted.
 */
export function useAcceptAssignment(assignmentId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: () => {
      logger.warn('useAcceptAssignment is deprecated - not in API Contract. Assignments are auto-accepted.')
      return activityManagementService.memberAcceptAssignment(assignmentId)
    },
    onSuccess: (updatedAssignment) => {
      queryClient.setQueryData(memberKeys.detail(assignmentId), updatedAssignment)
      queryClient.invalidateQueries({ queryKey: memberKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to accept assignment:', normalizeApiError(error))
    },
  })
}

/**
 * Member declines an assignment.
 * 
 * @deprecated This hook uses an endpoint NOT in the API Contract and will be removed.
 * The API Contract does not support POST /assignments/{assignmentId}/decline.
 * Use cancel assignment functionality (POST /assignments/{assignmentId}/cancel) instead.
 */
export function useDeclineAssignment(assignmentId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: () => {
      logger.warn('useDeclineAssignment is deprecated - not in API Contract. Use cancel assignment instead.')
      return activityManagementService.memberDeclineAssignment(assignmentId)
    },
    onSuccess: (updatedAssignment) => {
      queryClient.setQueryData(memberKeys.detail(assignmentId), updatedAssignment)
      queryClient.invalidateQueries({ queryKey: memberKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to decline assignment:', normalizeApiError(error))
    },
  })
}

// ============================================================================
// TEMPLATE MANAGEMENT HOOKS (Milestone 17)
// ============================================================================

const templateKeys = {
  all: ['activity-templates'] as const,
  lists: () => [...templateKeys.all, 'list'] as const,
  list: (filters?: { event_type?: string; category?: string; status?: string }) =>
    [...templateKeys.lists(), filters] as const,
  details: () => [...templateKeys.all, 'detail'] as const,
  detail: (id: string) => [...templateKeys.details(), id] as const,
}

/**
 * Fetch activity templates with optional filters.
 * Per API Contract: filters are event_type, category, status.
 */
export function useActivityTemplatesWithFilters(
  filters?: { event_type?: string; category?: string; status?: string },
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: templateKeys.list(filters),
    queryFn: () => activityManagementService.listTemplates(filters),
    staleTime: 300000, // 5 minutes
    gcTime: 600000, // 10 minutes
    ...options,
  })
}

/**
 * Fetch a single template detail.
 */
export function useTemplateDetail(
  templateId: string | undefined,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: templateKeys.detail(templateId || ''),
    queryFn: () => activityManagementService.getTemplate(templateId!),
    enabled: !!templateId && (options?.enabled !== false),
    staleTime: 300000,
    gcTime: 600000,
  })
}

/**
 * Create a new activity template.
 * Per API Contract: body is { name, event_type, items[] }.
 */
export function useCreateTemplate() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: {
      name: string
      event_type: string
      items: Array<{ title: string; category: string; priority: string; display_order: number }>
    }) => activityManagementService.createTemplate(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: templateKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to create template:', normalizeApiError(error))
    },
  })
}

/**
 * Update an activity template.
 * Per API Contract: body accepts name and event_type.
 */
export function useUpdateTemplate(templateId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: { name?: string; event_type?: string }) =>
      activityManagementService.updateTemplate(templateId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: templateKeys.detail(templateId) })
      queryClient.invalidateQueries({ queryKey: templateKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to update template:', normalizeApiError(error))
    },
  })
}

/**
 * Delete an activity template.
 */
export function useDeleteTemplate() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (templateId: string) => activityManagementService.deleteTemplate(templateId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: templateKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to delete template:', normalizeApiError(error))
    },
  })
}

/**
 * Apply a template to generate activities.
 * Per API Contract: templateId is in the path; body is { event_id }.
 */
export function useApplyTemplate() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: { templateId: string; event_id: string }) =>
      activityManagementService.applyTemplate(payload.templateId, { event_id: payload.event_id }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: activityKeys.lists() })
    },
    onError: (error) => {
      logger.error('Failed to apply template:', normalizeApiError(error))
    },
  })
}

// ============================================================================
// ASSIGNMENT PROGRESS TRACKING HOOKS (Module 4 - API Contract)
// ============================================================================

/**
 * Get progress timeline for an assignment.
 * Fetches all progress updates for a specific assignment.
 */
export function useAssignmentProgress(assignmentId: string | undefined) {
  return useQuery({
    queryKey: ['assignment-progress', assignmentId],
    queryFn: () => activityManagementService.getProgressTimeline(assignmentId!),
    enabled: !!assignmentId,
    staleTime: 30000,
    gcTime: 300000,
  })
}

/**
 * Add a progress update to an assignment.
 * Member submits progress updates to track work completion.
 * 
 * Per API Contract: POST /assignments/{assignmentId}/progress
 * Request: { title, description }
 * Response: { progress_id }
 */
export function useAddProgressUpdate(assignmentId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: {
      title: string
      description: string
    }) => activityManagementService.addProgressUpdate(assignmentId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assignment-progress', assignmentId] })
      queryClient.invalidateQueries({ queryKey: memberKeys.detail(assignmentId) })
    },
    onError: (error) => {
      logger.error('Failed to add progress update:', normalizeApiError(error))
    },
  })
}

// ============================================================================
// ACTIVITY REPORTING HOOKS (Phase 3 — Module 14)
// ============================================================================

/**
 * Fetch aggregate activity status statistics.
 * GET /reports/activity-statistics
 */
export function useActivityStatistics(options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: ['activity-statistics'],
    queryFn: () => reportingService.activityStatistics(),
    staleTime: 60000,
    gcTime: 300000,
    ...options,
  })
}

/**
 * Download all activities as an Excel file.
 * GET /reports/activities.xlsx
 */
export function useActivitiesXlsx() {
  return useMutation({
    mutationFn: (params?: {
      event_id?: string
      category?: string
      priority?: string
      status?: string
      assigned_member?: string
      review_status?: string
    }) => reportingService.activitiesXlsx(params),
    onError: (error) => {
      logger.error('Failed to download activities report:', normalizeApiError(error))
    },
  })
}

/**
 * Download a single activity's report as an Excel file.
 * GET /reports/activities/{activityId}.xlsx
 */
export function useActivityXlsx() {
  return useMutation({
    mutationFn: (activityId: string) => reportingService.activityXlsx(activityId),
    onError: (error) => {
      logger.error('Failed to download activity report:', normalizeApiError(error))
    },
  })
}

// ============================================================================
// SESSION-SCOPED ACTIVITY DISCOVERY HOOKS (NEW ENDPOINTS)
// ============================================================================

/**
 * Fetch all activities linked to a session.
 * GET /sessions/{sessionId}/activities
 * Member role: returns only PUBLISHED activities
 * Admin role: returns ALL activities (any status)
 */
export function useSessionActivities(
  sessionId: string | undefined,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: ['sessions', sessionId, 'activities'],
    queryFn: () => activityManagementService.getSessionActivities(sessionId!),
    enabled: !!sessionId && (options?.enabled !== false),
    staleTime: 30000,
    gcTime: 300000,
  })
}

/**
 * Member self-assigns to an activity (choose activity).
 * POST /activities/{activityId}/choose
 * Creates an ActivityAssignment with assigned_by = member_id.
 */
export function useChooseActivity() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (activityId: string) => activityManagementService.chooseActivity(activityId),
    onSuccess: (newAssignment) => {
      // Invalidate member assignments to show the new assignment
      queryClient.invalidateQueries({ queryKey: memberKeys.all })
      // Invalidate session activities to update counts
      queryClient.invalidateQueries({ queryKey: ['sessions'] })
      // Add to cache
      queryClient.setQueryData(memberKeys.detail(newAssignment.id), newAssignment)
    },
    onError: (error) => {
      logger.error('Failed to choose activity:', normalizeApiError(error))
    },
  })
}

