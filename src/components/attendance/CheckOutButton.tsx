import { useEffect, useState } from 'react'
import { AlertCircle, LogOut } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { useToast } from '@/components/ui/toast'
import { useCheckOut } from '@/hooks/use-attendance'
import { useGeolocation } from '@/hooks/use-geolocation'

interface CheckOutButtonProps {
  attendanceId: string
  sessionTitle: string
  onCheckedOut?: () => void
  className?: string
}

/**
 * Ends the member's attendance, after a confirmation: the backend accepts one
 * check-in per session, so checking out by accident cannot be undone.
 */
export function CheckOutButton({
  attendanceId,
  sessionTitle,
  onCheckedOut,
  className,
}: CheckOutButtonProps) {
  const { toast } = useToast()
  const checkOut = useCheckOut()
  const { captureLocation } = useGeolocation()
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!confirming || busy) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') setConfirming(false)
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [confirming, busy])

  async function handleConfirm() {
    setBusy(true)
    setError(null)
    try {
      const { latitude, longitude, accuracy, error: locationError } = await captureLocation()
      if (latitude === null || longitude === null) {
        setError(locationError ?? 'Unable to get your location.')
        return
      }
      await checkOut.mutateAsync({ attendanceId, latitude, longitude, accuracy: accuracy ?? 0 })
      setConfirming(false)
      toast({ variant: 'success', title: 'Checked out', description: sessionTitle })
      onCheckedOut?.()
    } catch (err) {
      setError((err as Error).message || 'Check-out failed. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button
        size="sm"
        variant="outline"
        className={className}
        onClick={() => {
          setError(null)
          setConfirming(true)
        }}
      >
        <LogOut className="mr-2 h-4 w-4" aria-hidden="true" />
        Check out
      </Button>

      {confirming && (
        <div className="fixed inset-0 z-50 !m-0 flex items-center justify-center bg-black/50 p-4">
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="check-out-title"
            className="w-full max-w-md space-y-4 rounded-lg border bg-card p-6 text-card-foreground shadow-lg"
          >
            <h2 id="check-out-title" className="text-lg font-semibold">
              Check out of {sessionTitle}?
            </h2>
            <p className="text-sm text-muted-foreground">
              This ends your attendance and stops sharing your location. You can&apos;t check in to
              this session again. Your location is recorded once more as you leave.
            </p>
            {error && (
              <Alert variant="destructive">
                <AlertCircle className="h-4 w-4" aria-hidden="true" />
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}
            <div className="flex justify-end gap-2">
              <Button variant="outline" autoFocus onClick={() => setConfirming(false)} disabled={busy}>
                Stay checked in
              </Button>
              <Button onClick={handleConfirm} disabled={busy} loading={busy}>
                {busy ? 'Checking out…' : 'Check out'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
