import { logger } from '@/lib/logger'
/**
 * Admin Activity Review Page — Milestone 16: Phase 5-7
 *
 * Allows admin to review member submissions.
 * Features:
 * - Display submitted progress and evidence
 * - Previous review history
 * - Review actions: approve, reject, needs_revision, verify
 * - Admin remarks
 * - Revision deadline setting
 * - Review state management
 */

import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft, AlertCircle, CheckCircle, MessageSquare } from 'lucide-react'
import { useMemberAssignment } from '@/hooks/use-member-assignments'
import { useActivity } from '@/hooks/use-activity-management'
import { useEvidenceGalleryQuery } from '@/hooks/use-evidence-upload'
import { useAssignmentReviews, useReviewSubmission, useVerifyReview } from '@/hooks/use-activity-management'
import {
  getReviewStatusLabel,
  getReviewStatusColor,
  getAssignmentStatusLabel,
  getAssignmentStatusColor,
  formatActivityDate,
  formatActivityDateTime,
} from '@/lib/activity-utils'
import { EvidenceGallery } from '@/components/evidence/EvidenceGallery'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'

export function AdminActivityReviewPage() {
  const { assignmentId } = useParams<{ assignmentId: string }>()
  const navigate = useNavigate()
  // Milestone 16: the only two review outcomes are Verify (VERIFIED) and
  // Needs Changes (NEEDS_CHANGES). There is deliberately no REJECTED workflow.
  const [reviewAction, setReviewAction] = useState<'verify' | 'needs_revision' | null>(null)
  const [remarks, setRemarks] = useState('')
  const [showConfirm, setShowConfirm] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  // Fetch assignment
  const { data: assignment, isLoading: assignmentLoading, error: assignmentError } =
    useMemberAssignment(assignmentId)

  // Fetch activity
  const { data: activity, isLoading: activityLoading } = useActivity(
    assignment?.activity_id,
    { enabled: !!assignment?.activity_id },
  )

  // Fetch evidence — scoped to the assignment, not the activity
  const { data: evidence, isLoading: evidenceLoading, error: evidenceError } =
    useEvidenceGalleryQuery(assignment?.id, {
      enabled: !!assignment?.id,
    })

  // Earlier reviews of this submission; the endpoint returns everybody's
  const { data: allReviews = [], isLoading: reviewsLoading } = useAssignmentReviews()
  const reviewHistory = allReviews.filter((review) => review.assignment_id === assignmentId)

  // Review mutations
  const reviewMutation = useReviewSubmission()
  const verifyMutation = useVerifyReview()

  if (!assignmentId) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600">Assignment ID not found</p>
      </div>
    )
  }

  if (assignmentLoading || activityLoading || evidenceLoading || reviewsLoading) {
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
          onClick={() => navigate('/admin/review-queue')}
          className="mb-4"
        >
          <ArrowLeft className="h-4 w-4 mr-2" />
          Back to Review Queue
        </Button>
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>Failed to load assignment. Please try again.</AlertDescription>
        </Alert>
      </div>
    )
  }

  const isProcessing = reviewMutation.isPending || verifyMutation.isPending

  // A single confirmed action dispatches to the right mutation. Both outcomes
  // require an administrator remark (validated before the dialog can open).
  const handleConfirm = async () => {
    if (!reviewAction || !remarks.trim()) return
    setActionError(null)

    try {
      if (reviewAction === 'verify') {
        await verifyMutation.mutateAsync({
          assignmentId: assignmentId!,
          payload: { remarks: remarks.trim() },
        })
      } else {
        await reviewMutation.mutateAsync({
          assignmentId: assignmentId!,
          payload: { remarks: remarks.trim() },
        })
      }
      navigate('/admin/review-queue')
    } catch (error) {
      logger.error('Failed to submit review:', error)
      setActionError(
        error instanceof Error
          ? error.message
          : 'Failed to submit your review. Please try again.',
      )
      setShowConfirm(false)
    }
  }

  const isVerified = assignment.status === 'VERIFIED'
  const isPendingReview = assignment.status === 'UNDER_REVIEW'

  return (
    <div className="space-y-6">
      {/* Header */}
      <Button
        variant="ghost"
        onClick={() => navigate('/admin/review-queue')}
        className="mb-4"
      >
        <ArrowLeft className="h-4 w-4 mr-2" />
        Back to Review Queue
      </Button>

      {/* Submission Header */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex items-start justify-between gap-4">
            <div className="flex-1">
              <h1 className="text-3xl font-bold mb-2">{activity?.title || 'Untitled'}</h1>
              <p className="text-gray-600">
                Submitted by <span className="font-semibold">{assignment.assigned_to_name}</span> on{' '}
                {assignment.submission_date
                  ? formatActivityDateTime(assignment.submission_date)
                  : 'Unknown'}
              </p>
            </div>
            <Badge className={getAssignmentStatusColor(assignment.status)}>
              {getAssignmentStatusLabel(assignment.status)}
            </Badge>
          </div>
        </CardContent>
      </Card>

      {/* Member & Activity Info */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Member Information */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Member Information</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-sm font-medium text-gray-700">Member Name</p>
              <p className="text-lg font-semibold text-gray-900">{assignment.assigned_to_name}</p>
            </div>
            <div>
              <p className="text-sm font-medium text-gray-700">Hours Reported</p>
              <p className="text-lg font-semibold text-gray-900">
                {assignment.hours_completed || 0} / {assignment.hours_estimated || 'N/A'} hours
              </p>
            </div>
            {assignment.due_date && (
              <div>
                <p className="text-sm font-medium text-gray-700">Due Date</p>
                <p className="text-lg font-semibold text-gray-900">
                  {formatActivityDate(assignment.due_date)}
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Activity Information */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Activity Information</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {activity?.category && (
              <div>
                <p className="text-sm font-medium text-gray-700">Category</p>
                <Badge variant="outline" className="capitalize">
                  {activity.category.replace('_', ' ')}
                </Badge>
              </div>
            )}
            {activity?.priority && (
              <div>
                <p className="text-sm font-medium text-gray-700">Priority</p>
                <Badge variant="outline" className="capitalize">
                  {activity.priority}
                </Badge>
              </div>
            )}
            {activity?.estimated_hours && (
              <div>
                <p className="text-sm font-medium text-gray-700">Estimated Hours</p>
                <p className="text-gray-900">{activity.estimated_hours} hours</p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Evidence Section */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <CheckCircle className="h-4 w-4" />
            Submitted Evidence
          </CardTitle>
        </CardHeader>
        <CardContent>
          <EvidenceGallery
            evidence={evidence}
            isLoading={evidenceLoading}
            error={evidenceError}
          />
        </CardContent>
      </Card>

      {/* Review History */}
      {reviewHistory.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Review History</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {reviewHistory.map((review) => (
                <div key={review.assignment_id + review.reviewed_at} className="border-t pt-4 first:border-t-0 first:pt-0">
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div>
                      <p className="text-sm font-semibold text-gray-900">
                        {getReviewStatusLabel(review.review_status)} — {review.member_name}
                      </p>
                      <p className="text-xs text-gray-600 mt-0.5">
                        {formatActivityDateTime(review.reviewed_at)}
                      </p>
                    </div>
                    <Badge className={getReviewStatusColor(review.review_status)}>
                      {review.review_status}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Review Form — pending submissions only */}
      {!isVerified && isPendingReview && (
        <Card className="border-blue-200 bg-blue-50">
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <MessageSquare className="h-4 w-4" />
              Your Review
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {actionError && (
              <Alert variant="destructive">
                <AlertCircle className="h-4 w-4" />
                <AlertDescription>{actionError}</AlertDescription>
              </Alert>
            )}

            <div>
              <p className="text-sm font-medium text-gray-700 mb-2">Review Decision</p>
              <div className="grid grid-cols-2 gap-2">
                <Button
                  variant={reviewAction === 'verify' ? 'default' : 'outline'}
                  onClick={() => setReviewAction('verify')}
                  className={reviewAction === 'verify' ? 'bg-green-600 hover:bg-green-700' : ''}
                >
                  ✓ Verify
                </Button>
                <Button
                  variant={reviewAction === 'needs_revision' ? 'default' : 'outline'}
                  onClick={() => setReviewAction('needs_revision')}
                  className={reviewAction === 'needs_revision' ? 'bg-orange-600 hover:bg-orange-700' : ''}
                >
                  △ Needs Changes
                </Button>
              </div>
            </div>

            <div>
              <label htmlFor="review-remarks" className="text-sm font-medium text-gray-700 mb-2 block">
                {reviewAction === 'verify' ? 'Completion Remark' : 'Remarks / Feedback'}
                <span className="text-red-600"> *</span>
              </label>
              <textarea
                id="review-remarks"
                value={remarks}
                onChange={(e) => setRemarks(e.target.value)}
                placeholder={
                  reviewAction === 'verify'
                    ? 'Add a completion remark for the member...'
                    : 'Explain what the member needs to change before resubmitting...'
                }
                className="w-full px-3 py-2 border border-gray-300 rounded text-sm"
                rows={4}
              />
            </div>

            <div className="flex flex-wrap gap-2 pt-4">
              <Button
                variant="outline"
                onClick={() => {
                  setReviewAction(null)
                  setRemarks('')
                  setActionError(null)
                }}
                className="flex-1"
              >
                Clear
              </Button>
              <Button
                onClick={() => setShowConfirm(true)}
                disabled={!reviewAction || !remarks.trim() || isProcessing}
                className="flex-1 bg-blue-600 hover:bg-blue-700"
              >
                Submit Review
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Verification Success */}
      {isVerified && (
        <Alert className="border-green-200 bg-green-50">
          <CheckCircle className="h-4 w-4 text-green-600" />
          <AlertDescription className="text-green-800">
            <p className="font-semibold mb-2">✓ Verified & Complete</p>
            <p className="text-sm">
              This submission has been reviewed and verified by {assignment.verified_by_name} on{' '}
              {assignment.verified_date ? formatActivityDate(assignment.verified_date) : 'unknown date'}.
            </p>
            {assignment.admin_remarks && (
              <p className="text-sm mt-2">Remarks: {assignment.admin_remarks}</p>
            )}
          </AlertDescription>
        </Alert>
      )}

      {/* Confirmation Dialog */}
      {showConfirm && (
        <div className="fixed inset-0 z-50 !m-0 flex items-center justify-center bg-black/50 p-4">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>
                {reviewAction === 'verify' ? 'Verify Submission?' : 'Request Changes?'}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm text-gray-600">
                {reviewAction === 'verify'
                  ? 'This submission will be marked as verified and complete. The member will be notified.'
                  : 'The member will be asked to make changes and resubmit. The submission remains open until they do.'}
              </p>
              <div className="bg-gray-50 p-3 rounded border border-gray-200 max-h-32 overflow-y-auto">
                <p className="text-xs font-semibold text-gray-700 mb-1">Your Remarks:</p>
                <p className="text-sm text-gray-900">{remarks}</p>
              </div>
              <div className="flex flex-wrap gap-2 justify-end pt-4 border-t">
                <Button
                  variant="outline"
                  onClick={() => setShowConfirm(false)}
                  disabled={isProcessing}
                >
                  Back
                </Button>
                <Button
                  onClick={handleConfirm}
                  disabled={isProcessing}
                  className={
                    reviewAction === 'verify'
                      ? 'bg-green-600 hover:bg-green-700'
                      : 'bg-orange-600 hover:bg-orange-700'
                  }
                >
                  {isProcessing
                    ? 'Submitting...'
                    : reviewAction === 'verify'
                      ? 'Confirm Verify'
                      : 'Confirm Changes'}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
