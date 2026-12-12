import axios, {
  AxiosError,
  type AxiosInstance,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from 'axios'
import { env } from '@/lib/env'
import { tokenStorage, isTokenReadable } from '@/utils/storage'
import { logger } from '@/lib/logger'
import {
  DEFAULT_RETRY_POLICY,
  computeBackoffMs,
  delay,
  parseRetryAfterMs,
  shouldRetry,
  type RetryPolicy,
} from '@/lib/http/retry'
import type { ApiError } from '@/types/api'

/**
 * Single shared HTTP client for the whole app (rules_frontend.md §5).
 * Responsibilities: base URL, auth injection, timeout, bounded retry,
 * 401 handling, and error normalization. UI components must never call
 * axios/fetch directly — they go through services → this client.
 */

/** Per-request retry override, e.g. `api.get(url, { retry: { maxRetries: 0 } })`. */
export interface RetryOverride {
  maxRetries?: number
  baseDelayMs?: number
  maxDelayMs?: number
  methods?: string[]
}

declare module 'axios' {
  export interface AxiosRequestConfig {
    /** Opt out of, or tune, retry for a single request. */
    retry?: RetryOverride | false
    /** Internal: how many retries this request has already consumed. */
    _retryAttempt?: number
  }
}

export const api: AxiosInstance = axios.create({
  baseURL: env.apiBaseUrl,
  headers: { 'Content-Type': 'application/json' },
  // A request without a timeout can hang forever on a black-holed connection,
  // pinning a loading spinner with no path to recovery.
  timeout: env.apiTimeoutMs,
  // Under cookie auth the browser must attach the httpOnly credential itself.
  withCredentials: env.authTokenStrategy === 'cookie',
})

/* ------------------------------------------------------------------ */
/* Request interceptor: attach the JWT when the strategy exposes one.  */
/* ------------------------------------------------------------------ */
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  // Under cookie auth there is no readable token — the browser attaches the
  // cookie. Setting an empty Authorization header would be misleading noise.
  if (isTokenReadable()) {
    const token = tokenStorage.get()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
  }
  return config
})

/* ------------------------------------------------------------------ */
/* 401 handling. The AuthContext registers a handler so the app can    */
/* reset auth state / redirect without this module importing React.    */
/* ------------------------------------------------------------------ */
let onUnauthorized: (() => void) | null = null

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler
}

function resolveRetryPolicy(config: AxiosRequestConfig | undefined): RetryPolicy | null {
  if (!config) return null
  if (config.retry === false) return null

  const override = config.retry
  if (!override) return DEFAULT_RETRY_POLICY

  return {
    maxRetries: override.maxRetries ?? DEFAULT_RETRY_POLICY.maxRetries,
    baseDelayMs: override.baseDelayMs ?? DEFAULT_RETRY_POLICY.baseDelayMs,
    maxDelayMs: override.maxDelayMs ?? DEFAULT_RETRY_POLICY.maxDelayMs,
    methods: override.methods
      ? new Set(override.methods.map((m) => m.toLowerCase()))
      : DEFAULT_RETRY_POLICY.methods,
  }
}

/* ------------------------------------------------------------------ */
/* Response interceptor: retry transient failures, then normalize.     */
/* ------------------------------------------------------------------ */
api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    if (axios.isAxiosError(error)) {
      const config = error.config
      const policy = resolveRetryPolicy(config)
      const canceled = axios.isCancel(error) || error.code === 'ERR_CANCELED'

      if (config && policy && !canceled) {
        const attempt = config._retryAttempt ?? 0
        const status = error.response?.status

        if (shouldRetry({ method: config.method, status, attempt, policy })) {
          const retryAfter = parseRetryAfterMs(
            error.response?.headers?.['retry-after'] as string | undefined,
          )
          const waitMs = retryAfter ?? computeBackoffMs(attempt, policy)

          config._retryAttempt = attempt + 1
          logger.warn(
            `Retrying ${config.method?.toUpperCase()} ${config.url} ` +
              `(attempt ${attempt + 1}/${policy.maxRetries}) after ${waitMs}ms`,
          )

          try {
            await delay(waitMs, config.signal as AbortSignal | undefined)
          } catch {
            // The caller aborted while we were waiting — stop retrying.
            return Promise.reject(normalizeApiError(error))
          }
          return api.request(config)
        }
      }
    }

    const normalized = normalizeApiError(error)
    if (normalized.status === 401) {
      tokenStorage.clear()
      onUnauthorized?.()
    }
    return Promise.reject(normalized)
  },
)

