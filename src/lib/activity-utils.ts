/**
 * Activity utility functions — Phase 3 Milestone 12
 *
 * Display helpers, formatting, status labels, and validation utilities
 * for the Activity Management layer.
 */

import type {
  Activity,
  ActivityStatus,
  ActivityPriority,
  ActivityCategory,
  AssignmentStatus,
  ProgressStatus,
  ReviewStatus,
} from '@/types/activity'

// ============================================================================
// STATUS LABEL FUNCTIONS
// ============================================================================

/**
 * Get human-readable label for activity status.
 */
export function getActivityStatusLabel(status: ActivityStatus | string): string {
  const labels: Record<string, string> = {
    DRAFT: 'Draft',
    PUBLISHED: 'Published',
    CANCELLED: 'Cancelled',
    ARCHIVED: 'Archived',
  }
  return labels[status] || 'Unknown'
}

/**
 * Get badge color class for activity status.
 */
export function getActivityStatusColor(status: ActivityStatus | string): string {
  const colors: Record<string, string> = {
    DRAFT: 'bg-gray-100 text-gray-800',
    PUBLISHED: 'bg-blue-100 text-blue-800',
    CANCELLED: 'bg-red-100 text-red-800',
    ARCHIVED: 'bg-purple-100 text-purple-800',
  }
  return colors[status] || 'bg-gray-100 text-gray-800'
}

/**
 * Get human-readable label for priority.
 * Accepts both lowercase (ActivityPriority) and uppercase (API contract) values.
 */
export function getPriorityLabel(priority: ActivityPriority | string): string {
  const labels: Record<string, string> = {
    low: 'Low',
    medium: 'Medium',
    high: 'High',
    urgent: 'Urgent',
    critical: 'Critical',
  }
  return labels[priority.toLowerCase()] || 'Unknown'
}

/**
 * Get badge color class for priority.
 * Accepts both lowercase (ActivityPriority) and uppercase (API contract) values.
 */
export function getPriorityColor(priority: ActivityPriority | string): string {
  const colors: Record<string, string> = {
    low: 'bg-blue-100 text-blue-800',
    medium: 'bg-yellow-100 text-yellow-800',
    high: 'bg-orange-100 text-orange-800',
    urgent: 'bg-red-100 text-red-800',
    critical: 'bg-red-200 text-red-900',
  }
  return colors[priority.toLowerCase()] || 'bg-gray-100 text-gray-800'
}

/**
 * Get human-readable label for category.
 */
export function getCategoryLabel(category: ActivityCategory | string): string {
  const labels: Record<string, string> = {
    training: 'Training',
    community_service: 'Community Service',
    event_support: 'Event Support',
    administrative: 'Administrative',
    other: 'Other',
  }
  return labels[category] || 'Unknown'
}

/**
 * Get human-readable label for assignment status.
 */
export function getAssignmentStatusLabel(status: AssignmentStatus | string): string {
  const labels: Record<string, string> = {
    ASSIGNED: 'Assigned',
    IN_PROGRESS: 'In Progress',
    UNDER_REVIEW: 'Under Review',
    VERIFIED: 'Verified',
    NEEDS_CHANGES: 'Needs Changes',
  }
  return labels[status] || 'Unknown'
}

/**
 * Get badge color class for assignment status.
 */
export function getAssignmentStatusColor(status: AssignmentStatus | string): string {
  const colors: Record<string, string> = {
    ASSIGNED: 'bg-yellow-100 text-yellow-800',
    IN_PROGRESS: 'bg-blue-100 text-blue-800',
    UNDER_REVIEW: 'bg-purple-100 text-purple-800',
    VERIFIED: 'bg-green-100 text-green-800',
    NEEDS_CHANGES: 'bg-orange-100 text-orange-800',
  }
  return colors[status] || 'bg-gray-100 text-gray-800'
}

/**
 * Get human-readable label for progress status.
 */
export function getProgressStatusLabel(status: ProgressStatus | string): string {
  const labels: Record<string, string> = {
    not_started: 'Not Started',
    in_progress: 'In Progress',
    blocked: 'Blocked',
    completed: 'Completed',
  }
  return labels[status] || 'Unknown'
}

/**
 * Get badge color class for progress status.
 */
export function getProgressStatusColor(status: ProgressStatus | string): string {
  const colors: Record<string, string> = {
    not_started: 'bg-gray-100 text-gray-800',
    in_progress: 'bg-blue-100 text-blue-800',
    blocked: 'bg-red-100 text-red-800',
    completed: 'bg-green-100 text-green-800',
  }
  return colors[status] || 'bg-gray-100 text-gray-800'
}

/**
 * Get human-readable label for review status.
 */
export function getReviewStatusLabel(status: ReviewStatus | string): string {
  const labels: Record<string, string> = {
    VERIFIED: 'Verified',
    NEEDS_CHANGES: 'Needs Changes',
  }
  return labels[status] || 'Unknown'
}

/**
 * Get badge color class for review status.
 */
