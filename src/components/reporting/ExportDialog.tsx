import { useEffect, useState } from 'react'
import { AlertCircle, Download } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { reportingService } from '@/services/reporting-service'
import { buildExportFilename, downloadBlob } from '@/lib/download'
import { isApiError } from '@/lib/api'
import type { ReportFormat, ReportType } from '@/types/reporting'

interface ExportDialogProps {
  onClose?: () => void
  open?: boolean
  /** Which report to export. Defaults to attendance for existing callers. */
  reportType?: ReportType
  /** Filename stem, e.g. an event name. */
  filenameStem?: string
}

/**
 * Export dialog — per API_contract.md → GET /reports/export
 * (format=CSV|XLSX). Synchronous file download only — no async/polling, no
 * PDF/JSON, no per-field include options (not in contract).
 *
 * Downloading goes through the shared `downloadBlob`, which defers URL
 * revocation. The previous inline version revoked synchronously right after
 * click(), which can cancel the download before the browser has read the URL.
 */
export function ExportDialog({
  onClose,
  open = true,
  reportType = 'ATTENDANCE',
  filenameStem = 'attendance-report',
}: ExportDialogProps) {
  const [format, setFormat] = useState<ReportFormat>('CSV')

  const exportMutation = useMutation({
    mutationFn: (fmt: ReportFormat) => reportingService.export(reportType, fmt),
    onSuccess: (blob, fmt) => {
      downloadBlob(blob, buildExportFilename(filenameStem, fmt.toLowerCase() as 'csv' | 'xlsx'))
      onClose?.()
    },
  })

  // Escape closes the dialog, the keyboard equivalent of Cancel / backdrop click.
  useEffect(() => {
    if (!open) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose?.()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  if (!open) return null

  const formats: { value: ReportFormat; label: string; description: string }[] = [
    { value: 'CSV', label: 'CSV', description: 'Spreadsheet format — opens in Excel or Google Sheets' },
    { value: 'XLSX', label: 'Excel (XLSX)', description: 'Modern Excel workbook format' },
  ]

  return (
    <div
      className="fixed inset-0 z-50 !m-0 flex items-center justify-center bg-black/50 p-4"
      // Backdrop click dismisses, matching the Cancel button.
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="export-dialog-title"
        className="w-full max-w-md rounded-lg border bg-card text-card-foreground shadow-lg"
        // Stop clicks inside the panel from reaching the dismiss-on-backdrop handler.
        onClick={(e) => e.stopPropagation()}
      >
        <div className="border-b p-6">
          <h2 id="export-dialog-title" className="text-lg font-semibold">
            Export attendance report
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">Choose a format and download.</p>
        </div>

        <div className="space-y-4 p-6">
          <div className="space-y-3">
            {formats.map((f) => (
              <label
                key={f.value}
                className="flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition hover:bg-muted"
              >
                <input
                  type="radio"
                  name="format"
                  value={f.value}
                  checked={format === f.value}
                  onChange={() => setFormat(f.value)}
                  className="mt-1"
                />
                <div>
                  <p className="text-sm font-medium">{f.label}</p>
                  <p className="text-xs text-muted-foreground">{f.description}</p>
                </div>
              </label>
            ))}
          </div>

          {exportMutation.isError && (
            <Alert variant="destructive">
              <AlertCircle className="h-4 w-4" aria-hidden="true" />
              <AlertDescription>
                {isApiError(exportMutation.error)
                  ? exportMutation.error.message
                  : 'Export failed. Please try again.'}
              </AlertDescription>
            </Alert>
          )}
        </div>

        <div className="flex justify-end gap-2 border-t p-4">
          <Button variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => exportMutation.mutate(format)} disabled={exportMutation.isPending}>
            <Download className="mr-2 h-4 w-4" aria-hidden="true" />
            {exportMutation.isPending ? 'Exporting…' : 'Export'}
          </Button>
        </div>
      </div>
    </div>
  )
}
