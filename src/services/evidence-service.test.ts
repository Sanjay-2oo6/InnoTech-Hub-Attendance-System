/**
 * Evidence Service Tests — Module 11 (assignment-scoped endpoints)
 *
 * Tests for uploadPhotos, uploadVideos, getEvidence, deleteEvidence, and
 * synchronizePendingWithFiles against the contract endpoints:
 *   POST /assignments/{assignmentId}/photos
 *   POST /assignments/{assignmentId}/videos
 *   GET  /assignments/{assignmentId}/evidence
 *   DELETE /evidence/{evidenceId}
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { evidenceService, isPendingEvidenceAvailable } from './evidence-service'
import { api } from '@/lib/api'

vi.mock('@/lib/api', () => ({
  api: {
    post: vi.fn(),
    get: vi.fn(),
    delete: vi.fn(),
  },
}))

const UPLOAD_OK = { data: { data: { uploaded: 1 } } }
const UPLOAD_MULTI = (n: number) => ({ data: { data: { uploaded: n } } })

describe('evidenceService', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('uploadPhotos', () => {
    it('posts to /assignments/{assignmentId}/photos with multipart FormData', async () => {
      vi.mocked(api.post).mockResolvedValue(UPLOAD_OK)

      const file = new File(['content'], 'photo.jpg', { type: 'image/jpeg' })
      const count = await evidenceService.uploadPhotos('assign1', [file])

      expect(api.post).toHaveBeenCalledTimes(1)
      const [url, formData, config] = vi.mocked(api.post).mock.calls[0]
      expect(url).toBe('/assignments/assign1/photos')
      expect(formData).toBeInstanceOf(FormData)
      expect((formData as FormData).getAll('photos')).toHaveLength(1)
      expect(config).toMatchObject({ headers: { 'Content-Type': 'multipart/form-data' } })
      expect(count).toBe(1)
    })

    it('skips the network call when the photos array is empty', async () => {
      const count = await evidenceService.uploadPhotos('assign1', [])
      expect(api.post).not.toHaveBeenCalled()
      expect(count).toBe(0)
    })

    it('propagates network errors', async () => {
      vi.mocked(api.post).mockRejectedValue(new Error('Network error'))
      const file = new File(['content'], 'photo.jpg', { type: 'image/jpeg' })
      await expect(evidenceService.uploadPhotos('assign1', [file])).rejects.toThrow('Network error')
    })
  })

  describe('uploadVideos', () => {
    it('posts to /assignments/{assignmentId}/videos with multipart FormData', async () => {
      vi.mocked(api.post).mockResolvedValue(UPLOAD_OK)

      const file = new File(['content'], 'clip.mp4', { type: 'video/mp4' })
      const count = await evidenceService.uploadVideos('assign1', [file])

      expect(api.post).toHaveBeenCalledTimes(1)
      const [url, formData] = vi.mocked(api.post).mock.calls[0]
      expect(url).toBe('/assignments/assign1/videos')
      expect((formData as FormData).getAll('videos')).toHaveLength(1)
      expect(count).toBe(1)
    })

    it('skips the network call when the videos array is empty', async () => {
      const count = await evidenceService.uploadVideos('assign1', [])
      expect(api.post).not.toHaveBeenCalled()
      expect(count).toBe(0)
    })
  })

  describe('getEvidence', () => {
    it('keeps the access token in the link but out of the file name', async () => {
      vi.mocked(api.get).mockResolvedValue({
        data: {
          data: {
            photos: [{ id: 'p1', url: 'assign1/desk.jpg?token=a.b.c', file_size_bytes: 1, mime_type: 'image/jpeg', captured_at: '2026-08-01T10:00:00Z' }],
            videos: [],
          },
        },
      })

      const [photo] = await evidenceService.getEvidence('assign1')

      expect(photo.url).toMatch(/\/storage\/evidence\/assign1\/desk\.jpg\?token=a\.b\.c$/)
      expect(photo.file_name).toBe('desk.jpg')
    })

    it('fetches from /assignments/{assignmentId}/evidence and flattens photos+videos', async () => {
      vi.mocked(api.get).mockResolvedValue({
        data: {
          data: {
            photos: [{ id: 'p1', url: 'https://example.test/p1.jpg', file_size_bytes: 12345, mime_type: 'image/jpeg', captured_at: '2026-08-01T10:00:00Z' }],
            videos: [{ id: 'v1', url: 'https://example.test/v1.mp4', file_size_bytes: 54321, mime_type: 'video/mp4', captured_at: '2026-08-01T11:00:00Z', duration_seconds: 30 }],
          },
        },
      })

      const result = await evidenceService.getEvidence('assign1')

      expect(api.get).toHaveBeenCalledWith('/assignments/assign1/evidence')
      expect(result).toHaveLength(2)
      expect(result[0].file_type).toBe('photo')
      expect(result[0].id).toBe('p1')
      expect(result[0].file_size).toBe(12345)
      expect(result[0].mime_type).toBe('image/jpeg')
      expect(result[1].file_type).toBe('video')
      expect(result[1].id).toBe('v1')
      expect(result[1].file_size).toBe(54321)
      expect(result[1].mime_type).toBe('video/mp4')
      expect(result[1].duration).toBe(30)
    })

    it('accepts a video whose length is unknown', async () => {
      vi.mocked(api.get).mockResolvedValue({
        data: {
          data: {
            photos: [{ id: 'p1', url: 'a/p1.jpg', file_size_bytes: 1, mime_type: 'image/jpeg', captured_at: '2026-08-01T10:00:00Z' }],
            videos: [{ id: 'v1', url: 'a/v1.mp4', file_size_bytes: 1, mime_type: 'video/mp4', captured_at: '2026-08-01T11:00:00Z', duration_seconds: null }],
          },
        },
      })

      const result = await evidenceService.getEvidence('assign1')

      expect(result.map((item) => item.file_type)).toEqual(['photo', 'video'])
      expect(result[1].duration).toBeUndefined()
    })

    it('returns empty array when response has no photos or videos', async () => {
      vi.mocked(api.get).mockResolvedValue({
        data: { data: { photos: [], videos: [] } },
      })

      const result = await evidenceService.getEvidence('assign1')
      expect(result).toHaveLength(0)
    })
  })

  describe('deleteEvidence', () => {
    it('deletes by evidence ID at /evidence/{evidenceId}', async () => {
      vi.mocked(api.delete).mockResolvedValue({ data: {} })
      await evidenceService.deleteEvidence('ev1')
      expect(api.delete).toHaveBeenCalledWith('/evidence/ev1')
    })
  })

  describe('synchronizePendingWithFiles', () => {
    it('uploads photo and video files to their respective assignment endpoints', async () => {
      vi.mocked(api.post).mockResolvedValue(UPLOAD_OK)

      const photoBlob = new Blob(['photo bytes'], { type: 'image/jpeg' })
      const videoBlob = new Blob(['video bytes'], { type: 'video/mp4' })

      const result = await evidenceService.synchronizePendingWithFiles([
        {
          local_id: 'local-photo',
          assignment_id: 'assign1',
          file: photoBlob,
          file_name: 'photo.jpg',
          file_type: 'photo',
          mime_type: 'image/jpeg',
          file_size: photoBlob.size,
          upload_status: 'pending',
          created_at: '2026-08-01T00:00:00Z',
        },
        {
          local_id: 'local-video',
          assignment_id: 'assign1',
          file: videoBlob,
          file_name: 'clip.mp4',
          file_type: 'video',
          mime_type: 'video/mp4',
          file_size: videoBlob.size,
          upload_status: 'pending',
          created_at: '2026-08-01T00:00:00Z',
        },
      ])

      // Two calls: one for photos, one for videos
      expect(api.post).toHaveBeenCalledTimes(2)
      const urls = vi.mocked(api.post).mock.calls.map((c) => c[0])
      expect(urls).toContain('/assignments/assign1/photos')
      expect(urls).toContain('/assignments/assign1/videos')

      expect(result.success).toBe(true)
      expect(result.synced_count).toBe(2)
      expect(result.synced_ids).toEqual(expect.arrayContaining(['local-photo', 'local-video']))
    })

    it('groups by assignment_id — two assignments produce separate upload calls', async () => {
      vi.mocked(api.post).mockResolvedValue(UPLOAD_MULTI(1))

      const pending = [
        {
          local_id: 'l1',
          assignment_id: 'assign1',
          file: new Blob(['a'], { type: 'image/jpeg' }),
          file_name: 'a.jpg',
          file_type: 'photo' as const,
          mime_type: 'image/jpeg',
          file_size: 1,
          upload_status: 'pending' as const,
          created_at: '2026-08-01T00:00:00Z',
        },
        {
          local_id: 'l2',
          assignment_id: 'assign2',
          file: new Blob(['b'], { type: 'image/jpeg' }),
          file_name: 'b.jpg',
          file_type: 'photo' as const,
          mime_type: 'image/jpeg',
          file_size: 1,
          upload_status: 'pending' as const,
          created_at: '2026-08-01T00:00:00Z',
        },
      ]

      const result = await evidenceService.synchronizePendingWithFiles(pending)

      // One photo call per assignment (videos are empty, so skipped)
      expect(api.post).toHaveBeenCalledTimes(2)
      expect(result.synced_count).toBe(2)
    })

    it('handles partial failures — correctly identifies synced vs failed ids', async () => {
      vi.mocked(api.post)
        .mockRejectedValueOnce(new Error('Upload failed'))
        .mockResolvedValueOnce(UPLOAD_MULTI(1))

      const pending = [
        {
          local_id: 'fails-first',
          assignment_id: 'assign1',
          file: new Blob(['content1'], { type: 'image/jpeg' }),
          file_name: 'photo1.jpg',
          file_type: 'photo' as const,
          mime_type: 'image/jpeg',
          file_size: 8,
          upload_status: 'pending' as const,
          created_at: '2026-08-01T00:00:00Z',
        },
        {
          local_id: 'succeeds-second',
          assignment_id: 'assign2',
          file: new Blob(['content2'], { type: 'image/jpeg' }),
          file_name: 'photo2.jpg',
          file_type: 'photo' as const,
          mime_type: 'image/jpeg',
          file_size: 8,
          upload_status: 'pending' as const,
          created_at: '2026-08-01T00:00:00Z',
        },
      ]

      const result = await evidenceService.synchronizePendingWithFiles(pending)

      expect(result.success).toBe(false)
      expect(result.synced_count).toBe(1)
      expect(result.failed_count).toBe(1)
      expect(result.synced_ids).toContain('succeeds-second')
      expect(result.failed_ids).toContain('fails-first')
      expect(result.synced_ids).not.toContain('fails-first')
    })

    it('rebuilds File objects from Blobs with correct name and MIME type', async () => {
      vi.mocked(api.post).mockResolvedValue(UPLOAD_OK)

      const blob = new Blob(['video content'], { type: 'video/mp4' })
      await evidenceService.synchronizePendingWithFiles([
        {
          local_id: 'local1',
          assignment_id: 'assign1',
          file: blob,
          file_name: 'my-video.mp4',
          file_type: 'video' as const,
          mime_type: 'video/mp4',
          file_size: blob.size,
          upload_status: 'pending' as const,
          created_at: '2026-08-01T00:00:00Z',
        },
      ])

      const [, formData] = vi.mocked(api.post).mock.calls[0]
      const files = (formData as FormData).getAll('videos')
      expect(files).toHaveLength(1)
      expect((files[0] as File).name).toBe('my-video.mp4')
      expect((files[0] as File).type).toBe('video/mp4')
    })
  })

  describe('synchronizePendingWithFiles — lost evidence', () => {
    it('detects lost evidence, skips upload, and reports is_lost', async () => {
      const result = await evidenceService.synchronizePendingWithFiles([
        {
          local_id: 'lost1',
          assignment_id: 'assign1',
          file: new Blob([], { type: 'image/jpeg' }), // bytes gone
          file_name: 'gone.jpg',
          file_type: 'photo' as const,
          mime_type: 'image/jpeg',
          file_size: 0,
          upload_status: 'pending' as const,
          created_at: '2026-08-01T00:00:00Z',
        },
      ])

      expect(api.post).not.toHaveBeenCalled()
      expect(result.lost_evidence_count).toBe(1)
      expect(result.synced_count).toBe(0)
      expect(result.success).toBe(false)
      expect(result.errors[0].file_id).toBe('lost1')
      expect(result.errors[0].is_lost).toBe(true)
    })

    it('uploads available evidence and only flags the lost record', async () => {
      vi.mocked(api.post).mockResolvedValue(UPLOAD_OK)

      const result = await evidenceService.synchronizePendingWithFiles([
        {
          local_id: 'ok1',
          assignment_id: 'assign1',
          file: new Blob(['bytes'], { type: 'image/jpeg' }),
          file_name: 'ok.jpg',
          file_type: 'photo' as const,
          mime_type: 'image/jpeg',
          file_size: 5,
          upload_status: 'pending' as const,
          created_at: '2026-08-01T00:00:00Z',
        },
        {
          local_id: 'lost1',
          assignment_id: 'assign1',
          file: new Blob([], { type: 'image/jpeg' }),
          file_name: 'gone.jpg',
          file_type: 'photo' as const,
          mime_type: 'image/jpeg',
          file_size: 0,
          upload_status: 'pending' as const,
          created_at: '2026-08-01T00:00:00Z',
        },
      ])

      expect(api.post).toHaveBeenCalledTimes(1)
      expect(result.synced_count).toBe(1)
      expect(result.synced_ids).toEqual(['ok1'])
      expect(result.lost_evidence_count).toBe(1)
      expect(result.synced_ids).not.toContain('lost1')
    })
  })

  describe('isPendingEvidenceAvailable', () => {
    it('returns true for a non-empty blob', () => {
      expect(isPendingEvidenceAvailable(new Blob(['x'], { type: 'image/jpeg' }))).toBe(true)
    })

    it('returns false for a missing or empty blob', () => {
      expect(isPendingEvidenceAvailable(undefined)).toBe(false)
      expect(isPendingEvidenceAvailable(null)).toBe(false)
      expect(isPendingEvidenceAvailable(new Blob([], { type: 'image/jpeg' }))).toBe(false)
    })
  })
})