export function getReviewStatusColor(status: ReviewStatus | string): string {
  const colors: Record<string, string> = {
    VERIFIED: 'bg-green-100 text-green-800',
    NEEDS_CHANGES: 'bg-orange-100 text-orange-800',
  }
  return colors[status] || 'bg-gray-100 text-gray-800'
}

// ============================================================================
// FORMATTING HELPERS
// ============================================================================

/** "2026-12-18": a calendar day with no time, as activity dates are stored. */
function isDateOnly(value: string): boolean {
  return /^\d{4}-\d{2}-\d{2}$/.test(value)
}

/**
 * The moment something stops being on time. Work due on a day is due by the end
 * of that day where the reader is; `new Date('2026-12-18')` would instead be
 * midnight UTC, which makes it late first thing that morning in India.
 */
function dueMoment(value: string): Date {
  return new Date(isDateOnly(value) ? `${value}T23:59:59` : value)
}

/**
 * Format date for display.
 */
export function formatActivityDate(isoString: string): string {
  if (!isoString) return 'N/A'
  try {
    const date = new Date(isDateOnly(isoString) ? `${isoString}T00:00:00` : isoString)
    return date.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    })
  } catch {
    return 'Invalid date'
  }
}

/**
 * Format date and time for display.
 */
export function formatActivityDateTime(isoString: string): string {
  if (!isoString) return 'N/A'
  try {
    const date = new Date(isoString)
    return date.toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return 'Invalid date'
  }
}

/**
 * Format hours for display.
 */
export function formatHours(hours: number | undefined): string {
  if (hours === undefined) return 'N/A'
  return `${hours} hour${hours !== 1 ? 's' : ''}`
}

/**
 * Format progress percentage with symbol.
 */
export function formatProgress(percent: number): string {
  return `${Math.round(percent)}%`
}

// ============================================================================
// STATE CHECKING FUNCTIONS
// ============================================================================

/**
 * Check if activity can be published (must be in draft status).
 */
export function canPublish(activity: Activity): boolean {
  return activity.status === 'DRAFT'
}

/**
 * Check if activity can be cancelled (only PUBLISHED activities).
 */
export function canCancel(activity: Activity): boolean {
  return activity.status === 'PUBLISHED'
}

/**
 * Check if activity can be archived (only CANCELLED activities).
 */
export function canArchive(activity: Activity): boolean {
  return activity.status === 'CANCELLED'
}

/**
 * Check if activity can be edited (only DRAFT activities).
 */
export function canEdit(activity: Activity): boolean {
  return activity.status === 'DRAFT'
}

/**
 * Check if activity can accept assignments (only PUBLISHED activities).
 */
export function canAssign(activity: Activity): boolean {
  return activity.status === 'PUBLISHED'
}

/**
 * Get available lifecycle transitions for current status.
 */
export function getAvailableTransitions(status: ActivityStatus): Array<{
  action: string
  label: string
  color: string
}> {
  const transitions: Record<ActivityStatus, Array<{ action: string; label: string; color: string }>> = {
    DRAFT: [
      { action: 'publish', label: 'Publish', color: 'bg-blue-600 hover:bg-blue-700' },
      { action: 'delete', label: 'Delete', color: 'bg-red-600 hover:bg-red-700' },
    ],
    PUBLISHED: [
      { action: 'cancel', label: 'Cancel', color: 'bg-red-600 hover:bg-red-700' },
    ],
    CANCELLED: [
      { action: 'archive', label: 'Archive', color: 'bg-purple-600 hover:bg-purple-700' },
    ],
    ARCHIVED: [],
  }
  return transitions[status] || []
}

/**
 * Check if assignment can be submitted (completed status).
 */
export function canSubmitAssignment(assignment: { status: AssignmentStatus }): boolean {
  return assignment.status === 'IN_PROGRESS'
}

/**
 * Check if assignment is submitted.
 */
export function isAssignmentSubmitted(assignment: { status: AssignmentStatus }): boolean {
  return assignment.status === 'UNDER_REVIEW'
}

/**
 * Check if assignment is verified/approved.
 */
export function isAssignmentVerified(assignment: { status: AssignmentStatus }): boolean {
  return assignment.status === 'VERIFIED'
}

/**
 * Check if assignment can be resubmitted (needs_revision status).
 */
export function canResubmitAssignment(assignment: {
  status: AssignmentStatus
  review_status?: string
}): boolean {
  return assignment.status === 'NEEDS_CHANGES'
}

// ============================================================================
// VALIDATION HELPERS
// ============================================================================

/**
 * Turn the activity form into a request. Blank optional boxes become null, so
 * clearing one while editing clears it on the activity too.
 */
export function toActivityRequest(values: {
  title: string
  description: string
  category: ActivityCategory
  priority: ActivityPriority
  start_date?: string | null
  due_date?: string | null
  estimated_hours?: number | null
  instructions?: string | null
}) {
  return {
    title: values.title.trim(),
    description: values.description.trim(),
    category: values.category,
    priority: values.priority,
    start_date: values.start_date || null,
    due_date: values.due_date || null,
    // An empty number box reads as NaN
    estimated_hours: Number.isFinite(values.estimated_hours) ? values.estimated_hours : null,
    instructions: values.instructions?.trim() || null,
  }
}

