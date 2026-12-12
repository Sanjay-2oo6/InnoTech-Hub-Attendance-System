import { Link } from 'react-router-dom'
import { ArrowRight, Bell, MapPin, Plus, Radio, Users } from 'lucide-react'
import { useAuth } from '@/hooks/use-auth'
import { useEvents } from '@/hooks/use-events'
import { useEventsReport } from '@/hooks/use-reporting'
import { useNotifications } from '@/hooks/use-notifications'
import { PageHeader } from '@/pages/PageHeader'
import { PendingActionsPanel } from '@/components/admin/PendingActionsPanel'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { formatEventDate, getEventStatusColor, getEventStatusLabel, isEventActive } from '@/lib/event-utils'
import { summariseEventsReport } from '@/lib/dashboard-utils'
import { formatNumber, formatPercentage } from '@/lib/reporting-utils'
import { getNotificationMeta, formatNotificationTime } from '@/lib/notification-utils'

/**
 * Administrator dashboard.
 *
 * Every panel is backend-backed now: the three "coming with later slices"
 * placeholders became real once presence (Phase 2), emergency tickets, and the
 * activity layer (Phase 3) shipped. Attendance/monitoring overviews link out to
 * the full pages rather than polling here — the dashboard should load once and
 * stay cheap, not run every feature's live query at the same time.
 */
