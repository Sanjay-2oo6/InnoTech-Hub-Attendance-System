import { describe, it, expect } from 'vitest'
import {
  aggregateEventMonitoring,
  buildPresenceTimeline,
  derivePresenceAlerts,
  deriveMonitoringHealth,
  eventTime,
  groupPresenceByStatus,
  latestEventPerParticipant,
  mapStatusToPresenceState,
  mapStatusToTimelineType,
  secondsSince,
  toParticipantPresence,
  type ContractPresenceEvent,
} from './presence-aggregation'

const NOW = new Date('2026-08-02T12:00:00Z')

function ev(over: Partial<ContractPresenceEvent> & { attendance_id: string }): ContractPresenceEvent {
  return {
    status: 'PRESENCE_OK',
    captured_at: '2026-08-02T11:59:00Z',
    inside_boundary: true,
    ...over,
  }
}

describe('eventTime', () => {
  it('prefers captured_at', () => {
    expect(eventTime(ev({ attendance_id: 'a', captured_at: 'X', timestamp: 'Y' }))).toBe('X')
  })

  it('prefers server time, so a phone with the wrong clock cannot reorder events', () => {
    expect(eventTime(ev({ attendance_id: 'a', recorded_at: 'S', captured_at: 'X' }))).toBe('S')
  })

  it('falls back to timestamp', () => {
    const e = ev({ attendance_id: 'a', timestamp: 'Y' })
    delete e.captured_at
    expect(eventTime(e)).toBe('Y')
  })

  it('returns empty string when neither is present', () => {
    const e = ev({ attendance_id: 'a' })
    delete e.captured_at
    expect(eventTime(e)).toBe('')
  })
})

describe('mapStatusToPresenceState', () => {
  it.each([
    ['CHECK_IN', 'present'],
    ['PRESENCE_OK', 'present'],
    ['RETURNED', 'present'],
    ['ACTIVE', 'present'],
    ['LEFT', 'temporarily_absent'],
    ['OUTSIDE', 'temporarily_absent'],
    ['CHECK_OUT', 'left'],
    ['COMPLETED', 'left'],
  ])('%s → %s', (status, expected) => {
    expect(mapStatusToPresenceState(status)).toBe(expected)
  })

  it('treats DISCONNECTED as unknown, not absent', () => {
    // Not knowing where someone is differs from knowing they left.
    expect(mapStatusToPresenceState('DISCONNECTED')).toBe('unknown')
  })

  it('treats an unrecognised status as unknown', () => {
    expect(mapStatusToPresenceState('TELEPORTED')).toBe('unknown')
  })
})

describe('mapStatusToTimelineType', () => {
  it('maps returns distinctly from leaves', () => {
    expect(mapStatusToTimelineType('LEFT')).toBe('left_boundary')
    expect(mapStatusToTimelineType('RETURNED')).toBe('returned_boundary')
  })
})

describe('secondsSince', () => {
  it('measures elapsed seconds', () => {
    expect(secondsSince('2026-08-02T11:58:00Z', NOW)).toBe(120)
  })

  it('never returns a negative age for a future stamp', () => {
    expect(secondsSince('2026-08-02T12:05:00Z', NOW)).toBe(0)
  })

  it('returns 0 for an unparseable stamp', () => {
    expect(secondsSince('not-a-date', NOW)).toBe(0)
  })
})

describe('latestEventPerParticipant', () => {
  it('keeps the newest event per attendance record regardless of array order', () => {
    const events = [
      ev({ attendance_id: 'a', status: 'CHECK_IN', captured_at: '2026-08-02T10:00:00Z' }),
      ev({ attendance_id: 'a', status: 'LEFT', captured_at: '2026-08-02T11:00:00Z' }),
      // Deliberately out of order — the API does not promise sorting.
      ev({ attendance_id: 'a', status: 'PRESENCE_OK', captured_at: '2026-08-02T10:30:00Z' }),
    ]
    const latest = latestEventPerParticipant(events)
    expect(latest.size).toBe(1)
    expect(latest.get('a')?.status).toBe('LEFT')
  })

  it('tracks participants independently', () => {
    const latest = latestEventPerParticipant([
      ev({ attendance_id: 'a' }),
      ev({ attendance_id: 'b' }),
    ])
    expect(latest.size).toBe(2)
  })
})

