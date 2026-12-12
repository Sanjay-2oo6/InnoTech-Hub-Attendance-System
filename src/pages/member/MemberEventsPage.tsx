import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, CalendarDays, CheckCircle2, ClipboardCheck, History } from 'lucide-react'
import { useEvents } from '@/hooks/use-events'
import { useAttendanceHistory } from '@/hooks/use-attendance'
import { PageHeader } from '@/pages/PageHeader'
import { CheckOutButton } from '@/components/attendance/CheckOutButton'
import { EventFilterBar } from '@/components/events/EventFilterBar'
import { Pagination } from '@/components/common/Pagination'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  applyEventFilters,
  DEFAULT_EVENT_FILTERS,
  DEFAULT_PAGE_SIZE,
  type EventFilterState,
} from '@/lib/event-filters'
import {
  formatEventDate,
  formatEventTime,
  getEventStatusColor,
  getEventStatusLabel,
  getTimeUntilEventEnd,
  isEventActive,
} from '@/lib/event-utils'
import { emergencyRequestPath, formatAttendanceTime } from '@/lib/attendance-utils'
import type { AttendanceHistoryItem } from '@/types/attendance'
import type { EventSummary } from '@/types/event'

/**
 * Member-facing session list.
 *
 * This page is what makes check-in reachable: the route
 * /member/check-in/:eventId already existed but nothing linked to it, so a
 * volunteer could only reach the core workflow by typing a URL.
 *
 * Sessions come from GET /sessions, which the backend scopes by role — the
 * member sees their own sessions, not every session in the system.
 */
export function MemberEventsPage() {
  const navigate = useNavigate()
  const [filters, setFilters] = useState<EventFilterState>({
    ...DEFAULT_EVENT_FILTERS,
    sortDirection: 'asc',
  })
  const [page, setPage] = useState(1)

  const eventsQuery = useEvents()
  const historyQuery = useAttendanceHistory()

  const allEvents = useMemo(() => eventsQuery.data ?? [], [eventsQuery.data])

  /**
   * This member's attendance records, by session id. They come from the
   * backend rather than this browser's storage, so checking out and emergency
   * leave work on any device, not only the one used to check in.
   */
  const attendanceBySession = useMemo(
    () => new Map((historyQuery.data ?? []).map((record) => [record.session_id, record])),
    [historyQuery.data],
  )

  /** The session happening right now, if any. */
  const activeEvent = useMemo(
    () =>
      allEvents.find(
        (event) => event.status === 'open' && isEventActive(event.start_time, event.end_time),
      ) ?? null,
    [allEvents],
  )

  const openCount = allEvents.filter((e) => e.status === 'open').length
  const completedCount = allEvents.filter((e) => e.status === 'closed').length

  const result = useMemo(
    () => applyEventFilters(allEvents, filters, page, DEFAULT_PAGE_SIZE),
    [allEvents, filters, page],
  )

  function handleFilterChange(next: EventFilterState) {
    setFilters(next)
    setPage(1)
  }

  if (eventsQuery.isError) {
    return (
      <div className="space-y-4">
        <PageHeader title="Sessions" description="Find a session and check in." />
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription className="flex flex-wrap items-center gap-3">
            <span>Failed to load sessions. Please try again.</span>
            <Button variant="outline" size="sm" onClick={() => eventsQuery.refetch()}>
              Retry
            </Button>
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Sessions"
        description="Find a session, check in, and review the ones you have completed."
      />

      {/* Happening now — the most actionable thing on the page, so it leads. */}
      {activeEvent && (
        <Card className="border-primary/40 bg-primary/5">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <ClipboardCheck className="h-5 w-5 text-primary" aria-hidden="true" />
              Happening now
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <p className="truncate font-medium">{activeEvent.title}</p>
              <p className="text-sm text-muted-foreground">
                {formatEventTime(activeEvent.start_time)} – {formatEventTime(activeEvent.end_time)} ·{' '}
                {getTimeUntilEventEnd(activeEvent.end_time)}
              </p>
            </div>
            {attendanceBySession.has(activeEvent.id) ? (
              <Badge className="bg-success/10 text-success">
                <CheckCircle2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                {attendanceBySession.get(activeEvent.id)?.checked_out ? 'Checked out' : 'Checked in'}
              </Badge>
            ) : (
              <Button onClick={() => navigate(`/member/check-in/${activeEvent.id}`)}>
                Check in
              </Button>
            )}
          </CardContent>
        </Card>
      )}

      {/* Overview */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatTile label="Open now" value={openCount} />
        <StatTile label="Completed" value={completedCount} />
        <StatTile label="Your check-ins" value={attendanceBySession.size} />
        <Card className="flex items-center justify-center p-3">
          <Button asChild variant="ghost" size="sm" className="h-auto whitespace-normal">
            <Link to="/member/attendance">
              <History className="mr-2 h-4 w-4" aria-hidden="true" />
              Participation history
            </Link>
          </Button>
        </Card>
      </div>

      <EventFilterBar
        filters={filters}
        onChange={handleFilterChange}
        onReset={() => handleFilterChange({ ...DEFAULT_EVENT_FILTERS, sortDirection: 'asc' })}
        resultCount={result.filteredCount}
        totalCount={allEvents.length}
      />

      {/* `isPending` rather than `isLoading`: a pending-but-not-fetching query
          (between retries, or paused) would otherwise fall through every
          branch and leave a blank area with no explanation. */}
      {eventsQuery.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-lg border bg-muted" />
          ))}
        </div>
      ) : result.items.length === 0 ? (
        <div className="rounded-lg border border-dashed p-12 text-center">
          <p className="text-muted-foreground">
            {allEvents.length === 0
              ? 'No sessions are available to you yet.'
              : 'No sessions match these filters.'}
          </p>
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {result.items.map((event) => (
              <MemberEventCard
                key={event.id}
                event={event}
                attendance={attendanceBySession.get(event.id)}
                onCheckIn={() => navigate(`/member/check-in/${event.id}`)}
              />
            ))}
          </div>

          <Pagination
            page={result.page}
            totalPages={result.totalPages}
            totalItems={result.totalItems}
            pageSize={result.pageSize}
            hasPrevious={result.hasPrevious}
            hasNext={result.hasNext}
            onPageChange={setPage}
            itemLabel="session"
          />
        </>
      )}
    </div>
  )
}

