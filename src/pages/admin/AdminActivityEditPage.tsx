import { useMemo } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { AlertCircle, ArrowLeft } from 'lucide-react'
import { useActivity, useUpdateActivity } from '@/hooks/use-activity-management'
import { ActivityForm, type ActivityFormValues } from '@/components/activities/ActivityForm'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { FullPageSpinner } from '@/components/common/FullPageSpinner'
import { PageHeader } from '@/pages/PageHeader'
import { canEdit, getActivityStatusLabel, toActivityRequest } from '@/lib/activity-utils'

/**
 * Edit an existing activity.
 *
 * The detail page has always had an Edit button, but the route it navigated to
 * did not exist and neither did this page — clicking it produced a 404. The
 * update mutation and the `canEdit` guard were already in place; only the
 * screen was missing.
 *
 * Editing is restricted to draft activities (`canEdit`). Once published, an
 * activity has been shown to volunteers and may already have assignments, so
 * changing its terms underneath them is a backend decision, not a UI one.
 */
export function AdminActivityEditPage() {
  const { id: activityId } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const activityQuery = useActivity(activityId)
  const updateMutation = useUpdateActivity(activityId ?? '')

  const activity = activityQuery.data

  // Only date-like fields need reshaping; the inputs expect YYYY-MM-DD.
  const initialValues = useMemo<Partial<ActivityFormValues> | undefined>(() => {
    if (!activity) return undefined
    return {
      title: activity.title,
      description: activity.description,
      category: activity.category,
      priority: activity.priority,
      start_date: activity.start_date?.slice(0, 10),
      due_date: activity.due_date?.slice(0, 10),
      estimated_hours: activity.estimated_hours,
      instructions: activity.instructions,
    }
  }, [activity])

  const backToDetail = () => navigate(`/admin/activities/${activityId}`)

  if (!activityId) {
    return (
      <div className="space-y-4">
        <PageHeader title="Edit activity" description="No activity selected." />
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription>An activity id is required.</AlertDescription>
        </Alert>
      </div>
    )
  }

  if (activityQuery.isPending) {
    return <FullPageSpinner label="Loading activity…" />
  }

  if (activityQuery.isError || !activity) {
    return (
      <div className="space-y-4">
        <BackBar onBack={() => navigate('/admin/activities')} />
        <PageHeader title="Edit activity" description="Unable to load this activity." />
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription className="flex flex-wrap items-center gap-3">
            <span>
              {activityQuery.isError ? 'Failed to load the activity.' : 'Activity not found.'}
            </span>
            <Button variant="outline" size="sm" onClick={() => activityQuery.refetch()}>
              Retry
            </Button>
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  // Guard the route as well as the button: a link or a typed URL must not
  // present an editor for an activity the backend will refuse to update.
  if (!canEdit(activity)) {
    return (
      <div className="space-y-4">
        <BackBar onBack={backToDetail} />
        <PageHeader title={activity.title} description="This activity cannot be edited." />
        <Alert variant="warning">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription>
            Only draft activities can be edited. This one is{' '}
            <strong>{getActivityStatusLabel(activity.status).toLowerCase()}</strong>, so its details
            are fixed — volunteers may already be working to them.
          </AlertDescription>
        </Alert>
        <Button onClick={backToDetail}>Back to activity</Button>
      </div>
    )
  }

  async function handleSubmit(values: ActivityFormValues) {
    try {
      await updateMutation.mutateAsync(toActivityRequest(values))
      backToDetail()
    } catch {
      // Surfaced inline by ActivityForm via the `error` prop.
    }
  }

  return (
    <div className="space-y-4">
      <BackBar onBack={backToDetail} />

      <PageHeader
        title={`Edit: ${activity.title}`}
        description="Changes apply immediately once saved."
      />

      <ActivityForm
        mode="edit"
        initialValues={initialValues}
        onSubmit={handleSubmit}
        onCancel={backToDetail}
        isSubmitting={updateMutation.isPending}
        error={updateMutation.isError ? updateMutation.error : undefined}
      />
    </div>
  )
}

function BackBar({ onBack }: { onBack: () => void }) {
  return (
    <Button variant="ghost" size="sm" onClick={onBack} className="gap-2">
      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
      Back
    </Button>
  )
}