describe('toParticipantPresence', () => {
  it('flags no warning for a fresh report', () => {
    const p = toParticipantPresence(
      ev({ attendance_id: 'a', captured_at: '2026-08-02T11:59:00Z' }),
      { now: NOW },
    )
    expect(p.warning_level).toBe('none')
    expect(p.status).toBe('present')
  })

  it('escalates to away_warning past the stale threshold', () => {
    const p = toParticipantPresence(
      ev({ attendance_id: 'a', captured_at: '2026-08-02T11:53:00Z' }),
      { now: NOW, staleAfterSeconds: 300 },
    )
    expect(p.warning_level).toBe('away_warning')
  })

  it('escalates to extended_absence at double the threshold', () => {
    const p = toParticipantPresence(
      ev({ attendance_id: 'a', captured_at: '2026-08-02T11:45:00Z' }),
      { now: NOW, staleAfterSeconds: 300 },
    )
    expect(p.warning_level).toBe('extended_absence')
  })

  it('does not warn about a participant who has completed', () => {
    // Someone who checked out is expected to stop reporting.
    const p = toParticipantPresence(
      ev({ attendance_id: 'a', status: 'CHECK_OUT', captured_at: '2026-08-02T09:00:00Z' }),
      { now: NOW, staleAfterSeconds: 300 },
    )
    expect(p.status).toBe('left')
    expect(p.warning_level).toBe('none')
  })

  it('marks a participant outside the boundary as unverified', () => {
    const p = toParticipantPresence(
      ev({ attendance_id: 'a', inside_boundary: false }),
      { now: NOW },
    )
    expect(p.is_verified).toBe(false)
  })

  it('uses the backend name when provided', () => {
    expect(
      toParticipantPresence(ev({ attendance_id: 'abcdef123', user_name: 'Jane Doe' }), { now: NOW })
        .user_name,
    ).toBe('Jane Doe')
  })

  it('falls back to a short id when no name is joined', () => {
    expect(
      toParticipantPresence(ev({ attendance_id: 'abcdef123456' }), { now: NOW }).user_name,
    ).toBe('Participant abcdef12')
  })
})

describe('groupPresenceByStatus', () => {
  const events = [
    ev({ attendance_id: 'p1', status: 'PRESENCE_OK' }),
    ev({ attendance_id: 'p2', status: 'LEFT' }),
    ev({ attendance_id: 'p3', status: 'CHECK_OUT' }),
    ev({ attendance_id: 'p4', status: 'DISCONNECTED' }),
  ]

  it('routes each participant to exactly one bucket', () => {
    const summary = groupPresenceByStatus(events, { now: NOW })
    expect(summary.present.map((p) => p.user_id)).toEqual(['p1'])
    expect(summary.temporarily_absent.map((p) => p.user_id)).toEqual(['p2'])
    expect(summary.completed.map((p) => p.user_id)).toEqual(['p3'])
    expect(summary.awaiting_action.map((p) => p.user_id)).toEqual(['p4'])
  })

  it('counts a participant once even with many events', () => {
    const summary = groupPresenceByStatus(
      [
        ev({ attendance_id: 'p1', status: 'CHECK_IN', captured_at: '2026-08-02T10:00:00Z' }),
        ev({ attendance_id: 'p1', status: 'PRESENCE_OK', captured_at: '2026-08-02T11:00:00Z' }),
      ],
      { now: NOW },
    )
    expect(summary.present).toHaveLength(1)
  })

  it('handles an empty event list', () => {
    const summary = groupPresenceByStatus([], { now: NOW })
    expect(summary.present).toEqual([])
    expect(summary.awaiting_action).toEqual([])
  })
})

describe('derivePresenceAlerts', () => {
  it('produces no alerts for a healthy event', () => {
    const summary = groupPresenceByStatus([ev({ attendance_id: 'p1' })], { now: NOW })
    expect(derivePresenceAlerts(summary)).toEqual([])
  })

  it('alerts on participants who stopped reporting', () => {
    const summary = groupPresenceByStatus([ev({ attendance_id: 'p1', status: 'DISCONNECTED' })], {
      now: NOW,
    })
    expect(derivePresenceAlerts(summary).join(' ')).toMatch(/stopped sending location/i)
  })

  it('alerts on participants outside the boundary', () => {
    const summary = groupPresenceByStatus([ev({ attendance_id: 'p1', status: 'LEFT' })], {
      now: NOW,
    })
    expect(derivePresenceAlerts(summary).join(' ')).toMatch(/outside the boundary/i)
  })

  it('alerts on extended silence', () => {
    const summary = groupPresenceByStatus(
      [ev({ attendance_id: 'p1', captured_at: '2026-08-02T11:00:00Z' })],
      { now: NOW, staleAfterSeconds: 300 },
    )
    expect(derivePresenceAlerts(summary).join(' ')).toMatch(/extended period/i)
  })

  it('uses singular wording for one participant', () => {
    const summary = groupPresenceByStatus([ev({ attendance_id: 'p1', status: 'LEFT' })], {
      now: NOW,
    })
    expect(derivePresenceAlerts(summary).join(' ')).toContain('1 participant ')
  })
})

