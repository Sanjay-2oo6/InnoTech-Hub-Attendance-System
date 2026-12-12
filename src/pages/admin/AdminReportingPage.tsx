import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertCircle, ArrowLeft, Download } from 'lucide-react'
import { useAttendanceReport } from '@/hooks/use-reporting'
import { ExportDialog } from '@/components/reporting/ExportDialog'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { FullPageSpinner } from '@/components/common/FullPageSpinner'
import { PageHeader } from '@/pages/PageHeader'
import { formatNumber } from '@/lib/reporting-utils'

/**
 * Administrator attendance report — per API_contract.md → GET /reports/attendance.
 * The contract returns aggregate counts only (no per-participant array); the
 * per-participant check-in list lives on the session detail page.
 */
export function AdminReportingPage() {
  const { eventId } = useParams<{ eventId: string }>()
  const [exportOpen, setExportOpen] = useState(false)
  const reportQuery = useAttendanceReport(eventId ?? null)

  if (reportQuery.isLoading) {
    return <FullPageSpinner label="Loading attendance report…" />
  }

  const report = reportQuery.data
  const checkInRate =
    report && report.total_registered > 0
      ? Math.round((report.checked_in / report.total_registered) * 100)
      : 0

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between border-b pb-4">
        <Link
          to={eventId ? `/admin/events/${eventId}` : '/admin/events'}
          className="inline-flex items-center text-sm font-medium text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="mr-1 h-4 w-4" aria-hidden="true" />
          Back to session
        </Link>
        <Button onClick={() => setExportOpen(true)} disabled={!eventId}>
          <Download className="mr-2 h-4 w-4" aria-hidden="true" />
          Export (CSV/XLSX)
        </Button>
      </div>

      <PageHeader title="Attendance report" description="Aggregate attendance statistics for this session." />

      {reportQuery.isError || !eventId ? (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription>Failed to load the attendance report. Please try again.</AlertDescription>
        </Alert>
      ) : report ? (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
            <Stat label="Members" value={report.total_registered} />
            <Stat label="Checked in" value={report.checked_in} accent="text-green-600" />
            <Stat label="Checked out" value={report.checked_out} accent="text-blue-600" />
            <Stat label="Absent" value={report.absent} accent="text-red-600" />
            <Stat label="Pending verification" value={report.pending_verification} accent="text-amber-600" />
          </div>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">Check-in rate</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-bold">{checkInRate}%</p>
              <p className="text-xs text-muted-foreground">
                {formatNumber(report.checked_in)} of {formatNumber(report.total_registered)} members
              </p>
            </CardContent>
          </Card>

          <Alert>
            <AlertCircle className="h-4 w-4" aria-hidden="true" />
            <AlertDescription>
              This report shows aggregate counts (per API contract). Per-participant check-ins are on the{' '}
              <Link to={`/admin/events/${eventId}`} className="font-medium underline">
                session detail
              </Link>{' '}
              page.
            </AlertDescription>
          </Alert>
        </>
      ) : null}

      {eventId && <ExportDialog open={exportOpen} onClose={() => setExportOpen(false)} />}
    </div>
  )
}

function Stat({ label, value, accent }: { label: string; value: number; accent?: string }) {
  return (
    <div className="rounded-lg border p-4">
      <p className="mb-1 text-sm text-muted-foreground">{label}</p>
      <p className={`text-2xl font-bold ${accent ?? ''}`}>{formatNumber(value)}</p>
    </div>
  )
}
