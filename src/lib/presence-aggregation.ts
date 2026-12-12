/**
 * Presence aggregation.
 *
 * The contract exposes raw presence events (`GET /presence`) and no aggregate
 * endpoint, so the dashboard's counts, groupings and timeline are derived on
 * the client. This module holds that derivation as pure functions:
 *
 *  • it is testable without a network or a React tree, and
 *  • it lets the page issue ONE request and derive all three views from it.
 *    Previously three hooks each fetched the same `GET /presence?event_id=`
 *    payload and aggregated it differently — triple the traffic, and three
 *    caches that could disagree with each other mid-poll.
 *
 * When the backend gains a real aggregate endpoint (see
 * docs/BACKEND_REQUIREMENTS.md §7) these functions are the seam to delete.
 */

import type {
  EventMonitoring,
  MonitoringSummary,
  ParticipantPresence,
  PresenceState,
  TimelineEvent,
  TimelineEventType,
} from '@/types/monitoring'

/** Raw shape returned by GET /presence. */
export interface ContractPresenceEvent {
  id?: string
  attendance_id: string
  /** What happened; `status` is the state it left the participant in. */
  event_type?: 'CHECK_IN' | 'LOCATION_UPDATE' | 'LEFT' | 'RETURNED' | 'CHECK_OUT' | 'DISCONNECTED'
  status:
    | 'CHECK_IN'
    | 'PRESENCE_OK'
    | 'LEFT'
    | 'RETURNED'
    | 'CHECK_OUT'
    | 'ACTIVE'
    | 'OUTSIDE'
    | 'DISCONNECTED'
    | 'COMPLETED'
  inside_boundary?: boolean
  /** When the server received it. */
  recorded_at?: string
  /** When the device took the reading. Absent on check-in events. */
  captured_at?: string | null
  latitude?: number
  longitude?: number
  accuracy?: number
  provider?: string
  timestamp?: string
  /** Present when the backend joins the volunteer; falls back to the id. */
  user_name?: string | null
}

/**
 * When an event happened. Server time comes first: it is on every event, and
 * ordering by device clocks would let a phone with the wrong time appear to
 * have moved before it checked in.
 */
export function eventTime(event: ContractPresenceEvent): string {
  return event.recorded_at ?? event.captured_at ?? event.timestamp ?? ''
}

/** The name of what happened: arriving and leaving matter more than the state after. */
function timelineStatus(event: ContractPresenceEvent): string {
  return event.event_type === 'CHECK_IN' || event.event_type === 'CHECK_OUT'
    ? event.event_type
    : event.status
}

export function mapStatusToPresenceState(status: string): PresenceState {
  switch (status) {
    case 'CHECK_IN':
    case 'PRESENCE_OK':
    case 'RETURNED':
    case 'ACTIVE':
      return 'present'
    case 'LEFT':
    case 'OUTSIDE':
      return 'temporarily_absent'
    case 'CHECK_OUT':
    case 'COMPLETED':
      return 'left'
    default:
      // DISCONNECTED and anything unrecognised: we genuinely do not know where
      // this person is, which is different from knowing they are absent.
      return 'unknown'
  }
}

export function mapStatusToTimelineType(status: string): TimelineEventType {
  switch (status) {
    case 'CHECK_IN':
      return 'checked_in'
    case 'LEFT':
    case 'OUTSIDE':
      return 'left_boundary'
    case 'RETURNED':
      return 'returned_boundary'
    case 'CHECK_OUT':
    case 'COMPLETED':
      return 'check_out'
    default:
      return 'system_message'
  }
}

export function mapStatusToMessage(status: string): string {
  switch (status) {
    case 'CHECK_IN':
      return 'Checked in'
    case 'PRESENCE_OK':
      return 'Inside boundary'
    case 'LEFT':
    case 'OUTSIDE':
      return 'Left the boundary'
    case 'RETURNED':
      return 'Returned to the boundary'
    case 'CHECK_OUT':
      return 'Checked out'
    case 'DISCONNECTED':
      return 'Location updates stopped'
    case 'ACTIVE':
      return 'Presence confirmed'
    case 'COMPLETED':
      return 'Attendance completed'
    default:
      return status
  }
}

/** Display name for a participant, falling back to a short id. */
function participantName(event: ContractPresenceEvent): string {
  return event.user_name ?? `Participant ${event.attendance_id.slice(0, 8)}`
}

