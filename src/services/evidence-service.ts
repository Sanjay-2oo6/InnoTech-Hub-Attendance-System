/**
 * Evidence Service — API Contract compliant implementation
 *
 * Endpoints per contract:
 *   POST /assignments/{assignmentId}/photos   — upload photos (multipart, field: photos)
 *   POST /assignments/{assignmentId}/videos   — upload videos (multipart, field: videos)
 *   GET  /assignments/{assignmentId}/evidence — list evidence
 *   DELETE /evidence/{evidenceId}            — delete one item
 *
 * Provides API integration for evidence upload, retrieval, and offline sync.
 */

import { api } from '@/lib/api'
import { parseResponse } from '@/lib/api-validation/parse-response'
import {
  evidenceListResponseSchema,
  evidenceUploadResponseSchema,
} from '@/lib/api-validation/schemas/domain'
import { env } from '@/lib/env'
import type { Evidence, PendingEvidenceRecord, SyncResult } from '@/types/evidence'

/**
 * A pending record is "lost" when its bytes are no longer available — the Blob
 * is missing or empty. Lost evidence cannot be uploaded and must be captured
 * again; it is never turned into a placeholder or marked as submitted.
 */
export function isPendingEvidenceAvailable(file: Blob | undefined | null): boolean {
  return !!file && file.size > 0
}

