import { useEffect, useRef, useState } from 'react'
import { AlertCircle, Camera, Circle, Loader2, Square } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'

interface EvidenceCameraProps {
  mode: 'photo' | 'video'
  maxSeconds: number
  /** `duration` is in seconds and only given for videos. */
  onCapture: (file: File, duration?: number) => void
  onClose: () => void
}

function cameraErrorMessage(error: unknown): string {
  const name = error instanceof DOMException ? error.name : ''
  if (name === 'NotAllowedError') {
    return 'Camera access is blocked. Allow the camera for this site in your browser, then try again.'
  }
  if (name === 'NotFoundError') return 'No camera was found on this device.'
  if (name === 'NotReadableError') return 'The camera is being used by another app. Close it and try again.'
  return 'The camera could not be opened.'
}

/**
 * Takes evidence with the device's camera. Evidence must be captured live
 * (FR-42), and a file input cannot guarantee that: desktop browsers ignore its
 * `capture` attribute and open a file picker. Videos have no sound, so the
 * microphone is never requested.
 */
export function EvidenceCamera({ mode, maxSeconds, onCapture, onClose }: EvidenceCameraProps) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const recorderRef = useRef<MediaRecorder | null>(null)
  const [ready, setReady] = useState(false)
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let closed = false
    async function open() {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } },
        })
        // The person may have closed the dialog while the browser was asking.
        if (closed) {
          stream.getTracks().forEach((track) => track.stop())
          return
        }
        streamRef.current = stream
        if (videoRef.current) videoRef.current.srcObject = stream
      } catch (err) {
        if (!closed) setError(cameraErrorMessage(err))
      }
    }
    void open()
    return () => {
      closed = true
      const recorder = recorderRef.current
      if (recorder && recorder.state !== 'inactive') {
        recorder.onstop = null
        recorder.stop()
      }
      streamRef.current?.getTracks().forEach((track) => track.stop())
    }
  }, [])

  useEffect(() => {
    if (!recording) return
    const startedAt = Date.now()
    const timer = setInterval(() => {
      const elapsed = Math.floor((Date.now() - startedAt) / 1000)
      setSeconds(elapsed)
      if (elapsed >= maxSeconds && recorderRef.current?.state === 'recording') {
        recorderRef.current.stop()
      }
    }, 250)
    return () => clearInterval(timer)
  }, [recording, maxSeconds])

  function takePhoto() {
    const video = videoRef.current
    if (!video) return
    const canvas = document.createElement('canvas')
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
    canvas.getContext('2d')?.drawImage(video, 0, 0)
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          setError('The photo could not be taken. Please try again.')
          return
        }
        onCapture(new File([blob], `photo-${Date.now()}.jpg`, { type: 'image/jpeg' }))
      },
      'image/jpeg',
      0.85,
    )
  }

  function startRecording() {
    const stream = streamRef.current
    if (!stream) return
    try {
      const recorder = new MediaRecorder(stream)
      const chunks: Blob[] = []
      const startedAt = Date.now()
      recorder.ondataavailable = (event) => chunks.push(event.data)
      recorder.onstop = () => {
        setRecording(false)
        // Drop the codec list: the API accepts plain types only.
        const type = recorder.mimeType.split(';')[0] || 'video/webm'
        const extension = type === 'video/mp4' ? 'mp4' : 'webm'
        const duration = Math.min((Date.now() - startedAt) / 1000, maxSeconds)
        onCapture(new File(chunks, `video-${Date.now()}.${extension}`, { type }), duration)
      }
      recorderRef.current = recorder
      recorder.start()
      setSeconds(0)
      setRecording(true)
    } catch {
      setError('This browser cannot record video.')
    }
  }

  const title = mode === 'photo' ? 'Take a photo' : 'Record a video'

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 !m-0 flex items-center justify-center bg-black/70 p-4"
    >
      <div className="max-h-full w-full max-w-2xl space-y-4 overflow-y-auto rounded-lg bg-background p-4">
        <h2 className="text-lg font-semibold">{title}</h2>
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <div className="relative overflow-hidden rounded-md bg-black">
          <video
            ref={videoRef}
            autoPlay
            playsInline
            muted
            onLoadedMetadata={() => setReady(true)}
            className="max-h-[60vh] min-h-40 w-full object-contain"
          />
          {!ready && !error && (
            <p className="absolute inset-0 flex items-center justify-center gap-2 text-sm text-white">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Opening camera…
            </p>
          )}
          {recording && (
            <p className="absolute left-3 top-3 rounded bg-red-600 px-2 py-1 text-xs font-medium text-white">
              Recording {seconds}s of {maxSeconds}s
            </p>
          )}
        </div>
        {mode === 'video' && <p className="text-sm text-muted-foreground">Videos are recorded without sound.</p>}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose} autoFocus>
            Cancel
          </Button>
          {mode === 'photo' ? (
            <Button onClick={takePhoto} disabled={!ready}>
              <Camera aria-hidden="true" />
              Take photo
            </Button>
          ) : recording ? (
            <Button variant="destructive" onClick={() => recorderRef.current?.stop()}>
              <Square aria-hidden="true" />
              Stop
            </Button>
          ) : (
            <Button onClick={startRecording} disabled={!ready}>
              <Circle aria-hidden="true" />
              Start recording
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}
