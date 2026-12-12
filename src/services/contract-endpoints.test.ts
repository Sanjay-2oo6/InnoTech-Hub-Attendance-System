/**
 * Contract-compliance tests for the thin API-call services.
 *
 * These assert the one thing each service is responsible for: calling the URL
 * the API contract documents, with the documented params, and unwrapping the
 * response envelope. A regression here (a renamed path, a dropped `.data`
 * unwrap, a wrong param name) is exactly the class of bug that otherwise only
 * surfaces against a live backend.
 *
 * `@/lib/api` is mocked, so no network is touched and response validation runs
 * against controlled, contract-shaped payloads.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { api } from '@/lib/api'

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api')
  return { ...actual, api: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() } }
})

const mockedApi = vi.mocked(api)

/** Wrap a payload in the { success, message, data } envelope the API uses. */
function envelope<T>(data: T) {
  return { data: { success: true, message: 'ok', data } }
}

beforeEach(() => vi.clearAllMocks())

describe('eventService', () => {
  it('lists sessions from GET /sessions', async () => {
    const { eventService } = await import('./event-service')
    mockedApi.get.mockResolvedValue({
      data: [
        {
          id: 's1',
          title: 'Cleanup',
          status: 'open',
          start_time: '2026-08-01T09:00:00Z',
          end_time: '2026-08-01T17:00:00Z',
        },
      ],
    })

    const result = await eventService.listEvents()

    expect(mockedApi.get).toHaveBeenCalledWith('/sessions')
    expect(result).toHaveLength(1)
    expect(result[0].id).toBe('s1')
  })

  it('closes a session via PATCH /sessions/{id}/close', async () => {
    const { eventService } = await import('./event-service')
    mockedApi.patch.mockResolvedValue({ data: { id: 's1', status: 'closed' } })

    const result = await eventService.closeEvent('s1')

    expect(mockedApi.patch).toHaveBeenCalledWith('/sessions/s1/close')
    expect(result.status).toBe('closed')
  })
})

describe('attendanceService', () => {
  it('posts a multipart check-in to /attendance/check-in', async () => {
    const { attendanceService } = await import('./attendance-service')
    mockedApi.post.mockResolvedValue({
      data: {
        id: 'att1',
        session_id: 's1',
        check_in_time: '2026-08-01T09:15:00Z',
        distance_meters: 12,
        gps_accuracy_meters: 5,
        final_status: 'present',
      },
    })

    const photo = new File(['x'], 'photo.jpg', { type: 'image/jpeg' })
    const result = await attendanceService.checkIn('s1', 12.9, 77.5, 6, photo)

    expect(mockedApi.post).toHaveBeenCalledWith(
      '/attendance/check-in',
      expect.any(FormData),
      expect.objectContaining({ headers: { 'Content-Type': 'multipart/form-data' } }),
    )
    // The multipart body must carry the contract's field names.
    const body = mockedApi.post.mock.calls[0][1] as FormData
    expect(body.get('session_id')).toBe('s1')
    expect(body.get('latitude')).toBe('12.9')
    expect(body.get('longitude')).toBe('77.5')
    expect(body.get('gps_accuracy_meters')).toBe('6')
    expect(body.get('photo')).toBeInstanceOf(File)
    expect(result.final_status).toBe('present')
  })

  it('reads history from GET /attendance/history', async () => {
    const { attendanceService } = await import('./attendance-service')
    mockedApi.get.mockResolvedValue({
      data: [
        {
          id: 'att1',
          session_id: 's1',
          session_title: 'Cleanup',
          check_in_time: '2026-08-01T09:15:00Z',
          check_out_time: null,
          checked_out: false,
          final_status: 'present',
        },
      ],
    })

    const result = await attendanceService.getAttendanceHistory()
    expect(mockedApi.get).toHaveBeenCalledWith('/attendance/history')
    expect(result[0].session_id).toBe('s1')
  })

  it('checks out via POST /attendance/check-out', async () => {
    const { attendanceService } = await import('./attendance-service')
    mockedApi.post.mockResolvedValue({ data: { id: 'att1' } })

    await attendanceService.checkOut('att1', { latitude: 17.4, longitude: 78.5, accuracy: 9 })

    expect(mockedApi.post).toHaveBeenCalledWith('/attendance/check-out', {
      attendance_id: 'att1',
      latitude: 17.4,
      longitude: 78.5,
      accuracy: 9,
    })
  })
})

describe('reportingService', () => {
  it('unwraps the envelope for GET /reports/attendance with filters', async () => {
    const { reportingService } = await import('./reporting-service')
    mockedApi.get.mockResolvedValue(
      envelope({
        total_registered: 10,
        checked_in: 8,
        checked_out: 6,
        absent: 2,
        pending_verification: 1,
      }),
    )

    const result = await reportingService.attendance({ event_id: 's1' })

    expect(mockedApi.get).toHaveBeenCalledWith('/reports/attendance', {
      params: { event_id: 's1' },
    })
    // The service must return `data.data`, not the whole envelope.
    expect(result.checked_in).toBe(8)
    expect((result as unknown as { success?: boolean }).success).toBeUndefined()
  })

  it('requests a blob for GET /reports/export', async () => {
    const { reportingService } = await import('./reporting-service')
    const blob = new Blob(['csv'])
    mockedApi.get.mockResolvedValue({ data: blob })

    const result = await reportingService.export('VOLUNTEERS', 'CSV')

    expect(mockedApi.get).toHaveBeenCalledWith('/reports/export', {
      params: { report: 'VOLUNTEERS', format: 'CSV' },
      responseType: 'blob',
    })
    expect(result).toBe(blob)
  })
})

