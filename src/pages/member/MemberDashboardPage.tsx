import { Link } from 'react-router-dom'
import { ArrowRight, Bell, CalendarDays, ClipboardCheck, History, ShieldAlert } from 'lucide-react'
import { useAuth } from '@/hooks/use-auth'
import { useEvents } from '@/hooks/use-events'
import { useAttendanceHistory } from '@/hooks/use-attendance'
import { useMyBlockStatus } from '@/hooks/use-blocks'
import { PageHeader } from '@/pages/PageHeader'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  formatEventTime,
  getEventStatusColor,
  getEventStatusLabel,
  isEventActive,
} from '@/lib/event-utils'

/**
 * Member dashboard.
 *
 * Previously four "Coming soon" placeholder cards. The underlying features now
 * exist, so the cards are real entry points — leaving them as placeholders
 * would have told volunteers the app could not do things it can.
 *
 * Post-login entry point: Preloads member session and activity data for offline access.
 */
export function MemberDashboardPage() {
  const { user } = useAuth()
  const firstName = user?.full_name?.split(' ')[0] ?? 'there'

  const eventsQuery = useEvents()
  const historyQuery = useAttendanceHistory()
  const blockQuery = useMyBlockStatus()
  const activeBlock = blockQuery.data?.status === 'ACTIVE' ? blockQuery.data : null

  const events = eventsQuery.data ?? []
  const history = historyQuery.data ?? []

  const checkedInIds = new Set(history.map((record) => record.session_id))
  const openEvents = events.filter((event) => event.status === 'open')
  const activeEvent =
    openEvents.find((event) => isEventActive(event.start_time, event.end_time)) ?? null

  return (
    <div className="space-y-8">
      <PageHeader
        title={`Hi, ${firstName}`}
        description="Your volunteer dashboard — find sessions, check in, and track your attendance."
      />

      {activeBlock && (
        <Alert variant="destructive">
          <ShieldAlert className="h-4 w-4" aria-hidden="true" />
          <AlertDescription>
            <span className="font-medium">Your account is currently blocked.</span>{' '}
            {activeBlock.reason}
            {' '}
            ({activeBlock.blocked_events_remaining} event
            {activeBlock.blocked_events_remaining === 1 ? '' : 's'} remaining).
            You cannot check in to sessions until the block is lifted.
          </AlertDescription>
        </Alert>
      )}

      {/* The single most useful thing right now. */}
      {activeEvent && (
        <Card className="border-primary/40 bg-primary/5">
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Happening now</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <p className="truncate font-medium">{activeEvent.title}</p>
              <p className="text-sm text-muted-foreground">
                {formatEventTime(activeEvent.start_time)} – {formatEventTime(activeEvent.end_time)}
              </p>
            </div>
            {checkedInIds.has(activeEvent.id) ? (
              <Badge className={getEventStatusColor('open')}>Checked in</Badge>
            ) : (
              <Button asChild>
                <Link to={`/member/check-in/${activeEvent.id}`}>Check in</Link>
              </Button>
            )}
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <ActionCard
          icon={CalendarDays}
          title="Available sessions"
          description={
            eventsQuery.isLoading
              ? 'Loading sessions…'
              : `${openEvents.length} session${openEvents.length === 1 ? '' : 's'} open for check-in.`
          }
          to="/member/events"
        />
        <ActionCard
          icon={ClipboardCheck}
          title="Check in"
          description="Check in with your live location and a camera photo."
          to="/member/events"
        />
        <ActionCard
          icon={History}
          title="Attendance history"
          description={
            historyQuery.isLoading
              ? 'Loading history…'
              : `${history.length} record${history.length === 1 ? '' : 's'} so far.`
          }
          to="/member/attendance"
        />
        <ActionCard
          icon={Bell}
          title="Notifications"
          description="Stay updated on attendance and session activity."
          to="/member/notifications"
        />
      </div>

      {/* Upcoming and recent sessions */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <CardTitle>Your sessions</CardTitle>
          <Link
            to="/member/events"
            className="inline-flex items-center text-sm font-medium text-primary hover:underline"
          >
            View all
            <ArrowRight className="ml-1 h-4 w-4" aria-hidden="true" />
          </Link>
        </CardHeader>
        <CardContent>
          {eventsQuery.isLoading ? (
            <p className="text-sm text-muted-foreground">Loading sessions…</p>
          ) : eventsQuery.isError ? (
            <p className="text-sm text-destructive">Failed to load sessions.</p>
          ) : events.length === 0 ? (
            <p className="text-sm text-muted-foreground">No sessions are available to you yet.</p>
          ) : (
            <ul className="divide-y">
              {events.slice(0, 5).map((event) => (
                <li key={event.id} className="flex items-center justify-between gap-4 py-3">
                  <div className="min-w-0">
                    <p className="truncate font-medium">{event.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {formatEventTime(event.start_time)} – {formatEventTime(event.end_time)}
                    </p>
                  </div>
                  <Badge className={getEventStatusColor(event.status)}>
                    {getEventStatusLabel(event.status)}
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

function ActionCard({
  icon: Icon,
  title,
  description,
  to,
}: {
  icon: typeof CalendarDays
  title: string
  description: string
  to: string
}) {
  return (
    <Card className="transition-shadow hover:shadow-md">
      <CardHeader className="flex flex-row items-center gap-3 space-y-0">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon className="h-5 w-5" aria-hidden="true" />
        </span>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-muted-foreground">{description}</p>
        <Link
          to={to}
          className="inline-flex items-center text-sm font-medium text-primary hover:underline"
        >
          Open
          <ArrowRight className="ml-1 h-4 w-4" aria-hidden="true" />
        </Link>
      </CardContent>
    </Card>
  )
}