/**
 * Validate activity creation data.
 */
export function validateActivityCreation(data: {
  title?: string
  description?: string
  category?: string
  priority?: string
  start_date?: string | null
  due_date?: string | null
}): { valid: boolean; errors: string[] } {
  const errors: string[] = []

  if (!data.title || data.title.trim() === '') {
    errors.push('Title is required')
  }
  if (data.title && data.title.length > 200) {
    errors.push('Title must be 200 characters or less')
  }

  if (!data.description || data.description.trim() === '') {
    errors.push('Description is required')
  }
  if (data.description && data.description.length > 2000) {
    errors.push('Description must be 2000 characters or less')
  }

  if (!data.category) {
    errors.push('Category is required')
  }

  if (!data.priority) {
    errors.push('Priority is required')
  }

  if (data.start_date && data.due_date && data.due_date < data.start_date) {
    errors.push('Due date cannot be before the start date')
  }

  return {
    valid: errors.length === 0,
    errors,
  }
}

// ============================================================================
// MEMBER ASSIGNMENT HELPER FUNCTIONS (Phase 3 — Milestone 13)
// ============================================================================

/**
 * Check if an assignment can be accepted.
 * Only 'pending' assignments can be accepted.
 */
export function canAcceptAssignment(assignment: { status: AssignmentStatus }): boolean {
  return assignment.status === 'ASSIGNED'
}

/**
 * Check if an assignment can be declined.
 * Only 'pending' assignments can be declined.
 */
export function canDeclineAssignment(_assignment: { status: AssignmentStatus }): boolean {
  return false
}

/**
 * Check if an assignment is overdue.
 * Accepts due_date (Assignment/MemberAssignmentView) or due_time (MemberAssignmentListItem).
 */
export function isAssignmentOverdue(assignment: {
  status: AssignmentStatus
  due_date?: string
  due_time?: string
}): boolean {
  const dueStr = assignment.due_date || assignment.due_time
  if (!dueStr || assignment.status === 'VERIFIED') {
    return false
  }
  return dueMoment(dueStr) < new Date()
}

/**
 * Check if an assignment is due soon (within N days).
 * Accepts due_date (Assignment/MemberAssignmentView) or due_time (MemberAssignmentListItem).
 * Default 3 days.
 */
export function isAssignmentDueSoon(
  assignment: { status: AssignmentStatus; due_date?: string; due_time?: string },
  days: number = 3,
): boolean {
  const dueStr = assignment.due_date || assignment.due_time
  if (!dueStr || assignment.status === 'VERIFIED') {
    return false
  }
  const dueDate = dueMoment(dueStr)
  const now = new Date()
  const diffTime = dueDate.getTime() - now.getTime()
  const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24))
  return diffDays > 0 && diffDays <= days
}

/**
 * Format assignment timeline as human-readable string.
 */
export function formatAssignmentTimeline(assignment: {
  assigned_date: string
  due_date?: string
  completion_date?: string
}): string {
  const assigned = formatActivityDate(assignment.assigned_date)
  const due = assignment.due_date ? formatActivityDate(assignment.due_date) : null
  const completed = assignment.completion_date ? formatActivityDate(assignment.completion_date) : null

  if (completed) {
    return `Assigned ${assigned} • Completed ${completed}`
  }
  if (due) {
    return `Assigned ${assigned} • Due ${due}`
  }
  return `Assigned ${assigned}`
}

/**
 * Calculate assignment progress percentage.
 * Based on hours completed vs estimated.
 */
export function calculateAssignmentProgress(
  assignment: { hours_estimated?: number; hours_completed?: number },
  _activity?: Activity,
): number {
  if (!assignment.hours_estimated || assignment.hours_estimated <= 0) {
    return 0
  }
  const completed = assignment.hours_completed || 0
  const progress = (completed / assignment.hours_estimated) * 100
  return Math.min(Math.round(progress), 100)
}

/**
 * Get due date color based on urgency.
 * Red for overdue, yellow for due soon, green otherwise.
 */
export function getDueDateColor(assignment: {
  status: AssignmentStatus
  due_date?: string
}): string {
  if (isAssignmentOverdue(assignment)) {
    return 'text-red-600'
  }
  if (isAssignmentDueSoon(assignment)) {
    return 'text-yellow-600'
  }
  return 'text-gray-600'
}

/**
 * Get due date badge color based on urgency.
 */
export function getDueDateBadgeColor(assignment: {
  status: AssignmentStatus
  due_date?: string
}): string {
  if (isAssignmentOverdue(assignment)) {
    return 'bg-red-100 text-red-800'
  }
  if (isAssignmentDueSoon(assignment)) {
    return 'bg-yellow-100 text-yellow-800'
  }
  return 'bg-gray-100 text-gray-800'
}