/**
 * The latest event per attendance record — the participant's current state.
 * Events are not guaranteed to arrive ordered, so this compares timestamps
 * rather than trusting array order.
 */
export function latestEventPerParticipant(
  events: readonly ContractPresenceEvent[],
): Map<string, ContractPresenceEvent> {
  const latest = new Map<string, ContractPresenceEvent>()
  for (const event of events) {
    const existing = latest.get(event.attendance_id)
    const eventTimestamp = eventTime(event)
    const existingTimestamp = existing ? eventTime(existing) : ''
    
    // Skip events with invalid timestamps
    if (!eventTimestamp || !isValidTimestamp(eventTimestamp)) continue
    
    if (!existing || new Date(eventTimestamp) >= new Date(existingTimestamp)) {
      latest.set(event.attendance_id, event)
    }
  }
  return latest
}

/** Validate that a timestamp string is valid */
function isValidTimestamp(timestamp: string): boolean {
  const date = new Date(timestamp)
  return date instanceof Date && !isNaN(date.getTime())
}

/** How long since this participant last reported, in seconds. */
export function secondsSince(iso: string, now: Date): number {
  const then = new Date(iso).getTime()
  if (!Number.isFinite(then)) return 0
  return Math.max(0, Math.floor((now.getTime() - then) / 1000))
}

export interface AggregationOptions {
  /** Wall-clock reference; injectable so tests are deterministic. */
  now?: Date
  /** Session title, when the caller already has it. */
  eventName?: string
  /** Scheduled window, used for the progress bar. */
  startTime?: string
  endTime?: string
  /**
   * Seconds without a location update after which a participant is treated as
   * stale. Defaults to 5 minutes; the session's `gps_update_interval` is a
   * better source when available.
   */
  staleAfterSeconds?: number
}

const DEFAULT_STALE_AFTER_SECONDS = 300

/** When each participant was first seen, which is when they checked in. */
function firstSeenPerParticipant(events: readonly ContractPresenceEvent[]): Map<string, string> {
  const first = new Map<string, string>()
  for (const event of events) {
    const time = eventTime(event)
    const existing = first.get(event.attendance_id)
    if (isValidTimestamp(time) && (!existing || new Date(time) < new Date(existing))) {
      first.set(event.attendance_id, time)
    }
  }
  return first
}

export function toParticipantPresence(
  event: ContractPresenceEvent,
  options: AggregationOptions = {},
  checkInTime: string = eventTime(event),
): ParticipantPresence {
  const now = options.now ?? new Date()
  const staleAfter = options.staleAfterSeconds ?? DEFAULT_STALE_AFTER_SECONDS
  const lastSeen = eventTime(event)
  
  // Calculate age in seconds, ensuring valid timestamp handling
  let age = 0
  if (lastSeen) {
    const lastSeenDate = new Date(lastSeen)
    const nowDate = new Date(now)
    
    // Validate both timestamps
    if (isValidTimestamp(lastSeen) && !isNaN(nowDate.getTime())) {
      age = Math.max(0, Math.floor((nowDate.getTime() - lastSeenDate.getTime()) / 1000))
    }
  }
  
  const state = mapStatusToPresenceState(event.status)

  // Warnings escalate with silence, but only while the person is supposed to
  // be on site — a completed participant who stops reporting is expected to.
  let warning: ParticipantPresence['warning_level'] = 'none'
  if (state !== 'left') {
    if (age >= staleAfter * 2) warning = 'extended_absence'
    else if (age >= staleAfter) warning = 'away_warning'
  }

  return {
    user_id: event.attendance_id,
    user_name: participantName(event),
    status: state,
    check_in_time: checkInTime,
    last_location_time: lastSeen,
    // Time on site: until they left, or until now if they have not.
    duration_seconds: secondsSince(checkInTime, state === 'left' ? new Date(lastSeen) : now),
    is_verified: event.inside_boundary !== false,
    warning_level: warning,
  }
}

