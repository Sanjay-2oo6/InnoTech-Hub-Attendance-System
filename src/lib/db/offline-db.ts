/**
 * Offline Database — Milestone 15 Phase 5 + Issue #2 & #8 Fixes + Phase 4 Operations
 *
 * IndexedDB utilities for storing pending evidence and offline operations locally.
 * Handles:
 * - Pending evidence file storage (including Blob data)
 * - Pending operations (CHECK_IN, ACTIVITY_PROGRESS) for offline synchronization
 * - Query and retrieval
 * - Data clearing after sync
 *
 * Issue #2 Fix: Now stores actual Blob data, not just metadata.
 * Issue #8 Fix: Proper transaction and connection handling to prevent leaks and errors.
 * Phase 4: Offline operations queueing per POST /sync contract.
 */

import type { Evidence, PendingEvidenceRecord } from '@/types/evidence'
import type { QueuedOperation } from '@/types/sync'
import type { Event, EventDetail } from "@/types/event"
import type { Activity, MemberAssignmentListItem } from "@/types/activity"
import { logger } from '@/lib/logger'

const DB_NAME = 'ith-volunteering-offline'
const DB_VERSION = 4 // v4: added read-side caching stores for sessions, activities, and member assignments // v3: added PENDING_OPERATIONS_STORE for Phase 4
const PENDING_EVIDENCE_STORE = 'pending_evidence'
const PENDING_UPDATES_STORE = 'pending_updates'
const PENDING_OPERATIONS_STORE = 'pending_operations' // Phase 4: offline sync queue
const CACHED_SESSIONS_STORE = 'cached_sessions' // Stage 1: read-side cache for sessions
const CACHED_ACTIVITIES_STORE = 'cached_activities' // Stage 1: read-side cache for activities
const CACHED_MEMBER_ACTIVITIES_STORE = 'cached_member_activities' // Stage 1: read-side cache for member assignments

// Issue #8 Fix: Reuse single connection instance
let dbInstance: IDBDatabase | null = null
let dbPromise: Promise<IDBDatabase> | null = null

/**
 * Initialize IndexedDB and create object stores (Issue #8 Fix).
 * Reuses existing connection to prevent connection leaks.
 */
