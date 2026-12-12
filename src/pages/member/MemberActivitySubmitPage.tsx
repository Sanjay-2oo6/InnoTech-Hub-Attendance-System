/**
 * Member Activity Submit Page — Milestone 16: Phase 1-2
 *
 * Allows member to submit completed activity for admin review.
 * Displays:
 * - Submission preparation summary
 * - Evidence summary
 * - Progress history
 * - Final submission confirmation
 * - Submission progress indicator
 */

import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft, AlertCircle } from 'lucide-react'
import { useMemberAssignment } from '@/hooks/use-member-assignments'
import { useActivity } from '@/hooks/use-activity-management'
import { useEvidenceGalleryQuery } from '@/hooks/use-evidence-upload'
import { useSubmitActivity } from '@/hooks/use-activity-management'
import { SubmissionPreparation } from '@/components/submission/SubmissionPreparation'
import { SubmissionProgress } from '@/components/submission/SubmissionProgress'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'

export function MemberActivitySubmitPage() {
  const { assignmentId } = useParams<{ assignmentId: string }>()
  const navigate = useNavigate()
  const [submissionStatus, setSubmissionStatus] = useState<'idle' | 'submitting' | 'success' | 'error'>(
    'idle',
  )
  const [submissionError, setSubmissionError] = useState<string>()

  // Fetch assignment details
  const { data: assignment, isLoading: assignmentLoading, error: assignmentError } =
    useMemberAssignment(assignmentId)

  // Fetch activity details
  const { data: activity, isLoading: activityLoading, error: activityError } = useActivity(
    assignment?.activity_id,
    { enabled: !!assignment?.activity_id },
  )

  // Fetch evidence — scoped to the assignment, not the activity
  const { data: evidence, isLoading: evidenceLoading } =
    useEvidenceGalleryQuery(assignmentId, {
      enabled: !!assignmentId,
    })

  // Submission mutation
  const submitMutation = useSubmitActivity()

  if (!assignmentId) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600">Assignment ID not found</p>
      </div>
    )
  }

  if (assignmentLoading || activityLoading || evidenceLoading) {
    return (
      <div className="space-y-6">
        {[...Array(3)].map((_, i) => (
          <Card key={i} className="animate-pulse">
            <CardContent className="h-32" />
          </Card>
        ))}
      </div>
    )
  }

  if (assignmentError || !assignment) {
    return (
      <div className="space-y-6">
        <Button
          variant="ghost"
          onClick={() => navigate('/member/activities')}
          className="mb-4"
        >
          <ArrowLeft className="h-4 w-4 mr-2" />
          Back to Activities
        </Button>
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Failed to load assignment. Please try again.
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  if (activityError || !activity) {
    return (
      <div className="space-y-6">
        <Button
          variant="ghost"
          onClick={() => navigate('/member/activities')}
          className="mb-4"
        >
          <ArrowLeft className="h-4 w-4 mr-2" />
          Back to Activities
        </Button>
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Failed to load activity. Please try again.
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  const handleSubmit = async (payload: { notes?: string; hours_completed?: number }) => {
    setSubmissionStatus('submitting')
    setSubmissionError(undefined)

    try {
      await submitMutation.mutateAsync({
        assignmentId,
        payload,
      })
      setSubmissionStatus('success')

      // Redirect after 2 seconds
      setTimeout(() => {
        navigate(`/member/assignments/${assignmentId}`)
      }, 2000)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to submit activity'
      setSubmissionError(message)
      setSubmissionStatus('error')
    }
  }

  const handleCancel = () => {
    navigate(`/member/assignments/${assignmentId}`)
  }

  return (
    <div className="space-y-6">
      {/* Header with back button */}
      <Button
        variant="ghost"
        onClick={() => navigate('/member/activities')}
        className="mb-4"
      >
        <ArrowLeft className="h-4 w-4 mr-2" />
        Back to Activities
      </Button>

      {/* Submission status */}
      {submissionStatus !== 'idle' && (
        <SubmissionProgress
          status={submissionStatus}
          error={submissionError}
          onDismiss={
            submissionStatus === 'success'
              ? () => navigate(`/member/assignments/${assignmentId}`)
              : undefined
          }
        />
      )}

      {/* Main content */}
      {submissionStatus === 'idle' && (
        <SubmissionPreparation
          assignment={assignment}
          activity={activity}
          evidence={evidence}
          isLoading={assignmentLoading || activityLoading || evidenceLoading}
          isSubmitting={submitMutation.isPending}
          onSubmit={handleSubmit}
          onCancel={handleCancel}
        />
      )}
    </div>
  )
}
