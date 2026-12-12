import { AxiosError, type AxiosResponse } from 'axios'
import { describe, expect, it } from 'vitest'
import { normalizeApiError } from './api'

function backendError(status: number, data: unknown) {
  return new AxiosError('failed', undefined, undefined, undefined, { status, data } as AxiosResponse)
}

describe('normalizeApiError with FastAPI bodies', () => {
  it('reads code and message from an HTTPException detail', () => {
    const detail = { code: 'OUTSIDE_BOUNDARY', message: 'You are outside the event boundary' }
    expect(normalizeApiError(backendError(422, { detail }))).toMatchObject({ ...detail, status: 422 })
  })

  it('reports request validation errors', () => {
    const body = { detail: [{ msg: 'String should have at least 8 characters' }] }
    expect(normalizeApiError(backendError(422, body))).toMatchObject({
      code: 'VALIDATION_ERROR',
      message: 'String should have at least 8 characters',
    })
  })

  it('keeps treating a plain-text 403 as forbidden', () => {
    const error = normalizeApiError(backendError(403, { detail: 'Admin privileges required' }))
    expect(error.code).toBe('FORBIDDEN')
  })
})
