/**
 * Template Detail Page — Module 13
 *
 * Administrator page for viewing full template details.
 * Shows all template information with edit and apply actions.
 */

import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft, Edit, AlertCircle } from 'lucide-react'
import { useTemplateDetail } from '@/hooks/use-activity-management'
import { PageHeader } from '@/pages/PageHeader'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'

export function TemplateDetailPage() {
  const { templateId } = useParams<{ templateId: string }>()
  const navigate = useNavigate()

  const {
    data: template,
    isLoading,
    error,
    refetch,
  } = useTemplateDetail(templateId)

  if (isLoading) {
    return (
      <div className="space-y-6 py-8">
        <div className="animate-pulse space-y-4">
          <div className="h-8 w-64 bg-gray-200 rounded" />
          <div className="h-32 bg-gray-200 rounded" />
          <div className="h-64 bg-gray-200 rounded" />
        </div>
      </div>
    )
  }

  if (error || !template) {
    return (
      <div className="space-y-6 py-8">
        <Button variant="ghost" onClick={() => navigate('/admin/templates')} className="mb-4">
          <ArrowLeft className="h-4 w-4 mr-2" />
          Back to Templates
        </Button>

        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Failed to load template details. Please try again.
            <Button onClick={() => refetch()} variant="ghost" size="sm" className="ml-2">
              Retry
            </Button>
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  return (
    <div className="space-y-6 py-8">
      <Button variant="ghost" onClick={() => navigate('/admin/templates')} className="mb-4">
        <ArrowLeft className="h-4 w-4 mr-2" />
        Back to Templates
      </Button>

      <PageHeader
        title={template.name}
        description="Template Details"
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() => navigate(`/admin/templates/${templateId}/apply`)}
              className="bg-green-600 hover:bg-green-700 gap-2"
            >
              Apply Template
            </Button>
            <Button
              onClick={() => navigate(`/admin/templates/${templateId}/edit`)}
              variant="outline"
              className="gap-2"
            >
              <Edit className="h-4 w-4" />
              Edit Template
            </Button>
          </div>
        }
      />

      {/* Template Information */}
      <Card>
        <CardHeader>
          <CardTitle>Basic Information</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <label className="text-sm font-medium text-gray-600">Template Name</label>
            <p className="text-base">{template.name}</p>
          </div>

          <div>
            <label className="text-sm font-medium text-gray-600">Event Type</label>
            <p className="text-base">{template.event_type}</p>
          </div>

          <div>
            <label className="text-sm font-medium text-gray-600">Template ID</label>
            <p className="text-sm font-mono text-gray-500">{template.template_id}</p>
          </div>
        </CardContent>
      </Card>

      {/* Activities */}
      {template.activities.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Activities ({template.activities.length})</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {template.activities.map((activity, index) => (
                <div key={index} className="flex items-center gap-3 p-3 bg-gray-50 rounded-lg">
                  <span className="text-sm font-medium text-gray-500 w-6">{index + 1}.</span>
                  <div className="flex-1">
                    <p className="font-medium text-sm">{activity.title}</p>
                    <p className="text-xs text-gray-500 mt-0.5">
                      {activity.category} · {activity.priority}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
