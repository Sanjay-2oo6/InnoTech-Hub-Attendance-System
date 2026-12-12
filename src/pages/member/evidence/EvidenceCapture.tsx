/**
 * Evidence Capture Component — Milestone 15 Phase 1
 *
 * Allows members to capture photos/videos as evidence of completed work.
 * Features:
 * - Live camera capture (photo & video); files cannot be picked (FR-42)
 * - Evidence requirements display
 * - Selected items preview
 * - Client-side limit enforcement
 * - Upload initiation
 */

import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  Camera,
  X,
  Upload,
  AlertCircle,
  CheckCircle,
  Loader2,
  Play,
  Info,
} from 'lucide-react'
import type { FileToUpload, FileProgress } from '@/types/evidence'
import { useEvidenceUpload } from '@/hooks/use-evidence-upload'
import { useOfflineState } from '@/lib/connectivity'
import {
  DEFAULT_EVIDENCE_LIMITS,
  validateEvidenceBatch,
} from '@/lib/evidence/file-validation'
import { EvidenceCamera } from '@/components/evidence/EvidenceCamera'
import { EvidencePreview } from '@/components/evidence/EvidencePreview'
import { UploadProgress } from './UploadProgress'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'

/**
 * Display-facing aliases for the shared limits. The single source of truth is
 * DEFAULT_EVIDENCE_LIMITS in lib/evidence/file-validation.ts — these names are
 * kept so the existing JSX reads unchanged.
 */
const EVIDENCE_LIMITS = {
  max_photos: DEFAULT_EVIDENCE_LIMITS.maxPhotos,
  max_videos: DEFAULT_EVIDENCE_LIMITS.maxVideos,
  max_video_duration: DEFAULT_EVIDENCE_LIMITS.maxVideoDurationSeconds,
  max_file_size: DEFAULT_EVIDENCE_LIMITS.maxFileSizeBytes,
}