describe('notificationService', () => {
  it('unwraps GET /notifications and passes filters', async () => {
    const { notificationService } = await import('./notification-service')
    mockedApi.get.mockResolvedValue(
      envelope([
        {
          id: 'n1',
          type: 'CHECK_IN',
          title: 'Checked in',
          message: 'ok',
          status: 'UNREAD',
          created_at: '2026-08-01T09:00:00Z',
        },
      ]),
    )

    const result = await notificationService.list({ status: 'UNREAD' })

    expect(mockedApi.get).toHaveBeenCalledWith('/notifications', {
      params: { status: 'UNREAD' },
    })
    expect(result[0].id).toBe('n1')
  })

  it('marks one read via PATCH /notifications/{id}/read', async () => {
    const { notificationService } = await import('./notification-service')
    mockedApi.patch.mockResolvedValue({ data: {} })

    await notificationService.markRead('n1')
    expect(mockedApi.patch).toHaveBeenCalledWith('/notifications/n1/read')
  })

  it('marks all read via PATCH /notifications/read-all', async () => {
    const { notificationService } = await import('./notification-service')
    mockedApi.patch.mockResolvedValue({ data: {} })

    await notificationService.markAllRead()
    expect(mockedApi.patch).toHaveBeenCalledWith('/notifications/read-all')
  })
})

describe('ticketService', () => {
  it('creates a ticket via POST /tickets and unwraps the envelope', async () => {
    const { ticketService } = await import('./ticket-service')
    mockedApi.post.mockResolvedValue(envelope({ id: 't1', status: 'PENDING' }))

    const result = await ticketService.create({
      attendance_id: 'att1',
      reason: 'Medical',
    } as never)

    expect(mockedApi.post).toHaveBeenCalledWith('/tickets', expect.objectContaining({
      attendance_id: 'att1',
    }))
    expect((result as { id: string }).id).toBe('t1')
  })

  it.each([
    ['approve', '/tickets/t1/approve'],
    ['reject', '/tickets/t1/reject'],
    ['cancel', '/tickets/t1/cancel'],
  ])('%s posts to %s', async (method, path) => {
    const { ticketService } = await import('./ticket-service')
    mockedApi.post.mockResolvedValue({ data: {} })

    await (ticketService as unknown as Record<string, (id: string) => Promise<void>>)[method]('t1')
    expect(mockedApi.post).toHaveBeenCalledWith(path)
  })
})

describe('activityManagementService', () => {
  it('assigns members and reports how many were added', async () => {
    const { activityManagementService } = await import('./activity-management-service')
    mockedApi.post.mockResolvedValue(envelope({ activity_id: 'a1', assigned_members: 2 }))

    expect(await activityManagementService.assignMembers('a1', ['u1', 'u2'])).toBe(2)
    expect(mockedApi.post).toHaveBeenCalledWith('/activities/a1/assign', {
      member_ids: ['u1', 'u2'],
    })
  })

  it('reads the assigned members out of the envelope', async () => {
    const { activityManagementService } = await import('./activity-management-service')
    mockedApi.get.mockResolvedValue(
      envelope([
        {
          assignment_id: 'as1',
          member_id: 'u1',
          member_name: 'Asha Rao',
          status: 'ASSIGNED',
          assigned_at: '2026-08-01T09:15:00Z',
        },
      ]),
    )

    expect(await activityManagementService.getActivityAssignments('a1')).toEqual([
      expect.objectContaining({
        id: 'as1',
        assigned_to_user_id: 'u1',
        assigned_to_name: 'Asha Rao',
        status: 'ASSIGNED',
      }),
    ])
  })

  it("carries the reviewer's remarks on the assignment", async () => {
    const { activityManagementService } = await import('./activity-management-service')
    mockedApi.get.mockResolvedValue(
      envelope({
        assignment_id: 'as1',
        activity_id: 'a1',
        member_id: 'u1',
        member_name: 'Asha Rao',
        status: 'NEEDS_CHANGES',
        started_at: null,
        submitted_at: null,
        verified_at: null,
        assigned_at: '2026-08-01T09:15:00Z',
        latest_review: {
          decision: 'NEEDS_CHANGES',
          remarks: 'Photo is blurred',
          reviewed_at: '2026-08-02T09:15:00Z',
          reviewer_name: 'Admin',
        },
      }),
    )

    expect(await activityManagementService.getAssignmentDetail('as1')).toMatchObject({
      assigned_to_name: 'Asha Rao',
      review_status: 'NEEDS_CHANGES',
      admin_remarks: 'Photo is blurred',
      verified_by_name: undefined,
    })
  })
})

describe('authService', () => {
  it('logs in via POST /auth/login and validates the response', async () => {
    const { authService } = await import('./auth-service')
    mockedApi.post.mockResolvedValue({
      data: {
        access_token: 'tok',
        token_type: 'bearer',
        expires_in_minutes: 60,
        user: { id: '1', full_name: 'A', email: 'a@b.c', role: 'ADMIN' },
      },
    })

    const result = await authService.login({ email: 'a@b.c', password: 'x' })

    expect(mockedApi.post).toHaveBeenCalledWith('/auth/login', { email: 'a@b.c', password: 'x' })
    // Role is normalised to lowercase by the auth schema.
    expect(result.user.role).toBe('admin')
  })

  it('reads the current user from GET /me', async () => {
    const { authService } = await import('./auth-service')
    mockedApi.get.mockResolvedValue({
      data: { id: '1', full_name: 'A', email: 'a@b.c', role: 'member' },
    })

    const result = await authService.getCurrentUser()
    expect(mockedApi.get).toHaveBeenCalledWith('/me')
    expect(result.role).toBe('member')
  })
})