interface BackendErrorShape {
  error?: { code?: string; message?: string; details?: unknown }
  success?: boolean
  message?: string
  errors?: Array<{ code?: string; details?: unknown }>
  /** FastAPI: HTTPException detail, or a list of request validation errors. */
  detail?: string | { code?: string; message?: string } | Array<{ msg?: string }>
}

/**
 * Flatten any backend/network error into the shared ApiError shape.
 * Handles the documented envelopes, plus FastAPI's own:
 *   1. { error: { code, message, details } }
 *   2. { success: false, message, errors: [{ code, details }] }
 *   3. { detail: { code, message } } (HTTPException) or a list of validation errors
 */
export function normalizeApiError(error: unknown): ApiError {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? 0
    const data = error.response?.data as BackendErrorShape | undefined

    // Deliberate cancellation — distinct from a failure so the UI can stay quiet.
    if (axios.isCancel(error) || error.code === 'ERR_CANCELED') {
      return {
        code: 'REQUEST_CANCELLED',
        message: 'The request was cancelled.',
        status: 0,
      }
    }

    // Timeout — actionable and distinct from a generic network failure.
    if (error.code === AxiosError.ECONNABORTED || error.code === AxiosError.ETIMEDOUT) {
      return {
        code: 'TIMEOUT',
        message: 'The server took too long to respond. Please try again.',
        status: 0,
      }
    }

    // Envelope 1
    if (data?.error && (data.error.code || data.error.message)) {
      return {
        code: data.error.code ?? 'UNKNOWN_ERROR',
        message: data.error.message ?? 'Something went wrong.',
        status,
        details: data.error.details,
      }
    }

    // Envelope 2
    if (data?.errors?.length) {
      return {
        code: data.errors[0]?.code ?? 'UNKNOWN_ERROR',
        message: data.message ?? 'Something went wrong.',
        status,
        details: data.errors[0]?.details,
      }
    }

    // Envelope 3 — what the backend's HTTPExceptions actually produce
    const detail = data?.detail
    if (Array.isArray(detail)) {
      return {
        code: 'VALIDATION_ERROR',
        message: detail[0]?.msg ?? 'Please check the details you entered.',
        status,
        details: detail,
      }
    }
    if (typeof detail === 'object' && detail !== null && (detail.code || detail.message)) {
      return {
        code: detail.code ?? 'UNKNOWN_ERROR',
        message: detail.message ?? 'Something went wrong.',
        status,
        details: detail,
      }
    }

    // Plain { message }
    if (data?.message) {
      return { code: 'ERROR', message: data.message, status }
    }

    // Authorization failure with no body. Distinct from 401: the session is
    // valid, the account simply may not do this. Callers must not treat it as
    // an expired session and sign the user out.
    if (status === 403) {
      return {
        code: 'FORBIDDEN',
        message: 'You do not have permission to perform this action.',
        status,
      }
    }

    // No response = network / CORS / server down
    if (status === 0) {
      return {
        code: 'NETWORK_ERROR',
        message: 'Unable to reach the server. Check your connection and try again.',
        status,
      }
    }

    return { code: 'HTTP_ERROR', message: `Request failed (${status}).`, status }
  }

  return { code: 'UNKNOWN_ERROR', message: 'An unexpected error occurred.', status: 0 }
}

/** Type guard for the normalized error (useful in catch blocks / UI). */
export function isApiError(value: unknown): value is ApiError {
  return (
    typeof value === 'object' &&
    value !== null &&
    'code' in value &&
    'message' in value &&
    'status' in value
  )
}

/** True when the failure was a deliberate cancellation, not a real error. */
export function isCancellation(value: unknown): boolean {
  return isApiError(value) && value.code === 'REQUEST_CANCELLED'
}