async function initializeDB(): Promise<IDBDatabase> {
  // Return existing connection if available
  if (dbInstance && !dbInstance.objectStoreNames.length) {
    // Connection was closed, reset
    dbInstance = null
    dbPromise = null
  }

  if (dbInstance) {
    return dbInstance
  }

  // Return in-progress connection promise if available
  if (dbPromise) {
    return dbPromise
  }

  // Create new connection
  dbPromise = new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION)

    request.onerror = () => {
      dbPromise = null
      reject(new Error('Failed to open IndexedDB'))
    }

    request.onsuccess = () => {
      dbInstance = request.result

      // Handle unexpected close events
      dbInstance.onclose = () => {
        logger.warn('IndexedDB connection closed unexpectedly')
        dbInstance = null
        dbPromise = null
      }

      // Handle version change (another tab upgraded schema)
      dbInstance.onversionchange = () => {
        logger.warn('IndexedDB version changed, closing connection')
        dbInstance?.close()
        dbInstance = null
        dbPromise = null
      }

      resolve(dbInstance)
    }

    request.onupgradeneeded = (event) => {
      const db = (event.target as IDBOpenDBRequest).result
      const oldVersion = event.oldVersion

      // v1→v2: drop old activity_id-indexed stores and recreate with assignment_id
      if (oldVersion < 2) {
        if (db.objectStoreNames.contains(PENDING_EVIDENCE_STORE)) {
          db.deleteObjectStore(PENDING_EVIDENCE_STORE)
        }
        if (db.objectStoreNames.contains(PENDING_UPDATES_STORE)) {
          db.deleteObjectStore(PENDING_UPDATES_STORE)
        }
      }

      // v2→v3: add pending operations store for Phase 4 offline sync
      if (oldVersion < 3) {
        // No migration needed for existing stores
      }

      // Create pending evidence store (assignment-scoped)
      if (!db.objectStoreNames.contains(PENDING_EVIDENCE_STORE)) {
        const store = db.createObjectStore(PENDING_EVIDENCE_STORE, { keyPath: 'local_id' })
        store.createIndex('assignment_id', 'assignment_id', { unique: false })
        store.createIndex('created_at', 'created_at', { unique: false })
      }

      // Create pending updates store
      if (!db.objectStoreNames.contains(PENDING_UPDATES_STORE)) {
        const store = db.createObjectStore(PENDING_UPDATES_STORE, { keyPath: 'local_id' })
        store.createIndex('assignment_id', 'assignment_id', { unique: false })
        store.createIndex('status', 'status', { unique: false })
      }

      // Create cached sessions store (Stage 1: read-side cache)
      if (!db.objectStoreNames.contains(CACHED_SESSIONS_STORE)) {
        const store = db.createObjectStore(CACHED_SESSIONS_STORE, { keyPath: 'id' })
        store.createIndex('status', 'status', { unique: false })
        store.createIndex('created_at', 'created_at', { unique: false })
      }

      // Create cached activities store (Stage 1: read-side cache)
      if (!db.objectStoreNames.contains(CACHED_ACTIVITIES_STORE)) {
        const store = db.createObjectStore(CACHED_ACTIVITIES_STORE, { keyPath: 'id' })
        store.createIndex('session_id', 'session_id', { unique: false })
        store.createIndex('status', 'status', { unique: false })
        store.createIndex('created_at', 'created_at', { unique: false })
      }

      // Create cached member activities store (Stage 1: read-side cache)
      if (!db.objectStoreNames.contains(CACHED_MEMBER_ACTIVITIES_STORE)) {
        const store = db.createObjectStore(CACHED_MEMBER_ACTIVITIES_STORE, { keyPath: 'assignment_id' })
        store.createIndex('status', 'status', { unique: false })
        store.createIndex('created_at', 'created_at', { unique: false })
      }

      // Create pending operations store (Phase 4: offline sync queue)
      if (!db.objectStoreNames.contains(PENDING_OPERATIONS_STORE)) {
        const store = db.createObjectStore(PENDING_OPERATIONS_STORE, { keyPath: 'operationId' })
        store.createIndex('operationType', 'operationType', { unique: false })
        store.createIndex('createdAt', 'createdAt', { unique: false })
        store.createIndex('status', 'status', { unique: false })
      }

      // Create cached sessions store (Stage 1: read-side cache)
      if (!db.objectStoreNames.contains(CACHED_SESSIONS_STORE)) {
        const store = db.createObjectStore(CACHED_SESSIONS_STORE, { keyPath: 'id' })
        store.createIndex('status', 'status', { unique: false })
        store.createIndex('created_at', 'created_at', { unique: false })
      }

      // Create cached activities store (Stage 1: read-side cache)
      if (!db.objectStoreNames.contains(CACHED_ACTIVITIES_STORE)) {
        const store = db.createObjectStore(CACHED_ACTIVITIES_STORE, { keyPath: 'id' })
        store.createIndex('session_id', 'session_id', { unique: false })
        store.createIndex('status', 'status', { unique: false })
        store.createIndex('created_at', 'created_at', { unique: false })
      }

      // Create cached member activities store (Stage 1: read-side cache)
      if (!db.objectStoreNames.contains(CACHED_MEMBER_ACTIVITIES_STORE)) {
        const store = db.createObjectStore(CACHED_MEMBER_ACTIVITIES_STORE, { keyPath: 'assignment_id' })
        store.createIndex('status', 'status', { unique: false })
        store.createIndex('created_at', 'created_at', { unique: false })
      }
    }
  })

  return dbPromise
}

/**
 * Close the database connection (for cleanup/testing).
 * Issue #8 Fix: Explicit connection management.
 */
export async function closeDB(): Promise<void> {
  if (dbInstance) {
    dbInstance.close()
    dbInstance = null
    dbPromise = null
  }
}

/**
 * Store pending evidence to IndexedDB.
 * @deprecated Use storePendingEvidenceWithBlob instead (Issue #2 fix)
 */