export function groupPresenceByStatus(
  events: readonly ContractPresenceEvent[],
  options: AggregationOptions = {},
): MonitoringSummary {
  const summary: MonitoringSummary = {
    present: [],
    temporarily_absent: [],
    awaiting_action: [],
    completed: [],
  }

  const checkIns = firstSeenPerParticipant(events)
  for (const event of latestEventPerParticipant(events).values()) {
    const participant = toParticipantPresence(event, options, checkIns.get(event.attendance_id))
    switch (participant.status) {
      case 'present':
        summary.present.push(participant)
        break
      case 'temporarily_absent':
        summary.temporarily_absent.push(participant)
        break
      case 'left':
        summary.completed.push(participant)
        break
      default:
        // 'unknown' — a disconnected participant needs a human to look.
        summary.awaiting_action.push(participant)
    }
  }

  return summary
}

export function buildPresenceTimeline(
  events: readonly ContractPresenceEvent[],
): TimelineEvent[] {
  return events
    .map((event, index) => ({
      id: event.id ?? `presence-${event.attendance_id}-${index}`,
      event_type: mapStatusToTimelineType(timelineStatus(event)),
      user_id: event.attendance_id,
      user_name: participantName(event),
      timestamp: eventTime(event),
      message: mapStatusToMessage(timelineStatus(event)),
      details: {
        inside_boundary: event.inside_boundary,
        latitude: event.latitude,
        longitude: event.longitude,
        accuracy: event.accuracy,
      },
    }))
    .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
}

/**
 * Operational alerts derived from the grouped summary.
 *
 * Only states that need a human decision produce an alert; a healthy event
 * should produce none, so an empty list is meaningful rather than a bug.
 */
export function derivePresenceAlerts(summary: MonitoringSummary): string[] {
  const alerts: string[] = []

  if (summary.awaiting_action.length > 0) {
    alerts.push(
      `${summary.awaiting_action.length} participant${summary.awaiting_action.length === 1 ? '' : 's'} stopped sending location updates.`,
    )
  }

  const extended = [...summary.present, ...summary.temporarily_absent].filter(
    (p) => p.warning_level === 'extended_absence',
  )
  if (extended.length > 0) {
    alerts.push(
      `${extended.length} participant${extended.length === 1 ? '' : 's'} have not reported for an extended period.`,
    )
  }

  if (summary.temporarily_absent.length > 0) {
    alerts.push(
      `${summary.temporarily_absent.length} participant${summary.temporarily_absent.length === 1 ? '' : 's'} currently outside the boundary.`,
    )
  }

  return alerts
}

export type MonitoringHealth = 'healthy' | 'warning' | 'critical'

/**
 * Overall health indicator.
 *
 * Previously hardcoded to 'healthy' behind a TODO, which meant the dashboard
 * asserted everything was fine regardless of what the data said.
 */
export function deriveMonitoringHealth(summary: MonitoringSummary): MonitoringHealth {
  const active = summary.present.length + summary.temporarily_absent.length
  const unknown = summary.awaiting_action.length

  if (unknown > 0 && unknown >= active) return 'critical'
  if (unknown > 0) return 'warning'
  if (summary.temporarily_absent.length > 0) return 'warning'
  return 'healthy'
}

export function aggregateEventMonitoring(
  eventId: string,
  events: readonly ContractPresenceEvent[],
  options: AggregationOptions = {},
): EventMonitoring {
  const now = options.now ?? new Date()
  const summary = groupPresenceByStatus(events, options)
  const latest = latestEventPerParticipant(events)

  const times = events.map(eventTime).filter(Boolean).sort()
  const firstSeen = options.startTime ?? times[0] ?? now.toISOString()

  const expectedDuration =
    options.startTime && options.endTime
      ? Math.max(
          0,
          Math.floor(
            (new Date(options.endTime).getTime() - new Date(options.startTime).getTime()) / 1000,
          ),
        )
      : undefined

  return {
    event_id: eventId,
    event_name: options.eventName ?? `Event ${eventId.slice(0, 8)}`,
    status: 'active',
    start_time: firstSeen,
    current_time: now.toISOString(),
    elapsed_seconds: Math.max(
      0,
      Math.floor((now.getTime() - new Date(firstSeen).getTime()) / 1000),
    ),
    expected_duration_seconds: expectedDuration,
    total_participants: latest.size,
    present_count: summary.present.length,
    absent_count: summary.temporarily_absent.length,
    awaiting_action_count: summary.awaiting_action.length,
    completed_count: summary.completed.length,
    monitoring_alerts: derivePresenceAlerts(summary),
    last_sync_time: now.toISOString(),
  }
}
