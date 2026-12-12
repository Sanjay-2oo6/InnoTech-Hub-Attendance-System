/**
 * Hooks Index — Central export point for all React Query hooks
 * 
 * Re-exports all hooks for convenient importing:
 * import { useMemberActivities } from '@/hooks'
 */

// ========================================================================
// ACTIVITY QUERY HOOKS (Milestone 14)
// ========================================================================

export { useMemberActivities } from './use-member-activities'
export type { ActivityFilters } from '@/types/activity'

export { useActivityHistory } from './use-activity-history'
export type { ActivityHistoryFilters, ActivityHistoryResponse } from './use-activity-history'

// ========================================================================
// ACTIVITY MUTATION HOOKS (Milestone 14)
// ========================================================================

export { useStartActivity } from './use-start-activity'

// ========================================================================
// ASSIGNMENT PROGRESS TRACKING HOOKS (Module 4 - API Contract)
// ========================================================================

export { useAssignmentProgress, useAddProgressUpdate } from './use-activity-management'

// ========================================================================
// AUTHENTICATION HOOKS
// ========================================================================

export { useAuth } from './use-auth'
export { useLogin } from './use-login'

// ========================================================================
// ACTIVITY HISTORY HOOKS (Milestone 12)
// ========================================================================

export {
  useMemberActivityHistory,
  useVolunteerActivityHistory,
  useAttendanceActivityHistory,
} from './use-activity'

// ========================================================================
// ACTIVITY MANAGEMENT HOOKS (Milestone 13)
// ========================================================================

export {
  useCheckAssignmentConflicts, // DEPRECATED: Not in API Contract
  useActivityList,
  useActivity,
  useActivityAssignments,
  useSubmissionsForReview,
  useReviewDetail,
  useAssignmentReviews,
  useActivityTemplates,
  useActivityTemplate,
  useCreateActivity,
  useUpdateActivity,
  // useDeleteActivity, // REMOVED: Not in API Contract - use useArchiveActivity or useCancelActivity
  usePublishActivity,
  useCancelActivity,
  useArchiveActivity,
  useDuplicateActivity,
  useAssignMembers,
  useDeleteAssignment,
  useUpdateAssignment,
  useSubmitActivity,
  useReviewSubmission,
  useVerifyReview,
  useCreateActivityTemplate,
  useUpdateActivityTemplate,
  useDeleteActivityTemplate,
  useActivityTemplatesWithFilters,
  useTemplateDetail,
  useCreateTemplate,
  useUpdateTemplate,
  useDeleteTemplate,
  useApplyTemplate,
  useActivityStatistics,
  useActivitiesXlsx,
  useActivityXlsx,
} from './use-activity-management'

// ========================================================================
// MEMBER ASSIGNMENT HOOKS (Milestone 13)
// ========================================================================

export {
  useMemberAssignments,
  useMemberAssignment,
  useAcceptAssignment, // DEPRECATED: Not in API Contract - assignments are auto-accepted
  useDeclineAssignment, // DEPRECATED: Not in API Contract - use cancel assignment instead
} from './use-member-assignments'

// ========================================================================
// ATTENDANCE HOOKS
// ========================================================================

export { useAttendanceHistory } from './use-attendance'

// ========================================================================
// EVENT HOOKS
// ========================================================================

export { useEvents, useEvent } from './use-events'
export { useCreateEvent, useCloseEvent } from './use-event-mutation'

// ========================================================================
// UTILITY HOOKS
// ========================================================================

export { useCamera } from './use-camera'
export { useGeolocation } from './use-geolocation'
export { usePendingEvidenceQuery } from './use-offline-state'
export { useSynchronization, useAutoSyncOnConnect, useSyncTrigger } from './use-synchronization'
export { useOfflineCheckIn, useOfflineActivityProgress, useAutoSyncOnReconnect, useSyncTrigger as useSyncTriggerOffline, usePendingOperationCount } from './use-offline-operations'
export {
  usePresenceMonitoring,
  useParticipantPresenceHistory,
  MONITORING_REFRESH_INTERVAL,
} from './use-monitoring'
export { usePresenceHeartbeat } from './use-presence-heartbeat'
export {
  useNotifications,
  useNotification,
  useUnreadNotifications,
  useNotificationToaster,
  useMarkNotificationRead,
  useMarkAllNotificationsRead,
} from './use-notifications'
export {
  useAttendanceReport,
  usePresenceReport,
  useVolunteersReport,
  useEventsReport,
} from './use-reporting'

// ========================================================================
// EVIDENCE & FILE HANDLING HOOKS
// ========================================================================

export { useEvidenceUpload, useEvidenceGalleryQuery } from './use-evidence-upload'

// ========================================================================
// TICKET HOOKS
// ========================================================================

export {
  useTickets,
  useCreateTicket,
  useApproveTicket,
  useRejectTicket,
  useCancelTicket,
} from './use-tickets'

// ========================================================================
// VOLUNTEER-BLOCKING HOOKS (Phase 2)
// ========================================================================

export {
  useMyBlockStatus,
  useBlocks,
  useBlockDetail,
  useRemoveBlock,
} from './use-blocks'

