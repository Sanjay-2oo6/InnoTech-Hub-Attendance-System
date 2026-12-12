import { useState, useCallback, useRef } from 'react'
import { getBestPosition } from '@/lib/best-position'

export interface GeolocationState {
  latitude: number | null
  longitude: number | null
  accuracy: number | null
  error: string | null
  loading: boolean
  timestamp: string | null
}

interface GeolocationOptions {
  enableHighAccuracy?: boolean
  timeout?: number
  maximumAge?: number
  /** Minimum accuracy (meters) required to accept a position. Default: 100 */
  minAccuracy?: number
  /** Minimum distance (meters) from previous position to trigger update. Default: 5 */
  distanceThreshold?: number
}

/**
 * Calculate distance between two coordinates using Haversine formula (meters).
 */
function calculateDistance(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number,
): number {
  const R = 6371e3 // Earth radius in meters
  const φ1 = (lat1 * Math.PI) / 180
  const φ2 = (lat2 * Math.PI) / 180
  const Δφ = ((lat2 - lat1) * Math.PI) / 180
  const Δλ = ((lon2 - lon1) * Math.PI) / 180

  const a =
    Math.sin(Δφ / 2) * Math.sin(Δφ / 2) +
    Math.cos(φ1) * Math.cos(φ2) * Math.sin(Δλ / 2) * Math.sin(Δλ / 2)
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))

  return R * c
}

/**
 * Custom hook for capturing device geolocation.
 * Handles permission requests, errors, and provides real-time location updates.
 * Implements filtering to reduce GPS noise and unnecessary updates.
 */