function StatTile({ label, value }: { label: string; value: number }) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-2xl font-bold">{value}</p>
      </CardContent>
    </Card>
  )
}

function MemberEventCard({
  event,
  attendance,
  onCheckIn,
}: {
  event: EventSummary
  /** This member's record for the session, if they have checked in. */
  attendance?: AttendanceHistoryItem
  onCheckIn: () => void
}) {
  const navigate = useNavigate()
  const canCheckIn = event.status === 'open' && !attendance
  // Checked in to a session that is still running: they can leave it
  const isAttending =
    event.status === 'open' &&
    !!attendance &&
    !attendance.checked_out &&
    isEventActive(event.start_time, event.end_time)

  // Navigate to activities filtered by this session
  const handleCardClick = () => {
    navigate(`/member/activities?session=${event.id}`)
  }

  return (
    <Card 
      className="flex flex-col cursor-pointer hover:border-primary/50 transition-colors" 
      onClick={handleCardClick}
    >
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-3">
          <CardTitle className="truncate text-lg">{event.title}</CardTitle>
          <Badge className={getEventStatusColor(event.status)}>
            {getEventStatusLabel(event.status)}
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col gap-4">
        <div className="space-y-1 text-sm">
          <div className="flex items-center gap-2 text-muted-foreground">
            <CalendarDays className="h-4 w-4" aria-hidden="true" />
            <span>{formatEventDate(event.date ?? event.start_time)}</span>
          </div>
          <p className="pl-6 text-xs text-muted-foreground">
            {formatEventTime(event.start_time)} – {formatEventTime(event.end_time)}
          </p>
        </div>

        {/* The card itself is a link to the session's activities; these are not. */}
        <div className="mt-auto space-y-2 border-t pt-3" onClick={(e) => e.stopPropagation()}>
          {attendance ? (
            <>
              <p className="flex items-center gap-2 text-sm text-success">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                {attendance.check_out_time
                  ? `You checked out at ${formatAttendanceTime(attendance.check_out_time)}`
                  : 'You checked in'}
              </p>
              {isAttending && (
                <>
                  <Button size="sm" className="w-full" onClick={onCheckIn}>
                    Share my location
                  </Button>
                  <CheckOutButton
                    attendanceId={attendance.id}
                    sessionTitle={event.title}
                    className="w-full"
                  />
                  <Button
                    size="sm"
                    variant="outline"
                    className="h-auto min-h-9 w-full whitespace-normal border-orange-300 text-orange-600 hover:bg-orange-50"
                    onClick={() => navigate(emergencyRequestPath(attendance))}
                  >
                    Request Emergency Leave
                  </Button>
                </>
              )}
            </>
          ) : canCheckIn ? (
            <Button size="sm" className="w-full" onClick={onCheckIn}>
              Check in
            </Button>
          ) : (
            <p className="text-xs text-muted-foreground">
              {event.status === 'scheduled'
                ? 'Check-in opens when the session starts.'
                : 'This session is closed.'}
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
