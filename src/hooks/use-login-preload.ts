/**
 * Login-Time Preload Hook — Offline Data Initialization
 *
 * On successful member login, preloads and persists:
 * 1. The member's eligible session to cached_sessions
 * 2. The member's assigned activities to cached_member_activities
 *
 * This ensures data is available offline without requiring the member to visit My Activities or Check-In first.
 */

import { useEffect } from 'react'
import { useAuth } from './use-auth'
import { useEvents } from './use-events'
import { useMemberActivities } from './use-member-activities'
import { logger } from '@/lib/logger'

/**
 * Preload critical member data after successful login while online.
 *
 * This hook is called from MemberDashboardPage (the post-login entry point for members).
 *
 * Side effects:
 * - Calls useEvents() to fetch and cache the member's eligible session
 * - Calls useMemberActivities() to fetch and cache assigned activities
 * - Data is persisted to IndexedDB via existing cache functions
 *
 * No UI rendering; purely data loading and caching.
 */
export function useLoginPreload(): void {
  const { isAuthenticated } = useAuth()

  // Fetch events (which caches the member's single eligible session)
  const eventsQuery = useEvents()

  // Fetch member activities (which caches assigned activities)
  const activitiesQuery = useMemberActivities()

  useEffect(() => {
    if (!isAuthenticated) {
      return
    }

    // Log preload status
    if (eventsQuery.isSuccess && activitiesQuery.isSuccess) {
      logger.info('[useLoginPreload] Member data preload complete')
      logger.info(
        `[useLoginPreload] Sessions available: ${eventsQuery.data?.length ?? 0}, Activities available: ${activitiesQuery.data?.length ?? 0}`,
      )
    } else if (eventsQuery.isError || activitiesQuery.isError) {
      logger.warn('[useLoginPreload] Preload encountered errors (offline data may not be available)')
      if (eventsQuery.isError) {
        logger.warn(`[useLoginPreload] Events fetch failed:`, eventsQuery.error)
      }
      if (activitiesQuery.isError) {
        logger.warn(`[useLoginPreload] Activities fetch failed:`, activitiesQuery.error)
      }
    }
  }, [isAuthenticated, eventsQuery.isSuccess, activitiesQuery.isSuccess, eventsQuery.isError, activitiesQuery.isError, eventsQuery.error, activitiesQuery.error])
}