export async function storePendingEvidence(evidence: Evidence[]): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_EVIDENCE_STORE], 'readwrite')
    const store = tx.objectStore(PENDING_EVIDENCE_STORE)

    // Issue #8 Fix: Don't await inside transaction loop
    // Queue all operations first, then wait for transaction completion
    const requests: IDBRequest[] = []
    for (const item of evidence) {
      requests.push(store.put(item))
    }

    // Wait for transaction to complete (not individual requests)
    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve()
      tx.onerror = () => reject(tx.error)
      tx.onabort = () => reject(new Error('Transaction aborted'))
    })
  } catch (err) {
    logger.error('Failed to store pending evidence:', err)
    throw err
  }
}

/**
 * On-disk shape of a pending evidence record.
 *
 * The bytes are persisted as an ArrayBuffer rather than a Blob. Storing Blobs
 * directly is permitted by the IndexedDB spec but has a long history of being
 * unreliable in practice — WebKit in particular has shipped versions where a
 * retrieved Blob comes back empty or detached, which for this app would mean
 * silently losing a volunteer's evidence. ArrayBuffer is a primitive of the
 * structured-clone algorithm and round-trips dependably everywhere.
 *
 * Callers never see this: the public API takes and returns Blobs.
 */
type StoredEvidenceRecord = Omit<PendingEvidenceRecord, 'file'> & {
  file_buffer: ArrayBuffer
}

/** Read a Blob's bytes, falling back for browsers without Blob.arrayBuffer. */
async function blobToArrayBuffer(blob: Blob): Promise<ArrayBuffer> {
  if (typeof blob.arrayBuffer === 'function') {
    return blob.arrayBuffer()
  }
  return new Promise<ArrayBuffer>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as ArrayBuffer)
    reader.onerror = () => reject(reader.error ?? new Error('Failed to read file'))
    reader.readAsArrayBuffer(blob)
  })
}

/** Rebuild the caller-facing record, restoring `file` as a Blob. */
function hydrateRecord(stored: StoredEvidenceRecord): PendingEvidenceRecord {
  const { file_buffer, ...rest } = stored
  return {
    ...rest,
    file: new Blob([file_buffer], { type: stored.mime_type }),
  }
}

/**
 * Store pending evidence with its actual bytes (Issue #2 & #8 Fix).
 *
 * Issue #8: every put is queued synchronously before we await, so the
 * transaction cannot auto-commit mid-loop.
 */
export async function storePendingEvidenceWithBlob(
  records: PendingEvidenceRecord[],
): Promise<void> {
  try {
    // Read every Blob BEFORE opening the transaction. Awaiting inside a
    // transaction lets it auto-commit and yields TransactionInactiveError.
    const serialized: StoredEvidenceRecord[] = await Promise.all(
      records.map(async ({ file, ...rest }) => ({
        ...rest,
        file_buffer: await blobToArrayBuffer(file),
      })),
    )

    const db = await initializeDB()
    const tx = db.transaction([PENDING_EVIDENCE_STORE], 'readwrite')
    const store = tx.objectStore(PENDING_EVIDENCE_STORE)

    for (const record of serialized) {
      store.put(record)
    }

    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve()
      tx.onerror = () => reject(tx.error)
      tx.onabort = () => reject(new Error('Transaction aborted'))
    })
  } catch (err) {
    logger.error('Failed to store pending evidence with Blob:', err)
    throw err
  }
}

/**
 * Retrieve pending evidence from IndexedDB.
 * @deprecated Use getPendingEvidenceWithBlob instead (Issue #2 fix)
 */
export async function getPendingEvidence(assignmentId: string): Promise<Evidence[]> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_EVIDENCE_STORE], 'readonly')
    const store = tx.objectStore(PENDING_EVIDENCE_STORE)
    const index = store.index('assignment_id')

    return new Promise<Evidence[]>((resolve, reject) => {
      const request = index.getAll(assignmentId)
      request.onsuccess = () => resolve(request.result as Evidence[])
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error('Failed to retrieve pending evidence:', err)
    return []
  }
}

/**
 * Retrieve pending evidence with Blob data from IndexedDB (Issue #2 Fix).
 */
