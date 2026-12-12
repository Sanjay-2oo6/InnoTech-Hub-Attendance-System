/**
 * Create a new activity. Administrators only.
 *
 * The form itself is the shared ActivityForm, so create and edit cannot drift
 * apart on fields or validation. This page adds the one thing unique to
 * creation: seeding the form from a template.
 */

import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { useCreateActivity, useActivityTemplates } from '@/hooks/use-activity-management'
import { useEvents } from '@/hooks/use-events'
import { ActivityForm, type ActivityFormValues } from '@/components/activities/ActivityForm'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { PageHeader } from '@/pages/PageHeader'
import { toActivityRequest } from '@/lib/activity-utils'

export function AdminActivityCreatePage() {
  const navigate = useNavigate()
  const [selectedTemplate, setSelectedTemplate] = useState<string>('')
  const [seedValues, setSeedValues] = useState<Partial<ActivityFormValues> | undefined>(undefined)
  /**
   * Note: Backend does not currently accept success_criteria in CreateActivityRequest.
   * Template integration simplified until backend schema matches.
   */

  const { data: templates, isLoading: templatesLoading } = useActivityTemplates()
  const { data: sessions, isLoading: sessionsLoading } = useEvents()
  const createMutation = useCreateActivity()

  function handleUseTemplate() {
    const template = templates?.find((t) => t.template_id === selectedTemplate)
    if (!template) return

    setSeedValues({
      title: template.name,
    })
  }

  async function handleSubmit(values: ActivityFormValues) {
    try {
      const activity = await createMutation.mutateAsync({
        ...toActivityRequest(values),
        session_id: values.session_id || undefined,
      })
      navigate(`/admin/activities/${activity.id}`)
    } catch {
      // Surfaced inline by ActivityForm via the `error` prop.
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Button
        variant="ghost"
        size="sm"
        onClick={() => navigate('/admin/activities')}
        className="gap-2"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back
      </Button>

      <PageHeader title="Create activity" description="Define a new activity for volunteers." />

      {/* Optional template seed */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Start from a template (optional)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">
            Loading a template fills the form below. The new activity is an independent record —
            later changes to the template do not affect it.
          </p>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex-1 space-y-1.5">
              <Label htmlFor="activity-template">Template</Label>
              <Select
                value={selectedTemplate}
                onValueChange={setSelectedTemplate}
                disabled={templatesLoading || !templates?.length}
              >
                <SelectTrigger id="activity-template">
                  <SelectValue
                    placeholder={
                      templatesLoading
                        ? 'Loading templates…'
                        : templates?.length
                          ? 'Select a template…'
                          : 'No templates available'
                    }
                  />
                </SelectTrigger>
                <SelectContent>
                  {templates?.map((template) => (
                    <SelectItem key={template.template_id} value={template.template_id}>
                      {template.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <Button
              type="button"
              variant="outline"
              onClick={handleUseTemplate}
              disabled={!selectedTemplate || templatesLoading}
            >
              Load template
            </Button>
          </div>
        </CardContent>
      </Card>

      <ActivityForm
        mode="create"
        initialValues={seedValues}
        onSubmit={handleSubmit}
        onCancel={() => navigate('/admin/activities')}
        isSubmitting={createMutation.isPending}
        error={createMutation.isError ? createMutation.error : undefined}
        sessions={sessions}
        sessionsLoading={sessionsLoading}
      />
    </div>
  )
}
