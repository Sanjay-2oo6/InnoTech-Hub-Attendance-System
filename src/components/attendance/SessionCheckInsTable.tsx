import { useMemo, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { AlertCircle, Download, RefreshCw, Search, X } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Pagination } from '@/components/common/Pagination'
import { reportingService } from '@/services/reporting-service'
import { buildExportFilename, downloadBlob } from '@/lib/download'
import { formatEventDateTime } from '@/lib/event-utils'
import {
  formatVenueDistance,
  getAttendanceStatusColor,
  getAttendanceStatusLabel,
} from '@/lib/attendance-utils'
import {
  ATTENDANCE_PAGE_SIZE,
  ATTENDANCE_STATUSES,
  DEFAULT_ATTENDANCE_FILTERS,
  filterSessionCheckIns,
  hasActiveAttendanceFilters,
  type AttendanceFilterState,
} from '@/lib/attendance-filters'
import { paginate } from '@/lib/event-filters'
import { isApiError } from '@/lib/api'
import type { AttendanceStatus } from '@/types/attendance'
import type { SessionCheckIn } from '@/types/event'

export interface SessionCheckInsTableProps {
  sessionId: string
  sessionTitle: string
  records: readonly SessionCheckIn[]
  /** Refetch the session so the list reflects check-ins that arrived since load. */
  onRefresh: () => void
  isRefreshing?: boolean
}

/**
 * Administrator view of a session's check-ins.
 *
 * Search and status filtering run client-side because the session detail
 * endpoint embeds its check-ins and exposes no query parameters. Export is
 * delegated to the backend (`GET /reports/attendance.xlsx`) rather than
 * serialising the table locally — the exported file is a record of attendance,
 * and it must come from the same authority that decided each outcome.
 */
export function SessionCheckInsTable({
  sessionId,
  sessionTitle,
  records,
  onRefresh,
  isRefreshing = false,
}: SessionCheckInsTableProps) {
  const [filters, setFilters] = useState<AttendanceFilterState>(DEFAULT_ATTENDANCE_FILTERS)
  const [page, setPage] = useState(1)

  const visible = useMemo(() => filterSessionCheckIns(records, filters), [records, filters])
  const pageResult = useMemo(() => paginate(visible, page, ATTENDANCE_PAGE_SIZE), [visible, page])

  const exportMutation = useMutation({
    mutationFn: () => reportingService.attendanceXlsx(sessionId),
    onSuccess: (blob) => {
      downloadBlob(blob, buildExportFilename(`${sessionTitle}-attendance`, 'xlsx'))
    },
  })

  const isFiltered = hasActiveAttendanceFilters(filters)

  function update(patch: Partial<AttendanceFilterState>) {
    setFilters((prev) => ({ ...prev, ...patch }))
    setPage(1)
  }

  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <CardTitle>Check-ins ({records.length})</CardTitle>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={onRefresh} disabled={isRefreshing}>
            <RefreshCw
              className={`mr-2 h-4 w-4 ${isRefreshing ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            {isRefreshing ? 'Refreshing…' : 'Refresh'}
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => exportMutation.mutate()}
            disabled={exportMutation.isPending || records.length === 0}
            loading={exportMutation.isPending}
          >
            <Download className="mr-2 h-4 w-4" aria-hidden="true" />
            {exportMutation.isPending ? 'Preparing…' : 'Export'}
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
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

        {records.length > 0 && (
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="checkin-search">Search participants</Label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                  aria-hidden="true"
                />
                <Input
                  id="checkin-search"
                  type="search"
                  value={filters.search}
                  onChange={(e) => update({ search: e.target.value })}
                  placeholder="Search by name…"
                  className="pl-8"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="checkin-status">Outcome</Label>
              <Select
                value={filters.status}
                onValueChange={(value) => update({ status: value as AttendanceStatus | 'all' })}
              >
                <SelectTrigger id="checkin-status">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All outcomes</SelectItem>
                  {ATTENDANCE_STATUSES.map((status) => (
                    <SelectItem key={status} value={status}>
                      {getAttendanceStatusLabel(status)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="checkin-sort">Sort</Label>
              <Select
                value={filters.sortDirection}
                onValueChange={(value) => update({ sortDirection: value as 'asc' | 'desc' })}
              >
                <SelectTrigger id="checkin-sort">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="desc">Latest first</SelectItem>
                  <SelectItem value="asc">Earliest first</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        )}

        {isFiltered && (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-muted-foreground" role="status" aria-live="polite">
              Showing {visible.length} of {records.length} check-ins
            </p>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setFilters(DEFAULT_ATTENDANCE_FILTERS)}
            >
              <X className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
              Clear filters
            </Button>
          </div>
        )}

        {records.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">No check-ins yet.</p>
        ) : pageResult.items.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">
            No participants match these filters.
          </p>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <caption className="sr-only">Check-ins for {sessionTitle}</caption>
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th scope="col" className="py-2 pr-4 font-medium">
                      Member
                    </th>
                    <th scope="col" className="py-2 pr-4 font-medium">
                      Check-in time
                    </th>
                    <th scope="col" className="py-2 pr-4 font-medium">
                      Distance
                    </th>
                    <th scope="col" className="py-2 pr-4 font-medium">
                      GPS accuracy
                    </th>
                    <th scope="col" className="py-2 font-medium">
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {pageResult.items.map((record) => (
                    <tr key={record.id} className="border-b last:border-0">
                      <td className="py-2 pr-4 font-medium">{record.member_name}</td>
                      <td className="min-w-32 py-2 pr-4">{formatEventDateTime(record.check_in_time)}</td>
                      <td className="py-2 pr-4">{formatVenueDistance(record.distance_meters)}</td>
                      <td className="py-2 pr-4">±{Math.round(record.gps_accuracy_meters)} m</td>
                      <td className="py-2">
                        <Badge className={getAttendanceStatusColor(record.final_status)}>
                          {getAttendanceStatusLabel(record.final_status)}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <Pagination
              page={pageResult.page}
              totalPages={pageResult.totalPages}
              totalItems={pageResult.totalItems}
              pageSize={pageResult.pageSize}
              hasPrevious={pageResult.hasPrevious}
              hasNext={pageResult.hasNext}
              onPageChange={setPage}
              itemLabel="check-in"
            />
          </>
        )}
      </CardContent>
    </Card>
  )
}