export async function getPendingEvidenceWithBlob(
  assignmentId: string,
): Promise<PendingEvidenceRecord[]> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_EVIDENCE_STORE], 'readonly')
    const store = tx.objectStore(PENDING_EVIDENCE_STORE)
    const index = store.index('assignment_id')

    const stored = await new Promise<StoredEvidenceRecord[]>((resolve, reject) => {
      const request = index.getAll(assignmentId)
      request.onsuccess = () => resolve(request.result as StoredEvidenceRecord[])
      request.onerror = () => reject(request.error)
    })

    return stored.map(hydrateRecord)
  } catch (err) {
    logger.error('Failed to retrieve pending evidence with Blob:', err)
    return []
  }
}

/**
 * Get all pending items across all activities (Issue #2 Fix).
 */
export async function getAllPendingEvidenceWithBlob(): Promise<PendingEvidenceRecord[]> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_EVIDENCE_STORE], 'readonly')
    const store = tx.objectStore(PENDING_EVIDENCE_STORE)

    const stored = await new Promise<StoredEvidenceRecord[]>((resolve, reject) => {
      const request = store.getAll()
      request.onsuccess = () => resolve(request.result as StoredEvidenceRecord[])
      request.onerror = () => reject(request.error)
    })

    return stored.map(hydrateRecord)
  } catch (err) {
    logger.error('Failed to retrieve all pending evidence with Blob:', err)
    return []
  }
}

/**
 * Clear synchronized evidence from IndexedDB (Issue #8 Fix).
 * Only removes items marked as succeeded.
 * Fixed to prevent TransactionInactiveError by queuing operations.
 */
export async function clearSynchronizedEvidence(assignmentId: string): Promise<void> {
  try {
    const db = await initializeDB()

    // First transaction: Read all evidence
    const tx1 = db.transaction([PENDING_EVIDENCE_STORE], 'readonly')
    const store1 = tx1.objectStore(PENDING_EVIDENCE_STORE)
    const index = store1.index('assignment_id')

    const allEvidence = await new Promise<Evidence[]>((resolve, reject) => {
      const request = index.getAll(assignmentId)
      request.onsuccess = () => resolve(request.result as Evidence[])
      request.onerror = () => reject(request.error)
    })

    // Issue #8 Fix: Separate transaction for batch deletes
    // Don't await inside the transaction loop
    if (allEvidence.length > 0) {
      const succeededIds = allEvidence
        .filter((item) => item.upload_status === 'succeeded')
        .map((item) => item.local_id)

      if (succeededIds.length > 0) {
        const tx2 = db.transaction([PENDING_EVIDENCE_STORE], 'readwrite')
        const store2 = tx2.objectStore(PENDING_EVIDENCE_STORE)

        // Queue all delete operations synchronously
        for (const localId of succeededIds) {
          store2.delete(localId)
        }

        // Wait for transaction to complete
        await new Promise<void>((resolve, reject) => {
          tx2.oncomplete = () => resolve()
          tx2.onerror = () => reject(tx2.error)
          tx2.onabort = () => reject(new Error('Transaction aborted'))
        })
      }
    }
  } catch (err) {
    logger.error('Failed to clear synchronized evidence:', err)
    throw err
  }
}

/**
 * Delete a specific evidence item from IndexedDB (Issue #8 Fix).
 */
export async function deletePendingEvidence(localId: string): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_EVIDENCE_STORE], 'readwrite')
    const store = tx.objectStore(PENDING_EVIDENCE_STORE)

    store.delete(localId)

    // Wait for transaction to complete
    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve()
      tx.onerror = () => reject(tx.error)
      tx.onabort = () => reject(new Error('Transaction aborted'))
    })
  } catch (err) {
    logger.error('Failed to delete pending evidence:', err)
    throw err
  }
}

/**
 * Get all pending items across all activities.
 */
