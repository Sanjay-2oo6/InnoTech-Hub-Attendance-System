/**
 * Evidence Gallery Component — Milestone 15
 *
 * Displays a grid of photos and videos submitted as evidence.
 * Supports fullscreen viewing, playback, and status indicators.
 */

import { useState } from 'react'
import { X, AlertCircle, Play, CheckCircle, Clock, RotateCcw } from 'lucide-react'
import type { Evidence } from '@/types/evidence'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Alert, AlertDescription } from '@/components/ui/alert'

interface EvidenceGalleryProps {
  evidence?: Evidence[]
  isLoading?: boolean
  error?: Error | null
  onRetry?: () => void
}

interface LightboxState {
  item: Evidence
  isOpen: boolean
}

export function EvidenceGallery({
  evidence = [],
  isLoading = false,
  error = null,
  onRetry,
}: EvidenceGalleryProps) {
  const [lightbox, setLightbox] = useState<LightboxState | null>(null)

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes'
    const k = 1024
    const sizes = ['Bytes', 'KB', 'MB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
  }

  const formatDuration = (seconds?: number) => {
    if (!seconds) return null
    const mins = Math.floor(seconds / 60)
    const secs = Math.floor(seconds % 60)
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }

  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleDateString(undefined, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      })
    } catch {
      return dateStr
    }
  }

  // Loading state
  if (isLoading) {
    return (
      <Card>
        <div className="p-6">
          <div className="space-y-4">
            {[...Array(3)].map((_, i) => (
              <div key={i} className="h-32 bg-gray-200 rounded animate-pulse" />
            ))}
          </div>
        </div>
      </Card>
    )
  }

  // Error state
  if (error) {
    return (
      <Alert variant="destructive">
        <AlertCircle className="h-4 w-4" />
        <AlertDescription className="flex items-center justify-between">
          <span>Failed to load evidence gallery</span>
          {onRetry && (
            <Button onClick={onRetry} size="sm" variant="outline">
              <RotateCcw className="w-3 h-3 mr-1" />
              Retry
            </Button>
          )}
        </AlertDescription>
      </Alert>
    )
  }

  // Empty state
  if (!evidence || evidence.length === 0) {
    return (
      <Card>
        <div className="p-12 text-center">
          <div className="text-gray-400 mb-2">📸</div>
          <p className="text-gray-600 font-medium">No evidence yet</p>
          <p className="text-sm text-gray-500 mt-1">
            Photos and videos will appear here once uploaded
          </p>
        </div>
      </Card>
    )
  }

  return (
    <>
      {/* Gallery grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {evidence.map((item) => {
          const isPhoto = item.file_type === 'photo'
          const isVideo = item.file_type === 'video'
          const isPending = item.upload_status === 'pending'
          const isFailed = item.upload_status === 'failed'
          const isSucceeded = item.upload_status === 'succeeded'
          // Only synchronized items with a server URL can be opened.
          const canOpen = isSucceeded && !!item.id
          const openLightbox = () => {
            if (canOpen) setLightbox({ item, isOpen: true })
          }

          return (
            <Card
              key={item.local_id || item.id}
              className={`overflow-hidden transition-shadow ${
                canOpen
                  ? 'cursor-pointer hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500'
                  : ''
              }`}
              onClick={openLightbox}
              role={canOpen ? 'button' : undefined}
              tabIndex={canOpen ? 0 : undefined}
              aria-label={canOpen ? `View ${item.file_type}: ${item.file_name}` : undefined}
              onKeyDown={(e) => {
                if (canOpen && (e.key === 'Enter' || e.key === ' ')) {
                  e.preventDefault()
                  openLightbox()
                }
              }}
            >
              {/* Thumbnail */}
              <div className="relative bg-gray-100 aspect-square overflow-hidden">
                {isSucceeded && item.id ? (
                  <>
                    {isPhoto && (
                      <img
                        src={item.url}
                        alt={item.file_name}
                        className="w-full h-full object-cover"
                      />
                    )}
                    {isVideo && (
                      <>
                        <video
                          src={item.url}
                          className="w-full h-full object-cover"
                        />
                        <div className="absolute inset-0 flex items-center justify-center bg-black/20 hover:bg-black/30 transition-colors">
                          <Play className="w-12 h-12 text-white" />
                        </div>
                      </>
                    )}

                    {/* Duration overlay for videos */}
                    {isVideo && item.duration && (
                      <div className="absolute bottom-2 right-2 bg-black/75 text-white text-xs px-2 py-1 rounded">
                        {formatDuration(item.duration)}
                      </div>
                    )}
                  </>
                ) : (
                  <div className="w-full h-full flex items-center justify-center bg-gray-200">
                    <span className="text-gray-400">
                      {isVideo ? '▶️' : '📷'}
                    </span>
                  </div>
                )}

                {/* Status badge */}
                {isPending && (
                  <div className="absolute top-2 left-2 flex items-center gap-1 bg-yellow-100 text-yellow-800 text-xs px-2 py-1 rounded-full">
                    <Clock className="w-3 h-3" />
                    <span>Pending</span>
                  </div>
                )}
                {isSucceeded && (
                  <div className="absolute top-2 left-2 flex items-center gap-1 bg-green-100 text-green-800 text-xs px-2 py-1 rounded-full">
                    <CheckCircle className="w-3 h-3" />
                    <span>Synced</span>
                  </div>
                )}
                {isFailed && (
                  <div className="absolute top-2 left-2 flex items-center gap-1 bg-red-100 text-red-800 text-xs px-2 py-1 rounded-full">
                    <AlertCircle className="w-3 h-3" />
                    <span>Failed</span>
                  </div>
                )}
              </div>

              {/* File info */}
              <div className="p-3 bg-white">
                <p className="text-sm font-medium text-gray-900 truncate">
                  {item.file_name}
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  {formatFileSize(item.file_size)}
                </p>
                {item.synchronized_at && (
                  <p className="text-xs text-gray-500 mt-1">
                    {formatDate(item.synchronized_at)}
                  </p>
                )}
                {item.error && (
                  <p className="text-xs text-red-600 mt-1">{item.error}</p>
                )}
              </div>
            </Card>
          )
        })}
      </div>

      {/* Lightbox */}
      {lightbox && (
        <div
          className="fixed inset-0 z-50 !m-0 bg-black/90 flex items-center justify-center p-4"
          onClick={() => setLightbox(null)}
        >
          <div
            className="relative max-w-4xl max-h-[90vh] w-full h-full flex items-center justify-center"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Close button */}
            <button
              onClick={() => setLightbox(null)}
              className="absolute top-4 right-4 p-2 bg-white/10 hover:bg-white/20 rounded-lg transition-colors"
            >
              <X className="w-6 h-6 text-white" />
            </button>

            {/* Content */}
            {lightbox.item.file_type === 'photo' && lightbox.item.id && (
              <img
                src={lightbox.item.url}
                alt={lightbox.item.file_name}
                className="max-w-full max-h-full object-contain"
              />
            )}
            {lightbox.item.file_type === 'video' && lightbox.item.id && (
              <video
                src={lightbox.item.url}
                controls
                autoPlay
                className="max-w-full max-h-full"
              />
            )}

            {/* Info */}
            <div className="absolute bottom-4 left-4 right-4 bg-black/50 text-white text-sm px-4 py-2 rounded">
              <p className="font-medium">{lightbox.item.file_name}</p>
              <p className="text-white/75">
                {formatFileSize(lightbox.item.file_size)}
              </p>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
