import { logger } from '@/lib/logger'
/**
 * Member Activity Detail Page — Phase 3 Milestone 13 & 14
 *
 * Displays full activity details with member's assignment status.
 * Supports:
 * - Activity information and requirements
 * - Assignment accept/decline
 * - Progress tracking and timeline
 * - Start activity workflow
 * - Progress update form
 * - Evidence gallery
 */

import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle,
  Clock,
  AlertTriangle,
  Loader2,
  Plus,
  Play,
} from 'lucide-react'
import { useActivity } from '@/hooks/use-activity-management'
import { useMemberAssignment } from '@/hooks/use-member-assignments'
// Accept/Decline hooks DEPRECATED: Not in API Contract
// import {
//   useAcceptAssignment,
//   useDeclineAssignment,
// } from '@/hooks/use-activity-management'
import { useEvidenceGalleryQuery } from '@/hooks/use-evidence-upload'
import { useStartActivity, useAssignmentProgress, useAddProgressUpdate } from '@/hooks'
import { useToast } from '@/components/ui/toast'
import { EvidenceGallery } from '@/components/evidence/EvidenceGallery'
import { EvidenceSyncStatus } from '@/components/evidence/EvidenceSyncStatus'
import {
  ActivityProgressTimeline,
} from '@/components/activities'
import {
  getActivityStatusLabel,
  getActivityStatusColor,
  getPriorityColor,
  getPriorityLabel,
  getCategoryLabel,
  getAssignmentStatusLabel,
  getAssignmentStatusColor,
  formatActivityDate,
  formatHours,
  isAssignmentOverdue,
  isAssignmentDueSoon,
} from '@/lib/activity-utils'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'

