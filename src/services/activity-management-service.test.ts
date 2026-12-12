/**
 * Activity Management Service Tests — Issue #7
 *
 * Tests for activity management service operations.
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { activityManagementService } from './activity-management-service'
import { api } from '@/lib/api'

// Mock the API module
vi.mock('@/lib/api', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}))

describe('activityManagementService', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('listActivities', () => {
    it('should fetch activities with filters', async () => {
      const mockResponse = [
        {
          id: 'act1',
          title: 'Activity 1',
          status: 'PUBLISHED',
          category: 'training',
          priority: 'medium',
          assignment_count: 3,
        },
      ]

      vi.mocked(api.get).mockResolvedValue({ data: mockResponse })

      const filters = {
        status: ['PUBLISHED'],
        category: ['training'],
        skip: 0,
        limit: 20,
      }

      const result = await activityManagementService.listActivities(filters)

      expect(api.get).toHaveBeenCalledWith('/activities', {
        params: expect.objectContaining(filters),
      })
      expect(result).toEqual({
        items: [
          expect.objectContaining({
            id: 'act1',
            title: 'Activity 1',
            status: 'PUBLISHED',
            category: 'training',
            assignment_count: 3,
          }),
        ],
        total: 1,
        skip: 0,
        limit: 20,
      })
    })

    it('should handle empty filters', async () => {
      const mockResponse: never[] = []

      vi.mocked(api.get).mockResolvedValue({ data: mockResponse })

      const result = await activityManagementService.listActivities()

      expect(api.get).toHaveBeenCalledWith('/activities', { params: undefined })
      expect(result).toEqual({
        items: [],
        total: 0,
        skip: 0,
        limit: 10,
      })
    })
  })

  describe('getActivity', () => {
    it('should fetch a single activity', async () => {
      const mockActivity = {
        id: 'act1',
        title: 'Test Activity',
        description: 'Description',
        status: 'PUBLISHED',
        category: 'training',
        priority: 'medium',
        created_date: '2026-08-01T00:00:00Z',
      }

      vi.mocked(api.get).mockResolvedValue({ data: mockActivity })

      const result = await activityManagementService.getActivity('act1')

      expect(api.get).toHaveBeenCalledWith('/activities/act1')
      expect(result).toEqual(mockActivity)
    })
  })

  describe('createActivity', () => {
    it('should create a new activity', async () => {
      const createRequest = {
        title: 'New Activity',
        description: 'Test description',
        category: 'training' as const,
        priority: 'medium' as const,
      }

      const mockActivity = {
        id: 'act1',
        ...createRequest,
        status: 'DRAFT',
        created_date: '2026-08-01T00:00:00Z',
      }

      vi.mocked(api.post).mockResolvedValue({ data: mockActivity })

      const result = await activityManagementService.createActivity(createRequest)

      expect(api.post).toHaveBeenCalledWith('/activities', createRequest)
      expect(result).toEqual(mockActivity)
    })
  })

  describe('updateActivity', () => {
    it('should update an existing activity', async () => {
      const updateRequest = {
        title: 'Updated Title',
        description: 'Updated description',
      }

      const mockActivity = {
        id: 'act1',
        title: 'Updated Title',
        description: 'Updated description',
        status: 'DRAFT',
        category: 'training',
        priority: 'medium',
      }

      vi.mocked(api.patch).mockResolvedValue({ data: mockActivity })

      const result = await activityManagementService.updateActivity('act1', updateRequest)

      expect(api.patch).toHaveBeenCalledWith('/activities/act1', updateRequest)
      expect(result).toEqual(mockActivity)
    })
  })

  describe('publishActivity', () => {
    it('should publish an activity', async () => {
      const mockActivity = {
        id: 'act1',
        title: 'Test Activity',
        status: 'PUBLISHED',
      }

      vi.mocked(api.post).mockResolvedValue({ data: mockActivity })

      const result = await activityManagementService.publishActivity('act1')

      expect(api.post).toHaveBeenCalledWith('/activities/act1/publish', {})
      expect(result.status).toBe('PUBLISHED')
    })

    it('should publish with publish date', async () => {
      const mockActivity = {
        id: 'act1',
        title: 'Test Activity',
        status: 'PUBLISHED',
      }

      vi.mocked(api.post).mockResolvedValue({ data: mockActivity })

      const publishRequest = {
        publish_date: '2026-08-15T00:00:00Z',
      }

      await activityManagementService.publishActivity('act1', publishRequest)

      expect(api.post).toHaveBeenCalledWith('/activities/act1/publish', publishRequest)
    })
  })

  describe('getMemberAssignments', () => {
    it('should fetch member assignments from /assignments/me', async () => {
      const mockItems = [
        {
          assignment_id: 'assign1',
          activity_id: 'act1',
          title: 'Activity 1',
          priority: 'HIGH',
          status: 'ASSIGNED',
          due_time: '2026-09-01T10:00:00Z',
        },
      ]
      const mockEnvelope = {
        success: true,
        message: 'Assigned activities retrieved successfully.',
        data: {
          items: mockItems,
          pagination: { page: 1, page_size: 10, total_records: 1, total_pages: 1 },
        },
      }

      vi.mocked(api.get).mockResolvedValue({ data: mockEnvelope })

      const result = await activityManagementService.getMemberAssignments()

      expect(api.get).toHaveBeenCalledWith('/assignments/me')
      expect(result).toEqual(mockItems)
    })
  })

  describe('deleteAssignment', () => {
    it('should delete an assignment', async () => {
      const mockResponse = { success: true, message: 'Assignment removed successfully.' }

      vi.mocked(api.delete).mockResolvedValue({ data: mockResponse })

      const result = await activityManagementService.deleteAssignment('assign1')

      expect(api.delete).toHaveBeenCalledWith('/assignments/assign1')
      expect(result).toEqual(mockResponse)
    })
  })

  describe('memberAcceptAssignment', () => {
    it('should accept an assignment', async () => {
      const mockAssignment = {
        id: 'assign1',
        status: 'accepted',
      }

      vi.mocked(api.post).mockResolvedValue({ data: mockAssignment })

      const result = await activityManagementService.memberAcceptAssignment('assign1')

      expect(api.post).toHaveBeenCalledWith('/assignments/assign1/accept', {})
      expect(result.status).toBe('accepted')
    })
  })

  describe('memberDeclineAssignment', () => {
    it('should decline an assignment', async () => {
      const mockAssignment = {
        id: 'assign1',
        status: 'declined',
      }

      vi.mocked(api.post).mockResolvedValue({ data: mockAssignment })

      const result = await activityManagementService.memberDeclineAssignment('assign1')

      expect(api.post).toHaveBeenCalledWith('/assignments/assign1/decline', {})
      expect(result.status).toBe('declined')
    })
  })

  describe('listTemplates', () => {
    it('should fetch activity templates from /activity-templates and unwrap envelope', async () => {
      const mockItems = [
        {
          template_id: 'tmpl1',
          name: 'Template 1',
          event_type: 'Workshop',
          activities: 3,
          created_at: '2026-08-01T00:00:00Z',
        },
      ]
      const mockEnvelope = {
        success: true,
        message: 'Activity templates retrieved successfully.',
        data: { items: mockItems },
      }

      vi.mocked(api.get).mockResolvedValue({ data: mockEnvelope })

      const result = await activityManagementService.listTemplates()

      expect(api.get).toHaveBeenCalledWith('/activity-templates', { params: undefined })
      expect(result).toEqual(mockItems)
    })
  })

  describe('applyTemplate', () => {
    it('should apply a template via /activity-templates/{id}/apply with event_id in body', async () => {
      const mockEnvelope = {
        success: true,
        message: 'Activity template applied successfully.',
        data: { activities_created: 8 },
      }

      vi.mocked(api.post).mockResolvedValue({ data: mockEnvelope })

      const result = await activityManagementService.applyTemplate('tmpl1', { event_id: 'evt1' })

      expect(api.post).toHaveBeenCalledWith('/activity-templates/tmpl1/apply', { event_id: 'evt1' })
      expect(result).toEqual({ activities_created: 8 })
    })
  })

  // ==========================================================================
  // MILESTONE 14 — Member Activities & Progress Tracking
  // ==========================================================================

  describe('startActivity', () => {
    it('should start an assigned activity via the assignment start endpoint', async () => {
      const mockAssignment = {
        id: 'assign1',
        activity_id: 'act1',
        status: 'in_progress',
      }

      vi.mocked(api.post).mockResolvedValue({ data: mockAssignment })

      const result = await activityManagementService.startActivity('assign1')

      expect(api.post).toHaveBeenCalledWith('/assignments/assign1/start', {})
      expect(result).toEqual(mockAssignment)
      expect(result.status).toBe('in_progress')
    })
  })

  describe('getActivityHistory', () => {
    it('should fetch member activity history scoped to the user', async () => {
      const mockResponse = {
        items: [
          {
            id: 'hist1',
            activity_id: 'act1',
            activity_title: 'Community Cleanup Event',
            category: 'community_service',
            activity_type: 'ACTIVITY_COMPLETED',
            title: 'Activity Completed',
            description: 'Completed the cleanup',
            timestamp: '2026-08-01T12:00:00Z',
          },
        ],
        total: 1,
        skip: 0,
        limit: 20,
      }

      vi.mocked(api.get).mockResolvedValue({ data: mockResponse })

      const result = await activityManagementService.getActivityHistory('user2')

      expect(api.get).toHaveBeenCalledWith('/activity/user2', { params: undefined })
      expect(result).toEqual(mockResponse)
    })

    it('should forward pagination and filter params', async () => {
      vi.mocked(api.get).mockResolvedValue({
        data: { items: [], total: 0, skip: 20, limit: 20 },
      })

      const filters = {
        skip: 20,
        limit: 20,
        category: 'training',
        start_date: '2026-08-01',
        end_date: '2026-08-31',
      }

      await activityManagementService.getActivityHistory('user2', filters)

      expect(api.get).toHaveBeenCalledWith('/activity/user2', { params: filters })
    })
  })

  // ==========================================================================
  // MODULE 12 — Review Workflow
  // ==========================================================================

  describe('getSubmissionsForReview', () => {
    it('calls GET /reviews/pending and returns items array', async () => {
      const mockItems = [
        {
          assignment_id: 'assign-1',
          activity_title: 'Stage Setup',
          member_name: 'Alice',
          submitted_at: '2026-09-01T10:30:00Z',
          priority: 'HIGH',
        },
      ]
      vi.mocked(api.get).mockResolvedValue({
        data: { success: true, message: 'ok', data: { items: mockItems } },
      })

      const result = await activityManagementService.getSubmissionsForReview()

      expect(api.get).toHaveBeenCalledWith('/reviews/pending')
      expect(result).toEqual({ items: mockItems })
    })
  })

  describe('getReviewDetail', () => {
    it('calls GET /reviews/{assignmentId} and returns detail', async () => {
      const mockDetail = {
        assignment_id: 'assign-1',
        activity: { title: 'Stage Setup', category: 'Logistics' },
        evidence: [],
        submitted_at: '2026-09-01T10:30:00Z',
      }
      vi.mocked(api.get).mockResolvedValue({
        data: { success: true, message: 'ok', data: mockDetail },
      })

      const result = await activityManagementService.getReviewDetail('assign-1')

      expect(api.get).toHaveBeenCalledWith('/reviews/assign-1')
      expect(result).toEqual(mockDetail)
    })
  })

  describe('reviewSubmission (needs-changes)', () => {
    it('calls POST /reviews/{assignmentId}/needs-changes with remarks only', async () => {
      vi.mocked(api.post).mockResolvedValue({
        data: { success: true, message: 'ok', data: { status: 'NEEDS_CHANGES' } },
      })

      const result = await activityManagementService.reviewSubmission('assign-1', {
        remarks: 'Please upload a photo.',
      })

      expect(api.post).toHaveBeenCalledWith('/reviews/assign-1/needs-changes', {
        remarks: 'Please upload a photo.',
      })
      expect(result).toEqual({ status: 'NEEDS_CHANGES' })
    })
  })

  describe('verifyReview', () => {
    it('calls POST /reviews/{assignmentId}/verify and returns VERIFIED status', async () => {
      vi.mocked(api.post).mockResolvedValue({
        data: { success: true, message: 'ok', data: { status: 'VERIFIED' } },
      })

      const result = await activityManagementService.verifyReview('assign-1', {
        remarks: 'Excellent work.',
      })

      expect(api.post).toHaveBeenCalledWith('/reviews/assign-1/verify', {
        remarks: 'Excellent work.',
      })
      expect(result).toEqual({ status: 'VERIFIED' })
    })

    it('allows omitting remarks (optional per contract)', async () => {
      vi.mocked(api.post).mockResolvedValue({
        data: { success: true, message: 'ok', data: { status: 'VERIFIED' } },
      })

      await activityManagementService.verifyReview('assign-1', {})

      expect(api.post).toHaveBeenCalledWith('/reviews/assign-1/verify', {})
    })
  })

  describe('getAssignmentReviews (review history)', () => {
    it('calls GET /reviews/history and returns items array', async () => {
      const mockItems = [
        {
          assignment_id: 'assign-1',
          member_name: 'Alice',
          review_status: 'VERIFIED',
          reviewed_at: '2026-09-01T11:10:00Z',
        },
      ]
      vi.mocked(api.get).mockResolvedValue({
        data: { success: true, message: 'ok', data: { items: mockItems } },
      })

      const result = await activityManagementService.getAssignmentReviews()

      expect(api.get).toHaveBeenCalledWith('/reviews/history', { params: undefined })
      expect(result).toEqual(mockItems)
    })
  })
})
