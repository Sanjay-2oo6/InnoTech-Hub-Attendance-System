import { useCallback, useEffect, useRef, useState } from 'react'
import { monitoringService } from '@/services/monitoring-service'
import { getBestPosition } from '@/lib/best-position'
import { logger } from '@/lib/logger'
import { isApiError } from '@/lib/api'

/**
 * Periodic GPS heartbeat for an active attendance record.
 *
 * This is the data source the whole presence-monitoring feature depends on.
 * `POST /presence/location` existed in the service but nothing in the UI ever
 * called it, so the admin dashboard had nothing to show beyond the check-in
 * itself — every "currently present" figure was derived from a single event.
 *
 * Design notes:
 *  • One short sample per interval, via `getBestPosition` rather than a permanent
 *    `watchPosition`. Continuous watching drains a phone battery over a
 *    multi-hour session for readings nobody consumes between beats, and the
 *    privacy notice tells the volunteer their location is sampled, not tracked.
 *  • Failures are non-fatal and never surface as a blocking error: a missed
 *    beat is normal in the field, and the backend decides what a gap means.
 *  • Stops on unmount, when paused, and when the session ends.
 */

export interface UsePresenceHeartbeatOptions {
  /** Attendance record created by check-in. Heartbeats are scoped to it. */
  attendanceId: string | null
  /** Seconds between readings. Comes from the session's gps_update_interval. */
  intervalSeconds?: number
  /** Set false to stop reporting (e.g. after checkout, or off-screen). */
  enabled?: boolean
}

export interface PresenceHeartbeatState {
  /** Beats accepted by the backend this session. */
  sentCount: number
  /** Consecutive failures — non-zero means updates are not getting through. */
  failureCount: number
  lastSentAt: Date | null
  lastError: string | null
  isSending: boolean
  /** Force a beat now (e.g. a "report my location" button). */
  sendNow: () => void
}

const DEFAULT_INTERVAL_SECONDS = 60
const GEOLOCATION_TIMEOUT_MS = 20_000

export function usePresenceHeartbeat({
  attendanceId,
  intervalSeconds = DEFAULT_INTERVAL_SECONDS,
  enabled = true,
}: UsePresenceHeartbeatOptions): PresenceHeartbeatState {
  const [sentCount, setSentCount] = useState(0)
  const [failureCount, setFailureCount] = useState(0)
  const [lastSentAt, setLastSentAt] = useState<Date | null>(null)
  const [lastError, setLastError] = useState<string | null>(null)
  const [isSending, setIsSending] = useState(false)

  // Guards against overlapping beats when a reading is slow: a phone with poor
  // signal can take longer than the interval to produce a fix.
  const inFlightRef = useRef(false)
  const activeRef = useRef(true)

  // Store sendBeat in a ref to avoid effect re-runs when it changes
  const sendBeatRef = useRef<(() => Promise<void>) | null>(null)

  const sendBeat = useCallback(async () => {
    if (!attendanceId || inFlightRef.current) return
    if (!navigator.geolocation) {
      setLastError('This device cannot report location.')
      return
    }

    inFlightRef.current = true
    setIsSending(true)

    try {
      // Sample briefly: a longer search every interval would drain the battery.
      const position = await getBestPosition({
        goodEnoughMeters: 20,
        sampleMs: 4_000,
        timeoutMs: GEOLOCATION_TIMEOUT_MS,
      })

      if (!activeRef.current) return

      await monitoringService.submitLocationUpdate(attendanceId, {
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
        accuracy: position.coords.accuracy,
        // The contract's two providers; the browser does not tell us which was
        // used, and high accuracy implies a GNSS fix closely enough.
        provider: position.coords.accuracy <= 50 ? 'gps' : 'network',
        captured_at: new Date(position.timestamp).toISOString(),
      })

      if (!activeRef.current) return
      setSentCount((n) => n + 1)
      setFailureCount(0)
      setLastSentAt(new Date())
      setLastError(null)
    } catch (error) {
      if (!activeRef.current) return
      setFailureCount((n) => n + 1)

      const message = isApiError(error)
        ? error.message
        : error instanceof GeolocationPositionError
          ? 'Could not read your location.'
          : 'Could not send your location.'
      setLastError(message)

      // Logged, not surfaced as a blocking error: a missed beat is expected in
      // the field and the backend decides what a gap means.
      logger.warn('Presence heartbeat failed:', message)
    } finally {
      inFlightRef.current = false
      if (activeRef.current) setIsSending(false)
    }
  }, [attendanceId])

  // Update the ref whenever sendBeat changes
  useEffect(() => {
    sendBeatRef.current = sendBeat
  }, [sendBeat])

  useEffect(() => {
    activeRef.current = true
    if (!enabled || !attendanceId) return

    // Beat immediately so the dashboard reflects the participant without
    // waiting a full interval for the first reading.
    void sendBeat()

    // Use a stable callback that calls through the ref
    const timer = setInterval(() => {
      if (sendBeatRef.current) {
        void sendBeatRef.current()
      }
    }, Math.max(15, intervalSeconds) * 1000)

    return () => {
      activeRef.current = false
      clearInterval(timer)
    }
  }, [enabled, attendanceId, intervalSeconds, sendBeat])

  return {
    sentCount,
    failureCount,
    lastSentAt,
    lastError,
    isSending,
    sendNow: () => void sendBeat(),
  }
}
