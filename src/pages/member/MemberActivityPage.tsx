/**
 * Member Activity List Page — Phase 3 Milestone 13 + My Activities Fix
 *
 * Displays activities for the member's currently active session.
 * Supports filtering, searching, and pagination.
 * 
 * Session-aware workflow:
 * 1. Check if member has an active session (GET /attendance/current-session)
 * 2. If active session: fetch activities for that session
 * 3. If no active session: show appropriate message
 * 4. Apply search/filters locally to active session's activities
 */

import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import {
  Search,
  Filter,
  AlertCircle,
  Loader2,
  ChevronLeft,
  ChevronRight,
  ArrowLeft,
  Check,
} from 'lucide-react'
import { useCurrentSession } from '@/hooks/use-attendance'
import { useSessionActivities, useChooseActivity } from '@/hooks/use-activity-management'
import { useMemberAssignments } from '@/hooks/use-member-assignments'
import {
  getActivityStatusColor,
  getPriorityColor,
  getCategoryLabel,
  getPriorityLabel,
  formatActivityDate,
} from '@/lib/activity-utils'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import type { ActivityPriority, ActivityCategory } from '@/types/activity'

const ITEMS_PER_PAGE = 10

export function MemberActivityPage() {
  const navigate = useNavigate()
  
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState<ActivityCategory | ''>('')
  const [priority, setPriority] = useState<ActivityPriority | ''>('')
  const [currentPage, setCurrentPage] = useState(0)

  // Get member's current active session
  const { data: currentSession, isLoading: isLoadingSession } = useCurrentSession()

  // Fetch activities for the active session
  const sessionActivitiesQuery = useSessionActivities(currentSession?.session_id ?? undefined, {
    enabled: !!currentSession?.session_id,
  })

  // Fetch member's assignments to check if already assigned
  const { data: myAssignments } = useMemberAssignments()

  // Choose activity mutation
  const chooseActivityMutation = useChooseActivity()

  // Apply filters locally (all activities are for one session, so no pagination needed)
  const filteredActivities = (sessionActivitiesQuery.data ?? []).filter((activity) => {
    let matches = true

    // Search by title or description
    if (search) {
      const searchLower = search.toLowerCase()
      matches =
        matches &&
        (activity.title.toLowerCase().includes(searchLower) ||
          (activity.description?.toLowerCase().includes(searchLower) ?? false))
    }

    // Filter by category
    if (category) {
      matches = matches && activity.category === category
    }

    // Filter by priority
    if (priority) {
      matches = matches && activity.priority === priority
    }

    return matches
  })

  const total = filteredActivities.length
  const totalPages = total ? Math.ceil(total / ITEMS_PER_PAGE) : 0
  const hasNextPage = currentPage < totalPages - 1
  const hasPrevPage = currentPage > 0

  // Paginate the filtered results
  const paginatedActivities = filteredActivities.slice(
    currentPage * ITEMS_PER_PAGE,
    (currentPage + 1) * ITEMS_PER_PAGE,
  )

  async function handleChooseActivity(activityId: string) {
    try {
      await chooseActivityMutation.mutateAsync(activityId)
      // Mutation hook handles cache invalidation
    } catch (err) {
      // Error is handled by the mutation hook
    }
  }

  // Check if activity is already assigned to current member
  const isAlreadyAssigned = (activityId: string): boolean => {
    if (!myAssignments) return false
    return myAssignments.some((assignment) => assignment.activity_id === activityId)
  }

  // No active session
  if (!isLoadingSession && !currentSession) {
    return (
      <div className="space-y-6">
        <h1 className="text-3xl font-bold">My Activities</h1>
        <Alert>
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            You haven't checked in to an active session yet. Please select a session and check in to view its activities.
          </AlertDescription>
        </Alert>
        <Button onClick={() => navigate('/member/events')}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Go to Sessions
        </Button>
      </div>
    )
  }

  // Loading
  if (isLoadingSession || sessionActivitiesQuery.isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600" />
      </div>
    )
  }

  // Error
  if (sessionActivitiesQuery.error) {
    return (
      <div className="space-y-6">
        <h1 className="text-3xl font-bold">My Activities</h1>
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Failed to load activities. Please try again later.
          </AlertDescription>
        </Alert>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <Link
            to="/member/events"
            className="inline-flex items-center text-sm text-blue-600 hover:underline mb-2"
          >
            <ArrowLeft className="h-4 w-4 mr-1" />
            Back to Sessions
          </Link>
          <h1 className="text-3xl font-bold">My Activities</h1>
          <p className="text-gray-600 mt-1">
            Session: <span className="font-semibold">{currentSession?.session_title}</span>
          </p>
          <p className="text-gray-600 text-sm">
            Choose an activity to participate in this session
          </p>
        </div>
      </div>

      {/* Filters Card */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Filters</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            {/* Search */}
            <div className="md:col-span-2">
              <label className="block text-sm font-medium mb-2">Search</label>
              <div className="relative">
                <Search className="absolute left-3 top-3 h-4 w-4 text-gray-400" />
                <Input
                  placeholder="Search by title or description..."
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value)
                    setCurrentPage(0)
                  }}
                  className="pl-10"
                />
              </div>
            </div>

            {/* Category */}
            <div>
              <label className="block text-sm font-medium mb-2">Category</label>
              <select
                aria-label="Filter by category"
                value={category}
                onChange={(e) => {
                  setCategory((e.target.value as ActivityCategory) || '')
                  setCurrentPage(0)
                }}
                className="flex h-10 w-full items-center rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="">All categories</option>
                <option value="training">Training</option>
                <option value="community_service">Community Service</option>
                <option value="event_support">Event Support</option>
                <option value="administrative">Administrative</option>
                <option value="other">Other</option>
              </select>
            </div>

            {/* Priority */}
            <div>
              <label className="block text-sm font-medium mb-2">Priority</label>
              <select
                aria-label="Filter by priority"
                value={priority}
                onChange={(e) => {
                  setPriority((e.target.value as ActivityPriority) || '')
                  setCurrentPage(0)
                }}
                className="flex h-10 w-full items-center rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="">All priorities</option>
                <option value="LOW">Low</option>
                <option value="MEDIUM">Medium</option>
                <option value="HIGH">High</option>
                <option value="CRITICAL">Critical</option>
              </select>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Activities List */}
      {!paginatedActivities || paginatedActivities.length === 0 ? (
        <Card>
          <CardContent className="pt-6 text-center py-12">
            <Filter className="h-12 w-12 mx-auto text-gray-300 mb-3" />
            <p className="text-gray-600">
              {search || category || priority
                ? 'No activities found matching your criteria'
                : 'No published activities available for this session yet'}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {paginatedActivities.map((activity) => (
            <Card
              key={activity.id}
              className="hover:shadow-lg transition-shadow"
            >
              <CardContent className="pt-6">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0 flex-1">
                    <h3 className="font-semibold text-lg mb-2">
                      {activity.title}
                    </h3>
                    <div className="mb-3 flex flex-wrap gap-2">
                      <Badge className={getCategoryLabel(activity.category)}>
                        {getCategoryLabel(activity.category)}
                      </Badge>
                      <Badge className={getPriorityColor(activity.priority)}>
                        {getPriorityLabel(activity.priority)}
                      </Badge>
                      <Badge className={getActivityStatusColor(activity.status)}>
                        Published
                      </Badge>
                      {activity.session_title && (
                        <Badge variant="secondary" className="gap-1">
                          Session: {activity.session_title}
                        </Badge>
                      )}
                    </div>
                    {activity.description && (
                      <p className="text-gray-600 text-sm mb-2">
                        {activity.description.substring(0, 150)}
                        {activity.description.length > 150 ? '...' : ''}
                      </p>
                    )}
                  </div>
                  <div className="flex flex-col gap-2 sm:items-end">
                    {activity.due_date && (
                      <p className="text-sm font-medium text-gray-700">
                        Due: {formatActivityDate(activity.due_date)}
                      </p>
                    )}
                    {isAlreadyAssigned(activity.id) ? (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled
                        className="gap-2 bg-green-50 text-green-700 border-green-300"
                      >
                        <Check className="h-4 w-4" />
                        Already Assigned
                      </Button>
                    ) : (
                      <Button
                        onClick={() => handleChooseActivity(activity.id)}
                        disabled={chooseActivityMutation.isPending}
                        loading={chooseActivityMutation.isPending}
                        size="sm"
                      >
                        Choose Activity
                      </Button>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex justify-between items-center">
          <p className="text-sm text-gray-600">
            Page {currentPage + 1} of {totalPages} ({total || 0} total)
          </p>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setCurrentPage(Math.max(0, currentPage - 1))}
              disabled={!hasPrevPage}
            >
              <ChevronLeft className="h-4 w-4 mr-1" />
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setCurrentPage(currentPage + 1)}
              disabled={!hasNextPage}
            >
              Next
              <ChevronRight className="h-4 w-4 ml-1" />
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}

