/**
 * Admin Activity Management Page — Phase 3 Milestone 12
 *
 * Lists activities with search, status/priority/category/event filters, and
 * pagination. Filters live in the URL, so they survive navigating to an
 * activity and back (and are bookmarkable/shareable) rather than being lost the
 * moment the page unmounts.
 */

import { useMemo } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Plus, Search, Filter, AlertCircle } from 'lucide-react'
import { useActivityList } from '@/hooks/use-activity-management'
import { useEvents } from '@/hooks/use-events'
import {
  getActivityStatusLabel,
  getActivityStatusColor,
  getPriorityLabel,
  getPriorityColor,
  getCategoryLabel,
} from '@/lib/activity-utils'
import type {
  ActivityFilters,
  ActivityStatus,
  ActivityPriority,
  ActivityCategory,
} from '@/types/activity'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'

const PAGE_SIZE = 10

const STATUS_OPTIONS: ActivityStatus[] = ['DRAFT', 'PUBLISHED', 'CANCELLED', 'ARCHIVED']
const PRIORITY_OPTIONS: ActivityPriority[] = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
const CATEGORY_OPTIONS: ActivityCategory[] = [
  'training',
  'community_service',
  'event_support',
  'administrative',
  'other',
]

export function AdminActivityPage() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()

  const search = params.get('search') ?? ''
  const statusFilter = params.get('status') ?? ''
  const priorityFilter = params.get('priority') ?? ''
  const categoryFilter = params.get('category') ?? ''
  const eventFilter = params.get('event') ?? ''
  const page = Math.max(0, Number(params.get('page') ?? '0') || 0)

  const eventsQuery = useEvents()

  /**
   * Update one or more filter params. Any filter change resets to the first
   * page (except an explicit page change), so a narrower result set can't
   * strand the user on a now-empty page.
   */
  function updateParams(patch: Record<string, string>, resetPage = true) {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        for (const [key, value] of Object.entries(patch)) {
          if (value) next.set(key, value)
          else next.delete(key)
        }
        if (resetPage) next.delete('page')
        return next
      },
      { replace: true },
    )
  }

  const filters: ActivityFilters = useMemo(
    () => ({
      skip: page * PAGE_SIZE,
      limit: PAGE_SIZE,
      search: search || undefined,
      status: statusFilter ? [statusFilter as ActivityStatus] : undefined,
      priority: priorityFilter ? [priorityFilter as ActivityPriority] : undefined,
      category: categoryFilter ? [categoryFilter as ActivityCategory] : undefined,
      event_id: eventFilter || undefined,
    }),
    [page, search, statusFilter, priorityFilter, categoryFilter, eventFilter],
  )

  const { data, isLoading, error } = useActivityList(filters)
  const totalPages = data ? Math.ceil(data.total / PAGE_SIZE) : 0

  function handleResetFilters() {
    setParams({}, { replace: true })
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Activities</h1>
          <p className="mt-1 text-muted-foreground">Manage volunteer activities and assignments</p>
        </div>
        <Button onClick={() => navigate('/admin/activities/new')} className="gap-2">
          <Plus className="h-4 w-4" aria-hidden="true" />
          New Activity
        </Button>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription>Failed to load activities. Please try again.</AlertDescription>
        </Alert>
      )}

      {/* Filters */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Filter className="h-4 w-4" aria-hidden="true" />
            Filters
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-6">
            <div className="relative lg:col-span-2">
              <Search
                className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted-foreground"
                aria-hidden="true"
              />
              <Input
                aria-label="Search activities"
                placeholder="Search activities..."
                value={search}
                onChange={(e) => updateParams({ search: e.target.value })}
                className="pl-10"
              />
            </div>

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => updateParams({ status: e.target.value })}
              className="rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">All Status</option>
              {STATUS_OPTIONS.map((s) => (
                <option key={s} value={s}>
                  {getActivityStatusLabel(s)}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by priority"
              value={priorityFilter}
              onChange={(e) => updateParams({ priority: e.target.value })}
              className="rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">All Priority</option>
              {PRIORITY_OPTIONS.map((p) => (
                <option key={p} value={p}>
                  {getPriorityLabel(p)}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => updateParams({ category: e.target.value })}
              className="rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">All Categories</option>
              {CATEGORY_OPTIONS.map((c) => (
                <option key={c} value={c}>
                  {getCategoryLabel(c)}
                </option>
              ))}
            </select>

            {/* Event filter — the contract supports scoping activities to a
                session (ActivityFilters.event_id); this exposes it. */}
            <select
              aria-label="Filter by event"
              value={eventFilter}
              onChange={(e) => updateParams({ event: e.target.value })}
              disabled={eventsQuery.isPending}
              className="rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">All Events</option>
              {(eventsQuery.data ?? []).map((event) => (
                <option key={event.id} value={event.id}>
                  {event.title}
                </option>
              ))}
            </select>
          </div>

          <div className="mt-4 flex justify-end">
            <Button variant="outline" size="sm" onClick={handleResetFilters}>
              Reset filters
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Loading */}
      {isLoading && (
        <div className="space-y-4">
          {Array.from({ length: 5 }).map((_, i) => (
            <Card key={i} className="animate-pulse">
              <CardContent className="h-24" />
            </Card>
          ))}
        </div>
      )}

      {/* Empty */}
      {!isLoading && (!data?.items || data.items.length === 0) && (
        <Card>
          <CardContent className="py-12 text-center">
            <p className="mb-4 text-muted-foreground">No activities found.</p>
            <p className="mb-6 text-sm text-muted-foreground">
              Try adjusting your filters or create a new activity.
            </p>
            <Button onClick={() => navigate('/admin/activities/new')} className="gap-2">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Create First Activity
            </Button>
          </CardContent>
        </Card>
      )}

      {/* List */}
      {!isLoading && data?.items && data.items.length > 0 && (
        <>
          <div className="space-y-4">
            {data.items.map((activity) => (
              <Card
                key={activity.id}
                role="button"
                tabIndex={0}
                className="cursor-pointer transition-shadow hover:shadow-lg"
                onClick={() => navigate(`/admin/activities/${activity.id}`)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    navigate(`/admin/activities/${activity.id}`)
                  }
                }}
              >
                <CardContent className="p-6">
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <h3 className="text-lg font-semibold">{activity.title}</h3>
                      <div className="mt-3 flex flex-wrap gap-2">
                        <Badge className={getActivityStatusColor(activity.status)}>
                          {getActivityStatusLabel(activity.status)}
                        </Badge>
                        <Badge className={getPriorityColor(activity.priority)}>
                          {getPriorityLabel(activity.priority)}
                        </Badge>
                        <Badge variant="outline">{getCategoryLabel(activity.category)}</Badge>
                        {activity.session_title && (
                          <Badge variant="secondary" className="gap-1">
                            Session: {activity.session_title}
                          </Badge>
                        )}
                      </div>
                      <div className="mt-3 space-y-1 text-sm text-muted-foreground">
                        <p>Created by: {activity.created_by_name}</p>
                        {activity.event_title && <p>Event: {activity.event_title}</p>}
                        {activity.due_date && (
                          <p>Due: {new Date(activity.due_date).toLocaleDateString()}</p>
                        )}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-2xl font-bold">{activity.assignment_count}</div>
                      <p className="text-sm text-muted-foreground">
                        {activity.assignment_count === 1 ? 'assignment' : 'assignments'}
                      </p>
                      {activity.progress_percent !== undefined && (
                        <div className="mt-3">
                          <div className="text-sm font-semibold">
                            {Math.round(activity.progress_percent)}%
                          </div>
                          <div className="mt-1 h-2 w-16 rounded-full bg-muted">
                            <div
                              className="h-full rounded-full bg-primary"
                              style={{ width: `${Math.min(activity.progress_percent || 0, 100)}%` }}
                            />
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
              <p className="text-sm text-muted-foreground">
                Showing {page * PAGE_SIZE + 1} to {Math.min((page + 1) * PAGE_SIZE, data.total)} of{' '}
                {data.total} activities
              </p>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => updateParams({ page: String(page - 1) }, false)}
                  disabled={page === 0}
                >
                  Previous
                </Button>
                <span className="px-2 text-sm text-muted-foreground">
                  Page {page + 1} of {totalPages}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => updateParams({ page: String(page + 1) }, false)}
                  disabled={page >= totalPages - 1}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}

