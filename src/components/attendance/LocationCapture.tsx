import { useEffect } from 'react'
import { AlertCircle, MapPin, RefreshCw } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useGeolocation } from '@/hooks/use-geolocation'

interface LocationCaptureProps {
  onLocationCapture: (latitude: number, longitude: number, accuracy: number | null) => void
  disabled?: boolean
  isLoading?: boolean
  enableBackgroundImprovement?: boolean
}

/**
 * Component for capturing device location.
 * Requests permission, captures location, and displays accuracy.
 */
export function LocationCapture({
  onLocationCapture,
  disabled = false,
  isLoading = false,
  enableBackgroundImprovement = false,
}: LocationCaptureProps) {
  const geolocation = useGeolocation({
    enableHighAccuracy: true,
    timeout: 20000,
  })

  useEffect(() => {
    // Auto-request location on mount
    if (!geolocation.loading && !geolocation.latitude) {
      geolocation.captureLocation()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    // Start continuous location improvement when enabled
    if (enableBackgroundImprovement) {
      console.log('[LOCATION] Starting background improvement')
      geolocation.startImprovement()
      
      // Cleanup: stop improvement on unmount
      return () => {
        console.log('[LOCATION] Stopping background improvement')
        geolocation.stopImprovement()
      }
    }
  }, [enableBackgroundImprovement, geolocation.startImprovement, geolocation.stopImprovement])

  useEffect(() => {
    // Call callback when location is captured
    if (geolocation.latitude && geolocation.longitude) {
      onLocationCapture(geolocation.latitude, geolocation.longitude, geolocation.accuracy)
    }
  }, [geolocation.latitude, geolocation.longitude, geolocation.accuracy, onLocationCapture])

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <MapPin className="h-5 w-5" />
          Location
        </CardTitle>
        <CardDescription>Your device location will be captured for attendance verification</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {geolocation.error && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>{geolocation.error}</AlertDescription>
          </Alert>
        )}

        {geolocation.loading && (
          <div className="flex items-center justify-center py-8">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" />
            <span className="ml-3 text-sm text-muted-foreground">Finding your most accurate location. This can take a few seconds…</span>
          </div>
        )}

        {geolocation.latitude && geolocation.longitude && !geolocation.loading && (
          <div className="space-y-3 p-4 bg-muted rounded-lg">
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <p className="text-muted-foreground">Latitude</p>
                <p className="font-mono font-medium">{geolocation.latitude.toFixed(6)}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Longitude</p>
                <p className="font-mono font-medium">{geolocation.longitude.toFixed(6)}</p>
              </div>
              {geolocation.accuracy && (
                <div>
                  <p className="text-muted-foreground">Accuracy</p>
                  <p className="font-medium">±{Math.round(geolocation.accuracy)}m</p>
                </div>
              )}
              {geolocation.timestamp && (
                <div>
                  <p className="text-muted-foreground">Captured</p>
                  <p className="font-medium text-xs">{new Date(geolocation.timestamp).toLocaleTimeString()}</p>
                </div>
              )}
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={() => geolocation.captureLocation()}
              disabled={disabled || isLoading}
              className="w-full"
            >
              <RefreshCw className="h-4 w-4 mr-2" />
              Recapture Location
            </Button>
          </div>
        )}

        {!geolocation.latitude && !geolocation.error && !geolocation.loading && (
          <Button
            onClick={() => geolocation.captureLocation()}
            disabled={disabled || isLoading}
            className="w-full"
          >
            <MapPin className="h-4 w-4 mr-2" />
            Capture Location
          </Button>
        )}
      </CardContent>
    </Card>
  )
}