export function EvidenceCapture() {
  const { assignmentId } = useParams<{ assignmentId: string }>()
  const navigate = useNavigate()
  const isOffline = useOfflineState()

  const [selectedFiles, setSelectedFiles] = useState<FileToUpload[]>([])
  const [showRequirements, setShowRequirements] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [cameraMode, setCameraMode] = useState<'photo' | 'video' | null>(null)
  const cameraSupported = Boolean(navigator.mediaDevices?.getUserMedia)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [uploadProgress, setUploadProgress] = useState<FileProgress[]>([])
  const [overallProgress, setOverallProgress] = useState(0)

  const { mutate: uploadEvidence, isPending: isUploading } = useEvidenceUpload(
    assignmentId || '',
  )

  if (!assignmentId) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600">Assignment ID not found</p>
      </div>
    )
  }

  // Calculate current counts
  const photoCount = selectedFiles.filter((f) => f.file.type.startsWith('image/')).length
  const videoCount = selectedFiles.filter((f) => f.file.type.startsWith('video/')).length

  // Check limits
  const canAddPhotos = photoCount < EVIDENCE_LIMITS.max_photos
  const canAddVideos = videoCount < EVIDENCE_LIMITS.max_videos

  // Validation messages
  const getPhotoLimitMessage = () => {
    if (photoCount >= EVIDENCE_LIMITS.max_photos) {
      return `Maximum of ${EVIDENCE_LIMITS.max_photos} photos reached`
    }
    return null
  }

  const getVideoLimitMessage = () => {
    if (videoCount >= EVIDENCE_LIMITS.max_videos) {
      return `Maximum of ${EVIDENCE_LIMITS.max_videos} videos reached`
    }
    return null
  }

  const getVideoQualityMessage = () => {
    const longVideos = selectedFiles.filter(
      (f) => f.file.type.startsWith('video/') && f.duration && f.duration > EVIDENCE_LIMITS.max_video_duration,
    )
    if (longVideos.length > 0) {
      return `${longVideos.length} video(s) exceed ${EVIDENCE_LIMITS.max_video_duration}s limit`
    }
    return null
  }

  if (!assignmentId) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600">Assignment ID not found</p>
      </div>
    )
  }

  const generateLocalId = () => `evidence-${Date.now()}-${Math.random().toString(36).slice(2)}`

  const handleCapture = (file: File, duration?: number) => {
    setCameraMode(null)
    const { accepted, errors } = validateEvidenceBatch([{ file, duration }], {
      existing: selectedFiles.map((f) => ({ file: f.file, duration: f.duration })),
      limits: DEFAULT_EVIDENCE_LIMITS,
    })
    setSelectedFiles((prev) => [
      ...prev,
      ...accepted.map((candidate) => ({
        local_id: generateLocalId(),
        file: candidate.file,
        preview_url: URL.createObjectURL(candidate.file),
        duration: candidate.duration,
        upload_status: 'pending' as const,
        progress: 0,
      })),
    ])
    setError(errors.length > 0 ? errors.map((e) => e.reason).join('; ') : null)
  }

  /**
   * Remove a file from selection.
   */
  const removeFile = (localId: string) => {
    setSelectedFiles((prev) => {
      const file = prev.find((f) => f.local_id === localId)
      if (file?.preview_url) {
        URL.revokeObjectURL(file.preview_url)
      }
      return prev.filter((f) => f.local_id !== localId)
    })
  }

  /**
   * Submit evidence for upload.
   */
  const handleSubmit = async () => {
    if (selectedFiles.length === 0) {
      setError('Please select at least one photo or video')
      return
    }

    // Validate limits
    const photoList = selectedFiles.filter((f) => f.file.type.startsWith('image/'))
    const videoList = selectedFiles.filter((f) => f.file.type.startsWith('video/'))

    const errors: string[] = []

    if (photoList.length > EVIDENCE_LIMITS.max_photos) {
      errors.push(`Too many photos: ${photoList.length} selected, max ${EVIDENCE_LIMITS.max_photos}`)
    }

    if (videoList.length > EVIDENCE_LIMITS.max_videos) {
      errors.push(`Too many videos: ${videoList.length} selected, max ${EVIDENCE_LIMITS.max_videos}`)
    }

    const tooLongVideos = videoList.filter(
      (f) => f.duration && f.duration > EVIDENCE_LIMITS.max_video_duration,
    )
    if (tooLongVideos.length > 0) {
      errors.push(
        `${tooLongVideos.length} video(s) exceed ${EVIDENCE_LIMITS.max_video_duration}s limit`,
      )
    }

    if (errors.length > 0) {
      setError(errors.join('; '))
      return
    }

    setIsSubmitting(true)
    setError(null)

    // Initialize progress tracking
    const initialProgress: FileProgress[] = selectedFiles.map((f) => ({
      file_id: f.local_id,
      file_name: f.file.name,
      progress: 0,
      status: 'pending' as const,
    }))
    setUploadProgress(initialProgress)
    setOverallProgress(0)

    try {
      const filesToUpload = selectedFiles.map((f) => f.file)

      uploadEvidence(
        { files: filesToUpload },
        {
          onSuccess: () => {
            // Mark all as succeeded
            setUploadProgress((prev) =>
              prev.map((f) => ({
                ...f,
                status: 'succeeded' as const,
                progress: 100,
              })),
            )
            setOverallProgress(100)

            setSelectedFiles([])
            setShowRequirements(true)

            // Navigate back after delay
            setTimeout(() => {
              navigate(-1)
            }, 1500)
          },
          onError: (error: unknown) => {
            const message = error instanceof Error ? error.message : 'Upload failed'
            setError(message)

            // Mark all as failed
            setUploadProgress((prev) =>
              prev.map((f) => ({
                ...f,
                status: 'failed' as const,
                error: message,
              })),
            )
          },
        },
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  /**
   * Handle close.
   */
  const handleClose = () => {
    // Clean up preview URLs
    selectedFiles.forEach((f) => {
      if (f.preview_url) {
        URL.revokeObjectURL(f.preview_url)
      }
    })
    navigate(-1)
  }

  return (
    <div className="min-h-screen bg-gray-50 p-4 sm:p-6">
      {cameraMode && (
        <EvidenceCamera
          mode={cameraMode}
          maxSeconds={EVIDENCE_LIMITS.max_video_duration}
          onCapture={handleCapture}
          onClose={() => setCameraMode(null)}
        />
      )}

      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Add Evidence</h1>
          <p className="text-sm text-gray-600 mt-1">
            Capture photos or videos as evidence of completed work
          </p>
        </div>
        <button
          onClick={handleClose}
          className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
          title="Close"
        >
          <X className="w-5 h-5 text-gray-600" />
        </button>
      </div>

      {/* Offline indicator */}
      {isOffline && (
        <Alert className="mb-4 border-yellow-200 bg-yellow-50">
          <AlertCircle className="h-4 w-4 text-yellow-600" />
          <AlertDescription className="text-yellow-800">
            You are offline. Evidence will be saved locally and synced when you're back online.
          </AlertDescription>
        </Alert>
      )}

      {/* Error alert */}
      {error && (
        <Alert className="mb-4 border-red-200 bg-red-50">
          <AlertCircle className="h-4 w-4 text-red-600" />
          <AlertDescription className="text-red-800">{error}</AlertDescription>
        </Alert>
      )}

      {/* Upload progress section */}
      {isUploading && uploadProgress.length > 0 && (
        <div className="mb-6">
          <UploadProgress
            files={uploadProgress}
            overall={overallProgress}
            isUploading={isUploading}
          />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main content area */}
        <div className="lg:col-span-2 space-y-6">
          {/* Requirements section */}
          {showRequirements && (
            <Card className="border-blue-200 bg-blue-50">
              <CardHeader>
                <div className="flex items-start justify-between">
                  <CardTitle className="text-base flex items-center gap-2">
                    <Info className="w-5 h-5 text-blue-600" />
                    Evidence Requirements
                  </CardTitle>
                  <button
                    onClick={() => setShowRequirements(false)}
                    className="text-gray-400 hover:text-gray-600"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                <div>
                  <h3 className="font-medium text-sm text-gray-900 mb-2">What counts as valid evidence?</h3>
                  <ul className="space-y-2 text-sm text-gray-700">
                    <li className="flex items-start gap-2">
                      <CheckCircle className="w-4 h-4 text-green-600 mt-0.5 flex-shrink-0" />
                      <span>Clear photos showing completed work or materials</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <CheckCircle className="w-4 h-4 text-green-600 mt-0.5 flex-shrink-0" />
                      <span>Short videos demonstrating activity completion</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <CheckCircle className="w-4 h-4 text-green-600 mt-0.5 flex-shrink-0" />
                      <span>Photos must be well-lit and in focus</span>
                    </li>
                    <li className="flex items-start gap-2">
                      <CheckCircle className="w-4 h-4 text-green-600 mt-0.5 flex-shrink-0" />
                      <span>Videos must be under 60 seconds</span>
                    </li>
                  </ul>
                </div>

                <div>
                  <h3 className="font-medium text-sm text-gray-900 mb-2">Limits</h3>
                  <ul className="space-y-1 text-sm text-gray-700">
                    <li>• Maximum {EVIDENCE_LIMITS.max_photos} photos</li>
                    <li>• Maximum {EVIDENCE_LIMITS.max_videos} videos</li>
                    <li>• Maximum file size: 50 MB</li>
                    <li>• Video duration: up to {EVIDENCE_LIMITS.max_video_duration} seconds</li>
                  </ul>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Capture buttons */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Capture Evidence</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-3">
                {/* Photo from camera */}
                <button
                  onClick={() => setCameraMode('photo')}
                  disabled={!canAddPhotos || !cameraSupported}
                  className="flex flex-col items-center gap-2 p-4 border-2 border-gray-200 rounded-lg hover:border-blue-400 hover:bg-blue-50 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                  title={!canAddPhotos ? 'Maximum photos reached' : 'Take a photo'}
                >
                  <Camera className="w-6 h-6 text-gray-600" />
                  <span className="text-sm font-medium text-gray-700">Photo</span>
                </button>

                {/* Video from camera */}
                <button
                  onClick={() => setCameraMode('video')}
                  disabled={!canAddVideos || !cameraSupported}
                  className="flex flex-col items-center gap-2 p-4 border-2 border-gray-200 rounded-lg hover:border-blue-400 hover:bg-blue-50 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                  title={!canAddVideos ? 'Maximum videos reached' : 'Record a video'}
                >
                  <Play className="w-6 h-6 text-gray-600" />
                  <span className="text-sm font-medium text-gray-700">Video</span>
                </button>
              </div>
              {!cameraSupported && (
                <p className="mt-3 text-sm text-red-600">
                  This browser cannot use a camera, so evidence can't be captured here.
                </p>
              )}
            </CardContent>
          </Card>

          {/* Limits display */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Limits</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm font-medium text-gray-700">Photos</span>
                    <Badge variant={canAddPhotos ? 'secondary' : 'destructive'}>
                      {photoCount}/{EVIDENCE_LIMITS.max_photos}
                    </Badge>
                  </div>
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div
                      className="bg-blue-600 h-2 rounded-full transition-all"
                      style={{ width: `${(photoCount / EVIDENCE_LIMITS.max_photos) * 100}%` }}
                    />
                  </div>
                  {getPhotoLimitMessage() && (
                    <p className="text-xs text-red-600 mt-1">{getPhotoLimitMessage()}</p>
                  )}
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm font-medium text-gray-700">Videos</span>
                    <Badge variant={canAddVideos ? 'secondary' : 'destructive'}>
                      {videoCount}/{EVIDENCE_LIMITS.max_videos}
                    </Badge>
                  </div>
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div
                      className="bg-blue-600 h-2 rounded-full transition-all"
                      style={{ width: `${(videoCount / EVIDENCE_LIMITS.max_videos) * 100}%` }}
                    />
                  </div>
                  {getVideoLimitMessage() && (
                    <p className="text-xs text-red-600 mt-1">{getVideoLimitMessage()}</p>
                  )}
                </div>
              </div>

              {/* Video quality warnings */}
              {getVideoQualityMessage() && (
                <Alert className="mt-4 border-red-200 bg-red-50">
                  <AlertCircle className="h-4 w-4 text-red-600" />
                  <AlertDescription className="text-red-800">
                    {getVideoQualityMessage()}
                  </AlertDescription>
                </Alert>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Sidebar - Selected items */}
        <div className="lg:col-span-1">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Captured ({selectedFiles.length})
              </CardTitle>
            </CardHeader>
            <CardContent>
              {selectedFiles.length === 0 ? (
                <p className="text-sm text-gray-500 text-center py-8">
                  Nothing captured yet
                </p>
              ) : (
                <div className="space-y-3 max-h-96 overflow-y-auto">
                  {selectedFiles.map((file) => (
                    <EvidencePreview
                      key={file.local_id}
                      evidence={file}
                      onRemove={() => removeFile(file.local_id)}
                    />
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Submit button */}
          <div className="mt-4">
            <Button
              onClick={handleSubmit}
              disabled={selectedFiles.length === 0 || isUploading || isSubmitting}
              className="w-full h-11 bg-blue-600 hover:bg-blue-700 text-white font-medium"
            >
              {isUploading || isSubmitting ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Uploading...
                </>
              ) : (
                <>
                  <Upload className="w-4 h-4 mr-2" />
                  Upload ({selectedFiles.length})
                </>
              )}
            </Button>

            <Button
              onClick={handleClose}
              variant="outline"
              className="w-full mt-2"
            >
              Cancel
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
