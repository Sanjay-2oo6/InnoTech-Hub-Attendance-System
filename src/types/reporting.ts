/**
 * Reporting types — per API_contract.md → Reports & Analytics (admin only).
 * JSON report endpoints return the { success, message, data } envelope.
 * Export supports CSV and XLSX only (PDF/JSON forbidden); exports are synchronous.
 */

export type ReportType = 'ATTENDANCE' | 'PRESENCE' | 'VOLUNTEERS' | 'EVENTS'
export type ReportFormat = 'CSV' | 'XLSX'

export interface ApiEnvelope<T> {
  success: boolean
  message: string
  data: T
}

/** GET /reports/attendance → aggregate attendance stats. */
export interface AttendanceReport {
  /** People who were members by then; there is no sign-up per session. */
  total_registered: number
  checked_in: number
  checked_out: number
  absent: number
  pending_verification: number
}

/** GET /reports/presence → presence-monitoring stats for an event. */
export interface PresenceReport {
  volunteers_monitored: number
  boundary_exits: number
  successful_returns: number
  emergency_requests: number
  /** 0–100 */
  average_presence_percentage: number
}

/** GET /reports/volunteers → per-volunteer participation stats. */
export interface VolunteerReportItem {
  user_id: string
  name: string
  events_attended: number
  check_in_count: number
  check_out_count: number
  boundary_exits: number
  emergency_requests: number
  completed_activities: number
  block_status: string
}

/** GET /reports/events → per-event summary stats. */
export interface EventReportItem {
  event_id: string
  event_name: string
  registered_volunteers: number
  checked_in: number
  checked_out: number
  /** 0–100 */
  presence_rate: number
  activities_completed: number
}

/** GET /reports/activity-statistics → aggregate counts by assignment status. */
export interface ActivityStatistics {
  total_activities: number
  assigned: number
  in_progress: number
  under_review: number
  verified: number
  needs_changes: number
  cancelled: number
}