export const evidenceService = {
  // ========================================================================
  // EVIDENCE UPLOAD
  // ========================================================================

  /**
   * POST /assignments/{assignmentId}/photos
   * Upload photos for an assignment.
   *
   * @returns Number of photos uploaded
   */
  async uploadPhotos(assignmentId: string, photos: File[]): Promise<number> {
    if (photos.length === 0) return 0
    const formData = new FormData()
    photos.forEach((file) => formData.append('photos', file, file.name))

    const { data } = await api.post<unknown>(
      `/assignments/${assignmentId}/photos`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    )

    const parsed = parseResponse(
      evidenceUploadResponseSchema,
      data,
      `POST /assignments/${assignmentId}/photos`,
    )
    return parsed.data.uploaded
  },

  /**
   * POST /assignments/{assignmentId}/videos
   * Upload videos for an assignment.
   *
   * @returns Number of videos uploaded
   */
  async uploadVideos(assignmentId: string, videos: File[]): Promise<number> {
    if (videos.length === 0) return 0
    const formData = new FormData()
    videos.forEach((file) => formData.append('videos', file, file.name))

    const { data } = await api.post<unknown>(
      `/assignments/${assignmentId}/videos`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    )

    const parsed = parseResponse(
      evidenceUploadResponseSchema,
      data,
      `POST /assignments/${assignmentId}/videos`,
    )
    return parsed.data.uploaded
  },

  // ========================================================================
  // EVIDENCE RETRIEVAL
  // ========================================================================

  /**
   * GET /assignments/{assignmentId}/evidence
   * Get all evidence (photos + videos) for an assignment.
   *
   * Maps the contract response `{ data: { photos: [...], videos: [...] } }`
   * into a flat Evidence[] array for consumption by gallery components.
   * 
   * Converts Windows backslashes in file paths to forward slashes for browser URLs.
   */
  async getEvidence(assignmentId: string): Promise<Evidence[]> {
    const { data } = await api.get<unknown>(`/assignments/${assignmentId}/evidence`)
    
    const parsed = parseResponse(
      evidenceListResponseSchema,
      data,
      `GET /assignments/${assignmentId}/evidence`,
    )

    // Helper to normalize file paths: convert backslashes to forward slashes
    const normalizeUrl = (filePath: string): string => {
      return filePath.replace(/\\/g, '/')
    }

    // The url ends in "?token=…", which is what allows the file to be opened
    const fileName = (url: string): string | undefined =>
      url.split('?')[0].split(/[/\\]/).pop()

    const photos: Evidence[] = parsed.data.photos.map((p) => ({
      id: p.id,
      local_id: p.id,
      file_type: 'photo' as const,
      file_name: fileName(p.url) || p.id,
      file_size: p.file_size_bytes || 0,
      mime_type: p.mime_type || 'image/jpeg',
      url: `${env.apiBaseUrl}/storage/evidence/${normalizeUrl(p.url)}`,
      upload_status: 'succeeded' as const,
      created_at: p.captured_at,
      synchronized_at: p.captured_at,
    }))

    const videos: Evidence[] = parsed.data.videos.map((v) => ({
      id: v.id,
      local_id: v.id,
      file_type: 'video' as const,
      file_name: fileName(v.url) || v.id,
      file_size: v.file_size_bytes || 0,
      mime_type: v.mime_type || 'video/mp4',
      url: `${env.apiBaseUrl}/storage/evidence/${normalizeUrl(v.url)}`,
      duration: v.duration_seconds ?? undefined,
      upload_status: 'succeeded' as const,
      created_at: v.captured_at,
      synchronized_at: v.captured_at,
    }))

    return [...photos, ...videos]
  },

  // ========================================================================
  // OFFLINE & SYNCHRONIZATION
  // ========================================================================

  /**
   * Synchronize pending evidence with the backend.
   * Groups records by assignmentId, then splits by file_type and calls
   * uploadPhotos / uploadVideos as required by the contract.
   *
   * @param pending - Pending evidence records with Blob data
   * @returns Synchronization result
   */
  async synchronizePendingWithFiles(
    pending: PendingEvidenceRecord[],
  ): Promise<SyncResult> {
    const result: SyncResult = {
      success: true,
      synced_count: 0,
      failed_count: 0,
      lost_evidence_count: 0,
      errors: [],
      synced_ids: [],
      failed_ids: [],
    }

    // Detect lost evidence before uploading.
    const uploadable: PendingEvidenceRecord[] = []
    for (const item of pending) {
      if (isPendingEvidenceAvailable(item.file)) {
        uploadable.push(item)
      } else {
        result.lost_evidence_count += 1
        result.success = false
        result.errors.push({
          file_id: item.local_id,
          file_name: item.file_name,
          reason: 'This evidence is no longer available and must be captured again.',
          is_lost: true,
        })
      }
    }

    // Group by assignment_id
    const byAssignment = new Map<string, PendingEvidenceRecord[]>()
    for (const item of uploadable) {
      const items = byAssignment.get(item.assignment_id) || []
      items.push(item)
      byAssignment.set(item.assignment_id, items)
    }

    // Upload each assignment's pending evidence, split by file type.
    for (const [assignmentId, items] of byAssignment.entries()) {
      const photoItems = items.filter((i) => i.file_type === 'photo')
      const videoItems = items.filter((i) => i.file_type === 'video')

      try {
        const photoFiles = photoItems.map(
          (i) => new File([i.file], i.file_name, { type: i.mime_type }),
        )
        const videoFiles = videoItems.map(
          (i) => new File([i.file], i.file_name, { type: i.mime_type }),
        )

        await this.uploadPhotos(assignmentId, photoFiles)
        await this.uploadVideos(assignmentId, videoFiles)

        result.synced_count += items.length
        result.synced_ids.push(...items.map((i) => i.local_id))
      } catch (error) {
        result.failed_count += items.length
        result.success = false
        result.failed_ids.push(...items.map((i) => i.local_id))

        for (const item of items) {
          result.errors.push({
            file_id: item.local_id,
            file_name: item.file_name,
            reason: error instanceof Error ? error.message : 'Upload failed',
          })
        }
      }
    }

    return result
  },

  // ========================================================================
  // EVIDENCE DELETION
  // ========================================================================

  /**
   * DELETE /evidence/{evidenceId}
   * Delete an evidence item.
   */
  async deleteEvidence(evidenceId: string): Promise<void> {
    await api.delete(`/evidence/${evidenceId}`)
  },
}


