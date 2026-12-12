/**
 * Runtime contracts for the remaining API domains.
 *
 * Design choices:
 *  • Objects use `.passthrough()` so a backend that ADDS a field does not break
 *    the client. We validate what we depend on, not the entire payload — an
 *    over-strict client turns additive, backwards-compatible server changes
 *    into outages.
 *  • Enums that the contract documents inconsistently (notification `type`)
 *    stay permissive strings; the UI already maps unknown values to a default.
 *  • Fields the UI genuinely relies on (ids, statuses, timestamps) are required.
 */

import { z } from 'zod'

/** Standard { success, message, data } envelope used by Phase-2 endpoints. */
export function envelopeSchema<S extends z.ZodTypeAny>(dataSchema: S) {
  return z
    .object({
      success: z.boolean().optional(),
      message: z.string().optional(),
      data: dataSchema,
    })
    .passthrough()
}

/* ── Events / sessions ─────────────────────────────────────────────────── */

export const eventStatusSchema = z.enum(['scheduled', 'open', 'closed'])

export const eventSummarySchema = z
  .object({
    id: z.string().min(1),
    title: z.string(),
    status: eventStatusSchema,
    date: z.string().optional(),
    start_time: z.string(),
    end_time: z.string(),
  })
  .passthrough()

export const eventListSchema = z.array(eventSummarySchema)

/**
 * Shared event configuration. Numeric policy fields (grace periods, intervals)
 * drive check-in logic, so they must actually be numbers.
 * 
 * Note: The request payload uses `boundary`, but the response always returns
 * `geojson` (the normalized storage format) and optionally `captured_points`
 * (when boundary_type was CAPTURED_POINTS).
 */
const eventConfigSchema = eventSummarySchema
  .extend({
    date: z.string(),
    purpose: z.string().nullish(), // Backend returns null when purpose is not provided
    grace_period_minutes: z.number(),
    boundary_type: z.enum(['GEOJSON', 'CAPTURED_POINTS']),
    geojson: z.unknown(), // Backend always returns geojson (normalized)
    captured_points: z.unknown().optional(), // Backend returns captured_points when boundary_type was CAPTURED_POINTS
    gps_update_interval: z.number(),
    outside_grace_period: z.number(),
    auto_timeout_minutes: z.number(),
  })
  .passthrough()

/** POST /sessions response — includes creation audit fields. */
export const eventSchema = eventConfigSchema
  .extend({
    created_by: z.string(),
    created_at: z.string(),
  })
  .passthrough()

export const sessionCheckInSchema = z
  .object({
    id: z.string(),
    member_id: z.string(),
    member_name: z.string(),
    check_in_time: z.string(),
    distance_meters: z.number(),
    gps_accuracy_meters: z.number(),
    final_status: z.enum(['present', 'late', 'pending_verification', 'rejected']),
  })
  .passthrough()

/**
 * GET /sessions/{id}. The contract's detail example omits the creation audit
 * fields (they appear only on the POST response), so they are optional here.
 */
export const eventDetailSchema = eventConfigSchema
  .extend({
    created_by: z.string().optional(),
    created_at: z.string().optional(),
    attendance_records: z.array(sessionCheckInSchema).default([]),
  })
  .passthrough()

export const closeEventResponseSchema = z
  .object({
    id: z.string(),
    status: eventStatusSchema,
  })
  .passthrough()

/* ── Attendance ────────────────────────────────────────────────────────── */

export const attendanceStatusSchema = z.enum([
  'present',
  'late',
  'pending_verification',
  'rejected',
])

export const checkInResponseSchema = z
  .object({
    id: z.string(),
    session_id: z.string(),
    check_in_time: z.string(),
    distance_meters: z.number(),
    gps_accuracy_meters: z.number(),
    final_status: attendanceStatusSchema,
    flag_reason: z.string().nullable().optional(),
  })
  .passthrough()

export const attendanceHistorySchema = z.array(
  z
    .object({
      id: z.string(),
      session_id: z.string(),
      session_title: z.string(),
      check_in_time: z.string(),
      check_out_time: z.string().nullable(),
      checked_out: z.boolean(),
      final_status: attendanceStatusSchema,
    })
    .passthrough(),
)

/* ── Notifications ─────────────────────────────────────────────────────── */

export const notificationSchema = z
  .object({
    id: z.string(),
    // The contract lists two competing enum sets; accept any string and let the
    // UI map unknown values (see lib/notification-utils.ts).
    type: z.string(),
    title: z.string(),
    message: z.string(),
    status: z.enum(['UNREAD', 'READ', 'EXPIRED']),
    created_at: z.string(),
  })
  .passthrough()

export const notificationListSchema = z.array(notificationSchema)

/* ── Emergency tickets ─────────────────────────────────────────────────── */

export const ticketSchema = z
  .object({
    id: z.string(),
  })
  .passthrough()

export const ticketListSchema = z.array(ticketSchema)

/* ── Evidence ──────────────────────────────────────────────────────────── */

/**
 * GET /assignments/{assignmentId}/evidence response shape per API contract:
 * { success, message, data: { photos: [...], videos: [...] } }
 */
const evidencePhotoItemSchema = z
  .object({
    id: z.string(),
    url: z.string(),
    file_size_bytes: z.number(),
    mime_type: z.string(),
    captured_at: z.string(),
  })
  .passthrough()

const evidenceVideoItemSchema = z
  .object({
    id: z.string(),
    url: z.string(),
    file_size_bytes: z.number(),
    mime_type: z.string(),
    // null for every uploaded video: the upload endpoint does not receive a length
    duration_seconds: z.number().nullish(),
    captured_at: z.string(),
  })
  .passthrough()

export const evidenceListResponseSchema = z
  .object({
    data: z
      .object({
        photos: z.array(evidencePhotoItemSchema).default([]),
        videos: z.array(evidenceVideoItemSchema).default([]),
      })
      .passthrough(),
  })
  .passthrough()

/**
 * POST /assignments/{assignmentId}/photos|videos response shape:
 * { success, message, data: { uploaded: number } }
 */
export const evidenceUploadResponseSchema = z
  .object({
    data: z.object({ uploaded: z.number() }).passthrough(),
  })
  .passthrough()