export async function getAllPendingEvidence(): Promise<Evidence[]> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_EVIDENCE_STORE], 'readonly')
    const store = tx.objectStore(PENDING_EVIDENCE_STORE)

    return new Promise<Evidence[]>((resolve, reject) => {
      const request = store.getAll()
      request.onsuccess = () => resolve(request.result as Evidence[])
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error('Failed to retrieve all pending evidence:', err)
    return []
  }
}

/**
 * Clear all pending evidence (for testing or manual reset).
 */
export async function clearAllPendingEvidence(): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_EVIDENCE_STORE], 'readwrite')
    const store = tx.objectStore(PENDING_EVIDENCE_STORE)

    return new Promise<void>((resolve, reject) => {
      const request = store.clear()
      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error('Failed to clear all pending evidence:', err)
    throw err
  }
}

// ========================================================================
// OFFLINE OPERATIONS QUEUEING — Phase 4
// ========================================================================

/**
 * Queue an offline operation for later synchronization.
 * Stores the operation in IndexedDB with 'pending' status.
 *
 * @param operation - The operation to queue (without status)
 * @returns The operation with status set to 'pending'
 */
export async function queueOperation(
  operation: Omit<QueuedOperation, 'attempt' | 'lastAttemptAt' | 'error'>,
): Promise<QueuedOperation> {
  try {
    const queued: QueuedOperation = {
      ...operation,
      attempt: 0,
    }

    const db = await initializeDB()
    const tx = db.transaction([PENDING_OPERATIONS_STORE], 'readwrite')
    const store = tx.objectStore(PENDING_OPERATIONS_STORE)

    store.put(queued)

    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve()
      tx.onerror = () => reject(tx.error)
      tx.onabort = () => reject(new Error('Transaction aborted'))
    })

    return queued
  } catch (err) {
    logger.error('Failed to queue operation:', err)
    throw err
  }
}

/**
 * Get all pending operations from the queue.
 * Returns operations in chronological order.
 */
export async function getPendingOperations(): Promise<QueuedOperation[]> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_OPERATIONS_STORE], 'readonly')
    const store = tx.objectStore(PENDING_OPERATIONS_STORE)
    const index = store.index('createdAt')

    return new Promise<QueuedOperation[]>((resolve, reject) => {
      const request = index.getAll()
      request.onsuccess = () => {
        const all = request.result as QueuedOperation[]
        resolve(all)
      }
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error('Failed to retrieve pending operations:', err)
    return []
  }
}

/**
 * Mark an operation as synchronized (successfully sent to backend).
 * Removes it from the queue after confirmation.
 */
export async function markOperationSynchronized(operationId: string): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_OPERATIONS_STORE], 'readwrite')
    const store = tx.objectStore(PENDING_OPERATIONS_STORE)

    store.delete(operationId)

    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve()
      tx.onerror = () => reject(tx.error)
      tx.onabort = () => reject(new Error('Transaction aborted'))
    })
  } catch (err) {
    logger.error('Failed to mark operation as synchronized:', err)
    throw err
  }
}

/**
 * Mark an operation as failed and update retry metadata.
 * Keeps the operation in the queue for later retry.
 */
export async function markOperationFailed(
  operationId: string,
  error: string,
): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_OPERATIONS_STORE], 'readwrite')
    const store = tx.objectStore(PENDING_OPERATIONS_STORE)

    // Get existing operation
    const getReq = store.get(operationId)

    await new Promise<void>((resolve, reject) => {
      getReq.onsuccess = () => {
        const op = getReq.result as QueuedOperation | undefined
        if (!op) {
          reject(new Error(`Operation ${operationId} not found`))
          return
        }

        // Update with retry metadata
        const updated: QueuedOperation = {
          ...op,
          attempt: (op.attempt || 0) + 1,
          lastAttemptAt: new Date().toISOString(),
          error,
        }

        const putReq = store.put(updated)
        putReq.onsuccess = () => resolve()
        putReq.onerror = () => reject(putReq.error)
      }
      getReq.onerror = () => reject(getReq.error)
    })
  } catch (err) {
    logger.error('Failed to mark operation as failed:', err)
    throw err
  }
}

/**
 * Get a specific operation from the queue.
 */