describe('deriveMonitoringHealth', () => {
  it('is healthy when everyone is present', () => {
    const summary = groupPresenceByStatus([ev({ attendance_id: 'p1' })], { now: NOW })
    expect(deriveMonitoringHealth(summary)).toBe('healthy')
  })

  it('warns when someone is outside the boundary', () => {
    const summary = groupPresenceByStatus(
      [ev({ attendance_id: 'p1' }), ev({ attendance_id: 'p2', status: 'LEFT' })],
      { now: NOW },
    )
    expect(deriveMonitoringHealth(summary)).toBe('warning')
  })

  it('is critical when the unknown outnumber the tracked', () => {
    const summary = groupPresenceByStatus(
      [
        ev({ attendance_id: 'p1', status: 'DISCONNECTED' }),
        ev({ attendance_id: 'p2', status: 'DISCONNECTED' }),
        ev({ attendance_id: 'p3', status: 'PRESENCE_OK' }),
      ],
      { now: NOW },
    )
    expect(deriveMonitoringHealth(summary)).toBe('critical')
  })

  it('is healthy for an event with no participants yet', () => {
    expect(deriveMonitoringHealth(groupPresenceByStatus([], { now: NOW }))).toBe('healthy')
  })
})

describe('buildPresenceTimeline', () => {
  it('orders newest first', () => {
    const timeline = buildPresenceTimeline([
      ev({ attendance_id: 'p1', captured_at: '2026-08-02T10:00:00Z' }),
      ev({ attendance_id: 'p1', captured_at: '2026-08-02T11:00:00Z' }),
    ])
    expect(timeline[0].timestamp).toBe('2026-08-02T11:00:00Z')
  })

  it('carries a human-readable message and location details', () => {
    const [entry] = buildPresenceTimeline([
      ev({ attendance_id: 'p1', status: 'RETURNED', latitude: 1, longitude: 2, accuracy: 5 }),
    ])
    expect(entry.message).toMatch(/returned/i)
    expect(entry.event_type).toBe('returned_boundary')
    expect(entry.details).toMatchObject({ latitude: 1, longitude: 2, accuracy: 5 })
  })

  it('synthesises a stable id when the backend omits one', () => {
    const [entry] = buildPresenceTimeline([ev({ attendance_id: 'p1' })])
    expect(entry.id).toContain('p1')
  })
})

describe('aggregateEventMonitoring', () => {
  const events = [
    ev({ attendance_id: 'p1', status: 'PRESENCE_OK' }),
    ev({ attendance_id: 'p2', status: 'LEFT' }),
    ev({ attendance_id: 'p3', status: 'CHECK_OUT' }),
  ]

  it('counts participants once each and reports per-bucket totals', () => {
    const monitoring = aggregateEventMonitoring('sess-1', events, { now: NOW })
    expect(monitoring.total_participants).toBe(3)
    expect(monitoring.present_count).toBe(1)
    expect(monitoring.absent_count).toBe(1)
    expect(monitoring.completed_count).toBe(1)
  })

  it('uses the supplied session name and window', () => {
    const monitoring = aggregateEventMonitoring('sess-1', events, {
      now: NOW,
      eventName: 'Beach Cleanup',
      startTime: '2026-08-02T08:00:00Z',
      endTime: '2026-08-02T16:00:00Z',
    })
    expect(monitoring.event_name).toBe('Beach Cleanup')
    expect(monitoring.expected_duration_seconds).toBe(8 * 3600)
    expect(monitoring.elapsed_seconds).toBe(4 * 3600)
  })

  it('populates alerts rather than leaving them undefined', () => {
    // The previous aggregator never set this field, so the dashboard's alert
    // banner could not render regardless of the data.
    const monitoring = aggregateEventMonitoring('sess-1', events, { now: NOW })
    expect(Array.isArray(monitoring.monitoring_alerts)).toBe(true)
    expect(monitoring.monitoring_alerts?.length).toBeGreaterThan(0)
  })

  it('handles an event with no presence data', () => {
    const monitoring = aggregateEventMonitoring('sess-1', [], { now: NOW })
    expect(monitoring.total_participants).toBe(0)
    expect(monitoring.monitoring_alerts).toEqual([])
  })
})

describe('events as GET /presence returns them', () => {
  // One person who checked in, then checked out; check-in carries no device time.
  const events: ContractPresenceEvent[] = [
    {
      attendance_id: 'p1',
      user_name: 'Asha Rao',
      event_type: 'CHECK_OUT',
      status: 'COMPLETED',
      recorded_at: '2026-08-02T11:30:00Z',
      captured_at: null,
    },
    {
      attendance_id: 'p1',
      user_name: 'Asha Rao',
      event_type: 'CHECK_IN',
      status: 'ACTIVE',
      recorded_at: '2026-08-02T10:00:00Z',
      captured_at: null,
    },
  ]

  it('counts somebody whose only event is their check-in', () => {
    const summary = groupPresenceByStatus([events[1]], { now: NOW })
    expect(summary.present.map((p) => p.user_name)).toEqual(['Asha Rao'])
  })

  it('reports check-in time and time on site, not the last update', () => {
    const [person] = groupPresenceByStatus(events, { now: NOW }).completed
    expect(person.check_in_time).toBe('2026-08-02T10:00:00Z')
    expect(person.last_location_time).toBe('2026-08-02T11:30:00Z')
    expect(person.duration_seconds).toBe(90 * 60)
  })

  it('names check-in and check-out in the timeline', () => {
    expect(buildPresenceTimeline(events).map((e) => e.message)).toEqual([
      'Checked out',
      'Checked in',
    ])
  })
})