export function AdminDashboardPage() {
  const { user } = useAuth()
  const firstName = user?.full_name?.split(' ')[0] ?? 'Admin'

  const eventsQuery = useEvents()
  const eventsReportQuery = useEventsReport()
  const notificationsQuery = useNotifications()

  const events = eventsQuery.data ?? []
  const counts = {
    total: events.length,
    open: events.filter((e) => e.status === 'open').length,
    scheduled: events.filter((e) => e.status === 'scheduled').length,
    closed: events.filter((e) => e.status === 'closed').length,
  }

  const activeEvents = events
    .filter((e) => e.status === 'open' || e.status === 'scheduled')
    .slice(0, 5)

  const completedEvents = events
    .filter((e) => e.status === 'closed')
    .sort((a, b) => (b.date ?? b.start_time).localeCompare(a.date ?? a.start_time))
    .slice(0, 5)

  // Sessions running right now — the ones worth monitoring live.
  const liveEvents = events.filter(
    (e) => e.status === 'open' && isEventActive(e.start_time, e.end_time),
  )

  const attendance = summariseEventsReport(eventsReportQuery.data ?? [])
  const recentNotifications = [...(notificationsQuery.data ?? [])]
    .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
    .slice(0, 5)

  return (
    <div className="space-y-8">
      <PageHeader
        title={`Welcome, ${firstName}`}
        description="Administrator dashboard — manage sessions, review requests, and monitor attendance."
      />

      {/* Summary cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Total sessions" value={counts.total} loading={eventsQuery.isPending} />
        <StatCard label="Open" value={counts.open} loading={eventsQuery.isPending} accent="text-green-600" />
        <StatCard label="Scheduled" value={counts.scheduled} loading={eventsQuery.isPending} accent="text-amber-600" />
        <StatCard label="Closed" value={counts.closed} loading={eventsQuery.isPending} accent="text-slate-600" />
      </div>

      {/* Attendance overview + monitoring overview */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <CardTitle className="flex items-center gap-2 text-base">
              <Users className="h-5 w-5" aria-hidden="true" />
              Attendance overview
            </CardTitle>
            <Link
              to="/admin/reporting"
              className="inline-flex items-center text-sm font-medium text-primary hover:underline"
            >
              Reports
              <ArrowRight className="ml-1 h-4 w-4" aria-hidden="true" />
            </Link>
          </CardHeader>
          <CardContent>
            {eventsReportQuery.isPending ? (
              <p className="text-sm text-muted-foreground">Loading attendance…</p>
            ) : eventsReportQuery.isError ? (
              <p className="text-sm text-muted-foreground">
                Attendance summary is unavailable right now.
              </p>
            ) : attendance.eventCount === 0 ? (
              <p className="text-sm text-muted-foreground">No attendance data yet.</p>
            ) : (
              <div className="grid grid-cols-3 gap-3 text-center">
                <Metric label="Expected" value={formatNumber(attendance.totalRegistered)} />
                <Metric
                  label="Checked in"
                  value={formatNumber(attendance.totalCheckedIn)}
                  accent="text-green-600"
                />
                <Metric label="Check-in rate" value={formatPercentage(attendance.overallCheckInRate)} />
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0">
            <CardTitle className="flex items-center gap-2 text-base">
              <Radio className="h-5 w-5" aria-hidden="true" />
              Live monitoring
            </CardTitle>
            <Badge variant={liveEvents.length > 0 ? 'default' : 'secondary'}>
              {liveEvents.length} live
            </Badge>
          </CardHeader>
          <CardContent>
            {eventsQuery.isPending ? (
              <p className="text-sm text-muted-foreground">Loading sessions…</p>
            ) : liveEvents.length === 0 ? (
              <p className="rounded-lg border border-dashed p-4 text-center text-sm text-muted-foreground">
                No sessions are running right now.
              </p>
            ) : (
              <ul className="space-y-2">
                {liveEvents.slice(0, 4).map((e) => (
                  <li key={e.id} className="flex items-center justify-between gap-3">
                    <span className="min-w-0 truncate text-sm font-medium">{e.title}</span>
                    <Button asChild variant="outline" size="sm">
                      <Link to={`/admin/events/${e.id}/monitoring`}>
                        <MapPin className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                        Monitor
                      </Link>
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Pending administrative actions */}
      <PendingActionsPanel />

      {/* Active & upcoming sessions */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <CardTitle>Active &amp; upcoming sessions</CardTitle>
          <Link
            to="/admin/events"
            className="inline-flex items-center text-sm font-medium text-primary hover:underline"
          >
            View all
            <ArrowRight className="ml-1 h-4 w-4" aria-hidden="true" />
          </Link>
        </CardHeader>
        <CardContent>
          {eventsQuery.isPending ? (
            <p className="text-sm text-muted-foreground">Loading sessions…</p>
          ) : eventsQuery.isError ? (
            <p className="text-sm text-destructive">Failed to load sessions.</p>
          ) : activeEvents.length === 0 ? (
            <div className="rounded-lg border border-dashed p-8 text-center">
              <p className="text-sm text-muted-foreground">No active or upcoming sessions.</p>
              <Button asChild className="mt-4">
                <Link to="/admin/events/new">
                  <Plus className="mr-2 h-4 w-4" aria-hidden="true" />
                  Create session
                </Link>
              </Button>
            </div>
          ) : (
            <ul className="divide-y">
              {activeEvents.map((e) => (
                <li key={e.id} className="flex items-center justify-between gap-4 py-3">
                  <div className="min-w-0">
                    <Link to={`/admin/events/${e.id}`} className="font-medium hover:underline">
                      {e.title}
                    </Link>
                    <p className="text-xs text-muted-foreground">
                      {formatEventDate(e.date ?? e.start_time)}
                    </p>
                  </div>
                  <Badge className={getEventStatusColor(e.status)}>{getEventStatusLabel(e.status)}</Badge>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {/* Recently completed sessions */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <CardTitle>Recently completed sessions</CardTitle>
          <Link
            to="/admin/events"
            className="inline-flex items-center text-sm font-medium text-primary hover:underline"
          >
            View all
            <ArrowRight className="ml-1 h-4 w-4" aria-hidden="true" />
          </Link>
        </CardHeader>
        <CardContent>
          {eventsQuery.isPending ? (
            <p className="text-sm text-muted-foreground">Loading sessions…</p>
          ) : completedEvents.length === 0 ? (
            <p className="text-sm text-muted-foreground">No completed sessions yet.</p>
          ) : (
            <ul className="divide-y">
              {completedEvents.map((e) => (
                <li key={e.id} className="flex items-center justify-between gap-4 py-3">
                  <div className="min-w-0">
                    <Link to={`/admin/events/${e.id}`} className="font-medium hover:underline">
                      {e.title}
                    </Link>
                    <p className="text-xs text-muted-foreground">
                      {formatEventDate(e.date ?? e.start_time)}
                    </p>
                  </div>
                  <Badge className={getEventStatusColor(e.status)}>
                    {getEventStatusLabel(e.status)}
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {/* Recent activity */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <CardTitle className="flex items-center gap-2">
            <Bell className="h-5 w-5" aria-hidden="true" />
            Recent activity
          </CardTitle>
          <Link
            to="/admin/notifications"
            className="inline-flex items-center text-sm font-medium text-primary hover:underline"
          >
            All notifications
            <ArrowRight className="ml-1 h-4 w-4" aria-hidden="true" />
          </Link>
        </CardHeader>
        <CardContent>
          {notificationsQuery.isPending ? (
            <p className="text-sm text-muted-foreground">Loading recent activity…</p>
          ) : notificationsQuery.isError ? (
            <p className="text-sm text-muted-foreground">Recent activity is unavailable right now.</p>
          ) : recentNotifications.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nothing recent to show.</p>
          ) : (
            <ul className="divide-y">
              {recentNotifications.map((n) => {
                const Icon = getNotificationMeta(n.type).icon
                return (
                  <li key={n.id} className="flex items-start gap-3 py-3">
                    <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium">{n.title}</p>
                      <p className="truncate text-xs text-muted-foreground">{n.message}</p>
                    </div>
                    <span className="shrink-0 text-xs text-muted-foreground">
                      {formatNotificationTime(n.created_at)}
                    </span>
                  </li>
                )
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

function StatCard({
  label,
  value,
  loading,
  accent,
}: {
  label: string
  value: number
  loading?: boolean
  accent?: string
}) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
      </CardHeader>
      <CardContent>
        <p className={cn('text-2xl font-bold', accent)}>{loading ? '—' : value}</p>
      </CardContent>
    </Card>
  )
}

function Metric({ label, value, accent }: { label: string; value: string; accent?: string }) {
  return (
    <div className="rounded-lg border p-3">
      <p className={cn('text-xl font-bold', accent)}>{value}</p>
      <p className="text-xs text-muted-foreground">{label}</p>
    </div>
  )
}