export async function getOperation(operationId: string): Promise<QueuedOperation | null> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_OPERATIONS_STORE], 'readonly')
    const store = tx.objectStore(PENDING_OPERATIONS_STORE)

    return new Promise<QueuedOperation | null>((resolve, reject) => {
      const request = store.get(operationId)
      request.onsuccess = () => resolve(request.result as QueuedOperation | null)
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error('Failed to retrieve operation:', err)
    return null
  }
}

/**
 * Check if an operation exists (for duplicate detection).
 * Used to prevent queueing the same operation twice.
 */
export async function operationExists(operationId: string): Promise<boolean> {
  const op = await getOperation(operationId)
  return op !== null
}

/**
 * Clear all pending operations (for testing or manual reset).
 */
export async function clearAllPendingOperations(): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([PENDING_OPERATIONS_STORE], 'readwrite')
    const store = tx.objectStore(PENDING_OPERATIONS_STORE)

    return new Promise<void>((resolve, reject) => {
      const request = store.clear()
      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error('Failed to clear all pending operations:', err)
    throw err
  }
}

// ========================================================================
// STAGE 1 READ-SIDE CACHING — Session, Activity, Member Activity Cache
// ========================================================================

/**
 * Cache a session for offline access.
 * Called after successful GET /sessions/{id} fetch.
 *
 * @param session - Full session detail from API
 */
export async function storeSession(session: Event | EventDetail): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([CACHED_SESSIONS_STORE], 'readwrite')
    const store = tx.objectStore(CACHED_SESSIONS_STORE)

    // Enrich with cache metadata
    const cached = {
      ...session,
      cached_at: new Date().toISOString(),
    }

    store.put(cached)

    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve()
      tx.onerror = () => reject(tx.error)
      tx.onabort = () => reject(new Error('Transaction aborted'))
    })

    logger.info(`Cached session ${session.id} for offline access`)
  } catch (err) {
    logger.warn(`Failed to cache session ${session.id}:`, err)
    // Don't throw - allow API response to succeed even if caching fails
  }
}

/**
 * Retrieve a cached session by ID.
 * Returns null if not found or expired.
 *
 * @param sessionId - Session ID to retrieve
 * @returns Cached session or null
 */
export async function getSessionById(sessionId: string): Promise<(Event | EventDetail) | null> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([CACHED_SESSIONS_STORE], 'readonly')
    const store = tx.objectStore(CACHED_SESSIONS_STORE)

    return new Promise<(Event | EventDetail) | null>((resolve, reject) => {
      const request = store.get(sessionId)
      request.onsuccess = () => {
        const cached = request.result
        if (cached) {
          logger.debug(`Retrieved cached session ${sessionId}`)
        }
        resolve(cached || null)
      }
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error(`Failed to retrieve cached session ${sessionId}:`, err)
    return null
  }
}

/**
 * Cache member's assigned activities for offline access.
 * Called after successful GET /assignments/me fetch.
 *
 * @param activities - Member's assigned activities from API
 */
export async function storeMemberActivities(activities: MemberAssignmentListItem[]): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([CACHED_MEMBER_ACTIVITIES_STORE], 'readwrite')
    const store = tx.objectStore(CACHED_MEMBER_ACTIVITIES_STORE)

    // Clear old cache first
    const clearReq = store.clear()

    await new Promise<void>((resolve, reject) => {
      clearReq.onsuccess = () => {
        // Now insert new activities
        for (const activity of activities) {
          store.put({
            assignment_id: activity.assignment_id,
            activity_id: activity.activity_id,
            title: activity.title,
            priority: activity.priority,
            status: activity.status,
            due_time: activity.due_time,
            cached_at: new Date().toISOString(),
          })
        }

        tx.oncomplete = () => resolve()
        tx.onerror = () => reject(tx.error)
        tx.onabort = () => reject(new Error('Transaction aborted'))
      }
      clearReq.onerror = () => reject(clearReq.error)
    })

    logger.info(`Cached ${activities.length} member activities for offline access`)
  } catch (err) {
    logger.warn(`Failed to cache member activities:`, err)
    // Don't throw - allow API response to succeed even if caching fails
  }
}

