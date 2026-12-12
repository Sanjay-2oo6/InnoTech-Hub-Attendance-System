import { afterEach, describe, it, expect, vi } from 'vitest'
import {
  canArchive,
  canAssign,
  canCancel,
  canEdit,
  canPublish,
  getActivityStatusLabel,
  getAvailableTransitions,
  getCategoryLabel,
  getPriorityLabel,
  getReviewStatusColor,
  getReviewStatusLabel,
  isAssignmentOverdue,
  toActivityRequest,
  validateActivityCreation,
} from './activity-utils'
import type { Activity, ActivityStatus } from '@/types/activity'

function activity(status: ActivityStatus): Activity {
  return {
    id: 'a1',
    title: 'Test',
    description: 'd',
    category: 'other',
    priority: 'medium',
    status,
    created_by: 'u1',
    created_by_name: 'Admin',
    created_date: '2026-08-01T00:00:00Z',
  } as Activity
}

/**
 * Lifecycle guards are the rules behind the admin action buttons and the edit
 * route. They must match the backend's state machine exactly, so each is
 * asserted for every status rather than a happy-path sample.
 */
describe('lifecycle guards', () => {
  const statuses: ActivityStatus[] = ['DRAFT', 'PUBLISHED', 'CANCELLED', 'ARCHIVED']

  it('canPublish / canEdit only for DRAFT', () => {
    for (const s of statuses) {
      const expected = s === 'DRAFT'
      expect(canPublish(activity(s))).toBe(expected)
      expect(canEdit(activity(s))).toBe(expected)
    }
  })

  it('canCancel only for PUBLISHED', () => {
    expect(canCancel(activity('PUBLISHED'))).toBe(true)
    expect(canCancel(activity('DRAFT'))).toBe(false)
    expect(canCancel(activity('CANCELLED'))).toBe(false)
    expect(canCancel(activity('ARCHIVED'))).toBe(false)
  })

  it('canArchive only for CANCELLED', () => {
    expect(canArchive(activity('CANCELLED'))).toBe(true)
    expect(canArchive(activity('DRAFT'))).toBe(false)
    expect(canArchive(activity('PUBLISHED'))).toBe(false)
    expect(canArchive(activity('ARCHIVED'))).toBe(false)
  })

  it('canAssign only for PUBLISHED', () => {
    expect(canAssign(activity('PUBLISHED'))).toBe(true)
    expect(canAssign(activity('DRAFT'))).toBe(false)
    expect(canAssign(activity('CANCELLED'))).toBe(false)
    expect(canAssign(activity('ARCHIVED'))).toBe(false)
  })
})

describe('getAvailableTransitions', () => {
  it('offers publish + delete from DRAFT', () => {
    expect(getAvailableTransitions('DRAFT').map((t) => t.action)).toEqual(['publish', 'delete'])
  })

  it('offers only cancel from PUBLISHED', () => {
    expect(getAvailableTransitions('PUBLISHED').map((t) => t.action)).toEqual(['cancel'])
  })

  it('offers archive from CANCELLED', () => {
    expect(getAvailableTransitions('CANCELLED').map((t) => t.action)).toEqual(['archive'])
  })

  it('offers nothing from ARCHIVED (a terminal state)', () => {
    expect(getAvailableTransitions('ARCHIVED')).toEqual([])
  })
})

describe('validateActivityCreation', () => {
  const valid = { title: 'Set up desk', description: 'Lay out badges', category: 'other', priority: 'low' }

  it('accepts a complete activity', () => {
    expect(validateActivityCreation(valid)).toEqual({ valid: true, errors: [] })
  })

  it('requires a title', () => {
    const result = validateActivityCreation({ ...valid, title: '  ' })
    expect(result.valid).toBe(false)
    expect(result.errors).toContain('Title is required')
  })

  it('requires a description', () => {
    const result = validateActivityCreation({ ...valid, description: '' })
    expect(result.valid).toBe(false)
    expect(result.errors).toContain('Description is required')
  })

  it('rejects an over-long title', () => {
    const result = validateActivityCreation({ ...valid, title: 'x'.repeat(201) })
    expect(result.valid).toBe(false)
    expect(result.errors.some((e) => /200 characters/.test(e))).toBe(true)
  })

  it('collects every problem at once', () => {
    const result = validateActivityCreation({ title: '', description: '' })
    expect(result.errors.length).toBeGreaterThanOrEqual(2)
  })
})

describe('label helpers', () => {
  it('labels statuses, priorities and categories', () => {
    expect(getActivityStatusLabel('DRAFT')).toBe('Draft')
    expect(getActivityStatusLabel('PUBLISHED')).toBe('Published')
    expect(getActivityStatusLabel('CANCELLED')).toBe('Cancelled')
    expect(getActivityStatusLabel('ARCHIVED')).toBe('Archived')
    expect(getPriorityLabel('urgent')).toBe('Urgent')
    expect(getCategoryLabel('community_service')).toBe('Community Service')
  })

  it('falls back for an unknown value rather than throwing', () => {
    expect(getCategoryLabel('made_up' as never)).toBe('Unknown')
  })
})

describe('review status helpers (Milestone 16)', () => {
  it('labels contract review outcomes', () => {
    expect(getReviewStatusLabel('VERIFIED')).toBe('Verified')
    expect(getReviewStatusLabel('NEEDS_CHANGES')).toBe('Needs Changes')
  })

  it('gives VERIFIED and NEEDS_CHANGES distinct (non-fallback) colours', () => {
    expect(getReviewStatusColor('VERIFIED')).not.toBe('bg-gray-100 text-gray-800')
    expect(getReviewStatusColor('NEEDS_CHANGES')).not.toBe('bg-gray-100 text-gray-800')
    expect(getReviewStatusColor('VERIFIED')).toBe('bg-green-100 text-green-800')
    expect(getReviewStatusColor('NEEDS_CHANGES')).toBe('bg-orange-100 text-orange-800')
  })

  it('falls back for an unknown review status', () => {
    expect(getReviewStatusLabel('made_up')).toBe('Unknown')
    expect(getReviewStatusColor('made_up')).toBe('bg-gray-100 text-gray-800')
  })
})

describe('activity dates', () => {
  afterEach(() => vi.useRealTimers())

  it('is not overdue until the due day is over', () => {
    const due = { status: 'IN_PROGRESS' as const, due_time: '2026-12-18' }
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2026, 11, 18, 17, 0))
    expect(isAssignmentOverdue(due)).toBe(false)
    vi.setSystemTime(new Date(2026, 11, 19, 0, 1))
    expect(isAssignmentOverdue(due)).toBe(true)
  })

  it('rejects a due date before the start date', () => {
    const { errors } = validateActivityCreation({
      title: 'T',
      description: 'D',
      category: 'other',
      priority: 'LOW',
      start_date: '2026-12-18',
      due_date: '2026-12-14',
    })
    expect(errors).toEqual(['Due date cannot be before the start date'])
  })

  it('sends blank optional boxes as null so they can be cleared', () => {
    expect(
      toActivityRequest({
        title: ' Desk ',
        description: 'Set up',
        category: 'other',
        priority: 'LOW',
        start_date: '',
        due_date: '2026-12-18',
        estimated_hours: NaN,
        instructions: ' ',
      }),
    ).toEqual({
      title: 'Desk',
      description: 'Set up',
      category: 'other',
      priority: 'LOW',
      start_date: null,
      due_date: '2026-12-18',
      estimated_hours: null,
      instructions: null,
    })
  })
})