export function MemberAssignmentDetailPage() {
  // Route is /member/assignments/:assignmentId (see AppRoutes.tsx)
  const { assignmentId } = useParams<{ assignmentId: string }>()
  const navigate = useNavigate()
  const { toast } = useToast()
  // const [showConfirm, setShowConfirm] = useState<'accept' | 'decline' | null>(null) // DEPRECATED: Accept/decline not in API Contract
  const [showStartConfirm, setShowStartConfirm] = useState(false)
  const [showProgressForm, setShowProgressForm] = useState(false)
  const [progressTitle, setProgressTitle] = useState('')
  const [progressDescription, setProgressDescription] = useState('')

  // ISSUE #1 FIX: Fetch assignment first to get activity_id
  const { data: memberAssignment, isLoading: assignmentLoading, error: assignmentError } = 
    useMemberAssignment(assignmentId)

  // Extract activity ID from assignment
  const activityId = memberAssignment?.activity_id

  // Fetch activity details using activity_id from assignment
  const { data: activity, isLoading: activityLoading, error: activityError } =
    useActivity(activityId, { enabled: !!activityId })

  // Mutations - Accept/decline DEPRECATED: Not in API Contract
  // const acceptMutation = useAcceptAssignment(memberAssignment?.id || '')
  // const declineMutation = useDeclineAssignment(memberAssignment?.id || '')
  const startActivityMutation = useStartActivity(memberAssignment?.id || '')
  const submitProgressMutation = useAddProgressUpdate(memberAssignment?.id || '')

  // Progress hooks
  const { data: progressTimeline, isLoading: progressLoading } = useAssignmentProgress(memberAssignment?.id || '')

  // Evidence hooks — scoped to the member's assignment, not the activity
  const { data: evidence, isLoading: evidenceLoading, error: evidenceError } =
    useEvidenceGalleryQuery(memberAssignment?.id)

  if (!assignmentId) {
    return (
      <div className="text-center py-12">
        <p className="text-red-600">Assignment ID not found</p>
      </div>
    )
  }

  if (assignmentLoading || activityLoading) {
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

  if (assignmentError || !memberAssignment) {
    return (
      <div className="space-y-6">
        <Button
          variant="ghost"
          onClick={() => navigate('/member/assignments')}
          className="mb-4"
        >
          <ArrowLeft className="h-4 w-4 mr-2" />
          Back to Assignments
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
          onClick={() => navigate('/member/assignments')}
          className="mb-4"
        >
          <ArrowLeft className="h-4 w-4 mr-2" />
          Back to Assignments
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

  // Accept/decline handlers DEPRECATED: Not in API Contract
  /*
  const handleAccept = async () => {
    if (!memberAssignment) return
    try {
      await acceptMutation.mutateAsync()
      setShowConfirm(null)
      toast({
        title: 'Success',
        description: 'Assignment accepted. You can now start the activity.',
        variant: 'success',
      })
    } catch (error) {
      logger.error('Failed to accept:', error)
      toast({
        title: 'Error',
        description: 'Failed to accept assignment. Please try again.',
        variant: 'destructive',
      })
    }
  }

  const handleDecline = async () => {
    if (!memberAssignment) return
    try {
      await declineMutation.mutateAsync()
      setShowConfirm(null)
      toast({
        title: 'Success',
        description: 'Assignment declined. You can view other activities.',
        variant: 'success',
      })
    } catch (error) {
      logger.error('Failed to decline:', error)
      toast({
        title: 'Error',
        description: 'Failed to decline assignment. Please try again.',
        variant: 'destructive',
      })
    }
  }
  */

  const handleStartActivity = async () => {
    if (!memberAssignment) return
    try {
      await startActivityMutation.mutateAsync()
      setShowStartConfirm(false)
      toast({
        title: 'Success',
        description: 'Activity started successfully. You can now submit progress updates.',
        variant: 'success',
      })
    } catch (error) {
      logger.error('Failed to start activity:', error)
      toast({
        title: 'Error',
        description: 'Failed to start activity. Please try again.',
        variant: 'destructive',
      })
    }
  }

  const handleSubmitProgress = async () => {
    if (!assignmentId || !progressTitle.trim() || !progressDescription.trim()) return
    try {
      await submitProgressMutation.mutateAsync({
        title: progressTitle,
        description: progressDescription,
      })
      setProgressTitle('')
      setProgressDescription('')
      setShowProgressForm(false)
      toast({
        title: 'Success',
        description: 'Progress update submitted successfully.',
        variant: 'success',
      })
    } catch (error) {
      logger.error('Failed to submit progress:', error)
      toast({
        title: 'Error',
        description: 'Failed to submit progress. Please try again.',
        variant: 'destructive',
      })
    }
  }

  return (
    <div className="space-y-6">
      {/* Header with back button */}
      <Button
        variant="ghost"
        onClick={() => navigate('/member/assignments')}
        className="mb-4"
      >
        <ArrowLeft className="h-4 w-4 mr-2" />
        Back to Assignments
      </Button>

      {/* Activity Header */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex justify-between items-start gap-4">
            <div className="flex-1">
              <h1 className="text-3xl font-bold mb-3">{activity.title}</h1>
              <div className="flex gap-2 mb-4 flex-wrap">
                <Badge className={getCategoryLabel(activity.category)}>
                  {getCategoryLabel(activity.category)}
                </Badge>
                <Badge className={getPriorityColor(activity.priority)}>
                  {getPriorityLabel(activity.priority)}
                </Badge>
                <Badge className={getActivityStatusColor(activity.status)}>
                  {getActivityStatusLabel(activity.status)}
                </Badge>
              </div>
              <p className="text-gray-600">
                Created by {activity.created_by_name} on{' '}
                {formatActivityDate(activity.created_date)}
              </p>
            </div>
            {activity.due_date && (
              <div className="text-right">
                <p className="text-sm text-gray-600 mb-1">Due Date</p>
                <p className="text-lg font-semibold">
                  {formatActivityDate(activity.due_date)}
                </p>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Activity Details */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Details</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <h3 className="font-semibold mb-2">Description</h3>
            <p className="text-gray-700 whitespace-pre-wrap">
              {activity.description}
            </p>
          </div>

          {activity.instructions && (
            <div>
              <h3 className="font-semibold mb-2">Instructions</h3>
              <p className="text-gray-700 whitespace-pre-wrap">
                {activity.instructions}
              </p>
            </div>
          )}

          {activity.estimated_hours && (
            <div>
              <h3 className="font-semibold mb-2">Estimated Time</h3>
              <p className="text-gray-700">{formatHours(activity.estimated_hours)}</p>
            </div>
          )}

          {activity.success_criteria && activity.success_criteria.length > 0 && (
            <div>
              <h3 className="font-semibold mb-2">Success Criteria</h3>
              <ul className="space-y-1">
                {activity.success_criteria.map((criterion, idx) => (
                  <li key={idx} className="text-gray-700 flex items-start">
                    <CheckCircle className="h-4 w-4 mr-2 mt-0.5 flex-shrink-0 text-green-600" />
                    {criterion}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Assignment Status */}
      {memberAssignment ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <Clock className="h-4 w-4" />
              Your Assignment Status
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="text-sm text-gray-600 mb-1">Status</p>
              <Badge className={getAssignmentStatusColor(memberAssignment.status)}>
                {getAssignmentStatusLabel(memberAssignment.status)}
              </Badge>
            </div>

            {memberAssignment.due_date && (
              <div>
                <p className="text-sm text-gray-600 mb-1">Due Date</p>
                <p className="font-semibold">
                  {formatActivityDate(memberAssignment.due_date)}
                </p>
              </div>
            )}

            {/* ASSIGNED: assignment is ready to start */}
            {memberAssignment.status === 'ASSIGNED' && (
              <Alert>
                <CheckCircle className="h-4 w-4 text-green-600" />
                <AlertDescription className="text-green-700">
                  This assignment has been created. You can start working on it immediately.
                </AlertDescription>
              </Alert>
            )}

            {/* What the reviewer said. IN_PROGRESS is included for work sent back
                before that had a status of its own. */}
            {memberAssignment.review_status === 'NEEDS_CHANGES' &&
              (memberAssignment.status === 'NEEDS_CHANGES' ||
                memberAssignment.status === 'IN_PROGRESS') && (
                <Alert className="border-orange-200 bg-orange-50">
                  <AlertTriangle className="h-4 w-4 text-orange-600" />
                  <AlertDescription className="text-orange-900">
                    <p className="font-semibold">Changes requested</p>
                    <p className="mt-1 whitespace-pre-wrap">{memberAssignment.admin_remarks}</p>
                    <p className="mt-2 text-xs">
                      Add a progress update or new evidence, then resubmit for review.
                    </p>
                  </AlertDescription>
                </Alert>
              )}
            {memberAssignment.status === 'VERIFIED' && (
              <Alert className="border-green-200 bg-green-50">
                <CheckCircle className="h-4 w-4 text-green-600" />
                <AlertDescription className="text-green-800">
                  <p className="font-semibold">
                    Verified{memberAssignment.verified_by_name && ` by ${memberAssignment.verified_by_name}`}
                  </p>
                  {memberAssignment.admin_remarks && (
                    <p className="mt-1 whitespace-pre-wrap">{memberAssignment.admin_remarks}</p>
                  )}
                </AlertDescription>
              </Alert>
            )}

            {/* IN_PROGRESS: assignment is already started */}
            {memberAssignment.status === 'IN_PROGRESS' && (
              <Alert>
                <CheckCircle className="h-4 w-4 text-blue-600" />
                <AlertDescription className="text-blue-700">
                  You are currently working on this activity. Add progress updates and evidence below.
                </AlertDescription>
              </Alert>
            )}

            {/* Start Activity Button — only ASSIGNED assignments show Start button */}
            {/* IN_PROGRESS assignments are already started - show progress/evidence UI instead */}
            {/* ISSUE #2 FIX: Only show Start button when status is exactly ASSIGNED, not IN_PROGRESS */}
            {memberAssignment.status === 'ASSIGNED' && (
              <div className="flex flex-wrap gap-3 pt-4 border-t">
                {showStartConfirm ? (
                  <>
                    <Alert>
                      <AlertTriangle className="h-4 w-4" />
                      <AlertDescription>
                        Are you sure you want to start this activity? You will begin
                        tracking your progress and will not be able to abandon it.
                      </AlertDescription>
                    </Alert>
                    <div className="flex flex-wrap gap-2 pt-2">
                      <Button
                        onClick={handleStartActivity}
                        disabled={startActivityMutation.isPending}
                        className="bg-blue-600 hover:bg-blue-700"
                      >
                        {startActivityMutation.isPending && (
                          <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                        )}
                        Start Activity
                      </Button>
                      <Button
                        onClick={() => setShowStartConfirm(false)}
                        variant="outline"
                      >
                        Cancel
                      </Button>
                    </div>
                  </>
                ) : (
                  <Button
                    onClick={() => setShowStartConfirm(true)}
                    className="bg-blue-600 hover:bg-blue-700 gap-2"
                  >
                    <Play className="h-4 w-4" />
                    Start Activity
                  </Button>
                )}
              </div>
            )}

            {/* Add Progress Update Button — only work that is under way can receive updates */}
            {(memberAssignment.status === 'IN_PROGRESS' ||
              memberAssignment.status === 'NEEDS_CHANGES') && (
              <div className="flex flex-wrap gap-3 pt-4 border-t">
                {showProgressForm ? (
                  <div className="w-full space-y-3">
                    <input
                      type="text"
                      placeholder="Update title (e.g., Stage Preparation)"
                      value={progressTitle}
                      onChange={(e) => setProgressTitle(e.target.value)}
                      className="w-full p-2 border rounded-md text-sm"
                      disabled={submitProgressMutation.isPending}
                    />
                    <textarea
                      placeholder="Describe your progress..."
                      value={progressDescription}
                      onChange={(e) => setProgressDescription(e.target.value)}
                      className="w-full p-2 border rounded-md text-sm"
                      rows={3}
                      disabled={submitProgressMutation.isPending}
                    />
                    <div className="flex flex-wrap gap-2">
                      <Button
                        onClick={handleSubmitProgress}
                        disabled={!progressTitle.trim() || !progressDescription.trim() || submitProgressMutation.isPending}
                        className="bg-green-600 hover:bg-green-700"
                      >
                        {submitProgressMutation.isPending && (
                          <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                        )}
                        Submit
                      </Button>
                      <Button
                        onClick={() => setShowProgressForm(false)}
                        variant="outline"
                        disabled={submitProgressMutation.isPending}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : (
                  <Button
                    onClick={() => setShowProgressForm(true)}
                    className="bg-green-600 hover:bg-green-700 gap-2"
                  >
                    <Plus className="h-4 w-4" />
                    Add Progress Update
                  </Button>
                )}
              </div>
            )}

            {/* Due date warnings */}
            {memberAssignment.status !== 'VERIFIED' && (
                <>
                  {isAssignmentOverdue({ ...memberAssignment, due_date: activity.due_date }) && (
                    <Alert variant="destructive">
                      <AlertTriangle className="h-4 w-4" />
                      <AlertDescription>
                        This assignment is overdue. Please complete and submit
                        your evidence as soon as possible.
                      </AlertDescription>
                    </Alert>
                  )}
                  {isAssignmentDueSoon({ ...memberAssignment, due_date: activity.due_date }) && (
                    <Alert>
                      <AlertTriangle className="h-4 w-4" />
                      <AlertDescription>
                        This assignment is due soon. Make sure to complete and
                        submit your evidence before the deadline.
                      </AlertDescription>
                    </Alert>
                  )}
                </>
              )}
          </CardContent>
        </Card>
      ) : (
        <Alert>
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            You are not currently assigned to this activity. Contact an
            administrator if you would like to be assigned.
          </AlertDescription>
        </Alert>
      )}

      {/* Evidence Section */}
      {memberAssignment && (
        <>
          {/* Progress Timeline — reusable, read-only chronological view */}
          {memberAssignment.status !== 'ASSIGNED' && (
            <div className="mt-6">
              <ActivityProgressTimeline
                updates={progressTimeline}
                isLoading={progressLoading}
              />
            </div>
          )}


          {/* Offline / pending-evidence synchronization. Renders only when
              there is something to report (offline, pending, syncing, lost). */}
          <EvidenceSyncStatus
            assignmentId={memberAssignment.id}
            onRecapture={() => navigate(`/member/assignments/${memberAssignment.id}/evidence`)}
            className="mt-6"
          />

          {/* Evidence Gallery */}
          <Card className="mt-6">
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 space-y-0">
              <CardTitle className="text-base">Evidence</CardTitle>
              <div className="flex flex-wrap gap-2">
                {memberAssignment.status === 'IN_PROGRESS' && (
                  <Button
                    onClick={() => navigate(`/member/assignments/${assignmentId}/submit`)}
                    size="sm"
                    className="bg-green-600 hover:bg-green-700"
                  >
                    <Plus className="h-4 w-4 mr-2" />
                    Submit for Review
                  </Button>
                )}
                {(memberAssignment.status === 'IN_PROGRESS' ||
                  memberAssignment.status === 'NEEDS_CHANGES') && (
                  <Button
                    onClick={() => navigate(`/member/assignments/${memberAssignment.id}/evidence`)}
                    size="sm"
                    className="bg-blue-600 hover:bg-blue-700"
                  >
                    <Plus className="h-4 w-4 mr-2" />
                    Add Evidence
                  </Button>
                )}
              </div>
            </CardHeader>
            <CardContent>
              <EvidenceGallery
                evidence={evidence}
                isLoading={evidenceLoading}
                error={evidenceError}
              />
            </CardContent>
          </Card>

          {/* Submission Status */}
          {(memberAssignment.status === 'UNDER_REVIEW' ||
            memberAssignment.status === 'VERIFIED' ||
            memberAssignment.status === 'NEEDS_CHANGES') && (
            <Card className="mt-6 border-blue-200 bg-blue-50">
              <CardHeader>
                <CardTitle className="text-base">Submission Status</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <p className="text-sm font-medium text-gray-700 mb-1">Review Status</p>
                  <Badge className={getAssignmentStatusColor(memberAssignment.status)}>
                    {getAssignmentStatusLabel(memberAssignment.status)}
                  </Badge>
                </div>
                {memberAssignment.status === 'NEEDS_CHANGES' && (
                  <Button
                    onClick={() => navigate(`/member/assignments/${assignmentId}/submit`)}
                    className="w-full bg-orange-600 hover:bg-orange-700"
                  >
                    Resubmit with Changes
                  </Button>
                )}
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  )
}