/**
 * Retrieve cached member's assigned activities.
 * Returns empty array if not found or error occurs.
 *
 * @returns Array of cached member activities
 */
export async function getCachedMemberActivities(): Promise<MemberAssignmentListItem[]> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([CACHED_MEMBER_ACTIVITIES_STORE], 'readonly')
    const store = tx.objectStore(CACHED_MEMBER_ACTIVITIES_STORE)

    return new Promise<MemberAssignmentListItem[]>((resolve, reject) => {
      const request = store.getAll()
      request.onsuccess = () => {
        const cached = request.result as MemberAssignmentListItem[]
        logger.debug(`Retrieved ${cached.length} cached member activities`)
        resolve(cached)
      }
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error(`Failed to retrieve cached member activities:`, err)
    return []
  }
}

/**
 * Cache an activity for offline access.
 * Called after successful GET /activities/{id} fetch.
 *
 * @param activity - Full activity detail from API
 */
export async function cacheActivity(activity: Activity): Promise<void> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([CACHED_ACTIVITIES_STORE], 'readwrite')
    const store = tx.objectStore(CACHED_ACTIVITIES_STORE)

    // Enrich with cache metadata
    const cached = {
      ...activity,
      cached_at: new Date().toISOString(),
    }

    store.put(cached)

    await new Promise<void>((resolve, reject) => {
      tx.oncomplete = () => resolve()
      tx.onerror = () => reject(tx.error)
      tx.onabort = () => reject(new Error('Transaction aborted'))
    })

    logger.info(`Cached activity ${activity.id} for offline access`)
  } catch (err) {
    logger.warn(`Failed to cache activity ${activity.id}:`, err)
    // Don't throw - allow API response to succeed even if caching fails
  }
}

/**
 * Retrieve a cached activity by ID.
 * Returns null if not found.
 *
 * @param activityId - Activity ID to retrieve
 * @returns Cached activity or null
 */
export async function getCachedActivity(activityId: string): Promise<Activity | null> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([CACHED_ACTIVITIES_STORE], 'readonly')
    const store = tx.objectStore(CACHED_ACTIVITIES_STORE)

    return new Promise<Activity | null>((resolve, reject) => {
      const request = store.get(activityId)
      request.onsuccess = () => {
        const cached = request.result
        if (cached) {
          logger.debug(`Retrieved cached activity ${activityId}`)
        }
        resolve(cached || null)
      }
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error(`Failed to retrieve cached activity ${activityId}:`, err)
    return null
  }
}

/**
 * Retrieve all cached activities, optionally filtered by session.
 *
 * @param sessionId - Optional session ID to filter by
 * @returns Array of cached activities
 */
export async function getAllCachedActivities(sessionId?: string): Promise<Activity[]> {
  try {
    const db = await initializeDB()
    const tx = db.transaction([CACHED_ACTIVITIES_STORE], 'readonly')
    const store = tx.objectStore(CACHED_ACTIVITIES_STORE)

    return new Promise<Activity[]>((resolve, reject) => {
      const request = sessionId 
        ? store.index('session_id').getAll(sessionId)
        : store.getAll()

      request.onsuccess = () => {
        const cached = request.result as Activity[]
        logger.debug(`Retrieved ${cached.length} cached activities`)
        resolve(cached)
      }
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    logger.error(`Failed to retrieve cached activities:`, err)
    return []
  }
}

/**
 * Clear all cached data (for testing or manual reset).
 */
export async function clearAllCachedData(): Promise<void> {
  try {
    const db = await initializeDB()

    // Clear all caching stores
    for (const storeName of [CACHED_SESSIONS_STORE, CACHED_ACTIVITIES_STORE, CACHED_MEMBER_ACTIVITIES_STORE]) {
      const tx = db.transaction([storeName], 'readwrite')
      const store = tx.objectStore(storeName)

      await new Promise<void>((resolve, reject) => {
        const request = store.clear()
        request.onsuccess = () => resolve()
        request.onerror = () => reject(request.error)
      })
    }

    logger.info('Cleared all cached data')
  } catch (err) {
    logger.error('Failed to clear cached data:', err)
    throw err
  }
}
