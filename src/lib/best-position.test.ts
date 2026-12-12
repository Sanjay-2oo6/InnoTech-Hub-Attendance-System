import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getBestPosition } from './best-position'

const reading = (accuracy: number) =>
  ({ coords: { latitude: 17.5, longitude: 78.4, accuracy }, timestamp: 0 }) as GeolocationPosition
const failure = (code: number) =>
  ({ code, message: '', PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 }) as GeolocationPositionError

let report: PositionCallback
let fail: PositionErrorCallback
const clearWatch = vi.fn()

beforeEach(() => {
  vi.useFakeTimers()
  clearWatch.mockClear()
  vi.stubGlobal('navigator', {
    geolocation: {
      clearWatch,
      watchPosition: (ok: PositionCallback, bad: PositionErrorCallback) => {
        report = ok
        fail = bad
        return 7
      },
    },
  })
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('getBestPosition', () => {
  it('keeps the most accurate reading, not the first or the last', async () => {
    const result = getBestPosition({ sampleMs: 8000 })
    report(reading(120))
    report(reading(25))
    report(reading(60))
    vi.advanceTimersByTime(8000)
    expect((await result).coords.accuracy).toBe(25)
    expect(clearWatch).toHaveBeenCalledWith(7)
  })

  it('stops early once a reading is good enough', async () => {
    const result = getBestPosition({ goodEnoughMeters: 10 })
    report(reading(8))
    expect((await result).coords.accuracy).toBe(8)
  })

  it('waits for a slow first reading after the sampling time', async () => {
    const result = getBestPosition({ sampleMs: 1000 })
    vi.advanceTimersByTime(5000)
    report(reading(90))
    expect((await result).coords.accuracy).toBe(90)
  })

  it('uses the reading it has when a later one fails', async () => {
    const result = getBestPosition()
    report(reading(40))
    fail(failure(3))
    expect((await result).coords.accuracy).toBe(40)
  })

  it('reports a refused permission', async () => {
    const result = getBestPosition()
    fail(failure(1))
    await expect(result).rejects.toMatchObject({ code: 1 })
  })
})
