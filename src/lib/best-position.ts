export interface BestPositionOptions {
  /** Stop as soon as a reading is at least this accurate (metres). */
  goodEnoughMeters?: number
  /** Keep looking for a better reading for this long. */
  sampleMs?: number
  /** Give up if there has been no reading at all by then. */
  timeoutMs?: number
}

/**
 * Samples the device's location and resolves with the most accurate reading.
 * The first reading is usually a rough network estimate; a GPS chip needs a
 * few seconds to settle. Rejects with the browser's GeolocationPositionError.
 */
export function getBestPosition({
  goodEnoughMeters = 10,
  sampleMs = 8_000,
  timeoutMs = 20_000,
}: BestPositionOptions = {}): Promise<GeolocationPosition> {
  return new Promise((resolve, reject) => {
    let best: GeolocationPosition | null = null
    let sampled = false
    let done = false
    let watchId: number | undefined = undefined

    function finish(settle: () => void) {
      if (done) return
      done = true
      clearTimeout(sampleTimer)
      if (watchId !== undefined) navigator.geolocation.clearWatch(watchId)
      settle()
    }

    const sampleTimer = setTimeout(() => {
      sampled = true
      const reading = best
      if (reading) finish(() => resolve(reading))
    }, sampleMs)

    watchId = navigator.geolocation.watchPosition(
      (position) => {
        if (!best || position.coords.accuracy < best.coords.accuracy) best = position
        const reading = best
        if (sampled || reading.coords.accuracy <= goodEnoughMeters) finish(() => resolve(reading))
      },
      (error) => {
        // A later failure does not spoil a reading we already have.
        const reading = best
        if (reading && error.code !== error.PERMISSION_DENIED) finish(() => resolve(reading))
        else finish(() => reject(error))
      },
      { enableHighAccuracy: true, timeout: timeoutMs, maximumAge: 0 },
    )
    // A browser may answer before it has handed over the id.
    if (done) navigator.geolocation.clearWatch(watchId)
  })
}