export function useGeolocation(options: GeolocationOptions = {}) {
  const {
    enableHighAccuracy = true,
    timeout = 10000,
    maximumAge = 0,
    minAccuracy = 100,
    distanceThreshold = 5,
  } = options

  const [state, setState] = useState<GeolocationState>({
    latitude: null,
    longitude: null,
    accuracy: null,
    error: null,
    loading: false,
    timestamp: null,
  })

  const watchIdRef = useRef<number | null>(null)
  const lastAcceptedPosition = useRef<{ lat: number; lng: number } | null>(null)
  const bestAccuracyRef = useRef<number | null>(null)
  const improvementWatchIdRef = useRef<number | null>(null)

  // Single location capture: the best of a few seconds of readings
  const captureLocation = useCallback(
    (): Promise<GeolocationState> => {
      return new Promise((resolve) => {
        setState((prev) => ({ ...prev, loading: true, error: null }))

        if (!navigator.geolocation) {
          const error = 'Geolocation is not supported by your browser.'
          setState({
            latitude: null,
            longitude: null,
            accuracy: null,
            error,
            loading: false,
            timestamp: null,
          })
          resolve({
            latitude: null,
            longitude: null,
            accuracy: null,
            error,
            loading: false,
            timestamp: null,
          })
          return
        }

        getBestPosition({ timeoutMs: timeout }).then(
          (position) => {
            const { latitude, longitude, accuracy } = position.coords
            const timestamp = new Date(position.timestamp).toISOString()

            const newState: GeolocationState = {
              latitude,
              longitude,
              accuracy,
              error: null,
              loading: false,
              timestamp,
            }

            setState(newState)
            lastAcceptedPosition.current = { lat: latitude, lng: longitude }
            resolve(newState)
          },
          (error: GeolocationPositionError) => {
            let errorMessage = 'Unable to get your location.'

            switch (error.code) {
              case error.PERMISSION_DENIED:
                errorMessage = 'Location permission denied. Please enable location access in your settings.'
                break
              case error.POSITION_UNAVAILABLE:
                errorMessage = 'Location information is unavailable.'
                break
              case error.TIMEOUT:
                errorMessage = 'The request to get your location timed out.'
                break
            }

            const newState: GeolocationState = {
              latitude: null,
              longitude: null,
              accuracy: null,
              error: errorMessage,
              loading: false,
              timestamp: null,
            }

            setState(newState)
            resolve(newState)
          },
        )
      })
    },
    [timeout],
  )

  // Watch location (real-time updates with filtering)
  const startWatching = useCallback(() => {
    if (!navigator.geolocation) {
      setState({
        latitude: null,
        longitude: null,
        accuracy: null,
        error: 'Geolocation is not supported.',
        loading: false,
        timestamp: null,
      })
      return
    }

    setState((prev) => ({ ...prev, loading: true, error: null }))

    watchIdRef.current = navigator.geolocation.watchPosition(
      (position) => {
        const { latitude, longitude, accuracy } = position.coords
        const timestamp = new Date(position.timestamp).toISOString()

        // Filter by accuracy - reject low-quality readings
        if (accuracy > minAccuracy) {
          // Don't update state, but don't show error either - just wait for better reading
          return
        }

        // Filter by distance - only update if moved significantly
        if (lastAcceptedPosition.current) {
          const distance = calculateDistance(
            lastAcceptedPosition.current.lat,
            lastAcceptedPosition.current.lng,
            latitude,
            longitude,
          )

          // If haven't moved enough, don't update (prevents fluttering)
          if (distance < distanceThreshold) {
            return
          }
        }

        // Accept this position
        lastAcceptedPosition.current = { lat: latitude, lng: longitude }

        setState({
          latitude,
          longitude,
          accuracy,
          error: null,
          loading: false,
          timestamp,
        })
      },
      (error) => {
        let errorMessage = 'Unable to get your location.'

        switch (error.code) {
          case error.PERMISSION_DENIED:
            errorMessage = 'Location permission denied.'
            break
          case error.POSITION_UNAVAILABLE:
            errorMessage = 'Location information is unavailable.'
            break
          case error.TIMEOUT:
            errorMessage = 'Location request timed out.'
            break
        }

        setState({
          latitude: null,
          longitude: null,
          accuracy: null,
          error: errorMessage,
          loading: false,
          timestamp: null,
        })
      },
      {
        enableHighAccuracy,
        timeout,
        maximumAge,
      },
    )
  }, [enableHighAccuracy, timeout, maximumAge, minAccuracy, distanceThreshold])

  // Stop watching location
  const stopWatching = useCallback(() => {
    if (watchIdRef.current !== null) {
      navigator.geolocation.clearWatch(watchIdRef.current)
      watchIdRef.current = null
      lastAcceptedPosition.current = null
    }
  }, [])


  // Continuous location improvement (accepts any reading, keeps best accuracy)
  const startImprovement = useCallback(() => {
    if (!navigator.geolocation) {
      return
    }

    console.log('[GEO] startImprovement: Initializing continuous location improvement')
    
    // Reset best accuracy for this improvement session
    bestAccuracyRef.current = null

    improvementWatchIdRef.current = navigator.geolocation.watchPosition(
      (position) => {
        const { latitude, longitude, accuracy } = position.coords
        const timestamp = new Date(position.timestamp).toISOString()

        console.log(
          `[GEO] improvement reading: accuracy=${accuracy.toFixed(1)}m, ` +
          `bestSoFar=${bestAccuracyRef.current !== null ? bestAccuracyRef.current.toFixed(1) : 'none'}m, ` +
          `lat=${latitude.toFixed(6)}, lng=${longitude.toFixed(6)}, ts=${timestamp}`,
        )

        // Accept first reading, or keep only if accuracy is better
        if (bestAccuracyRef.current !== null && accuracy >= bestAccuracyRef.current) {
          console.log(
            `[GEO] improvement: skipping (accuracy ${accuracy.toFixed(1)}m ` +
            `>= best ${bestAccuracyRef.current.toFixed(1)}m)`,
          )
          return
        }

        // Update to better reading
        bestAccuracyRef.current = accuracy
        console.log(
          `[GEO] improvement: updated best accuracy to ${accuracy.toFixed(1)}m ` +
          `at ${timestamp}`,
        )

        setState({
          latitude,
          longitude,
          accuracy,
          error: null,
          loading: false,
          timestamp,
        })
      },
      (error) => {
        console.error('[GEO] improvement watchPosition error:', error)
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0,
      },
    )
  }, [])

  // Stop continuous location improvement
  const stopImprovement = useCallback(() => {
    if (improvementWatchIdRef.current !== null) {
      console.log('[GEO] stopImprovement: Stopping continuous improvement')
      navigator.geolocation.clearWatch(improvementWatchIdRef.current)
      improvementWatchIdRef.current = null
      bestAccuracyRef.current = null
    }
  }, [])

  return {
    ...state,
    captureLocation,
    startWatching,
    stopWatching,
    startImprovement,
    stopImprovement,
  }
}