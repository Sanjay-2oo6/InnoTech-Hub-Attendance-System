/**
 * Corner-based venue boundary capture component
 * Supports both manual coordinate entry and GPS capture
 */

import { useState, useEffect, useMemo } from 'react'
import { MapContainer, TileLayer, Polygon, Marker, Popup, useMap } from 'react-leaflet'
import { AlertCircle, MapPin, Navigation, Plus, Trash2, Check, Loader2 } from 'lucide-react'
import 'leaflet/dist/leaflet.css'
import L from 'leaflet'

import { logger } from '@/lib/logger'
import { useGeolocation } from '@/hooks/use-geolocation'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Alert, AlertDescription } from '@/components/ui/alert'
import type { Corner } from '@/types/geo'
import {
  validatePolygon,
  cornersToGeoJSON,
  geoJSONToCorners,
  isValidCoordinate,
  calculatePolygonArea,
  formatArea,
} from '@/lib/geo-utils'
import type { GeoJSONPolygon, BoundaryType } from '@/types/event'

// Fix for default marker icons in Leaflet
const iconDefault = L.Icon.Default.prototype as unknown as Record<string, unknown>
delete iconDefault._getIconUrl
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
})

interface BoundaryCaptureProps {
  /** Initial boundary (for editing) */
  initialBoundary?: string
  /** Callback when boundary changes */
  onChange: (boundary: string) => void
  /** Whether the component is disabled */
  disabled?: boolean
  /** Which boundary wire format to emit */
  boundaryType?: BoundaryType
}

const REQUIRED_ACCURACY_METERS = 10

type CaptureMethod = 'manual' | 'gps'

// Component to auto-fit map bounds when corners change
function MapBoundsUpdater({ corners }: { corners: Corner[] }) {
  const map = useMap()
  
  // Memoize the stringified corners to prevent unnecessary fitBounds calls
  const cornersKey = useMemo(() => JSON.stringify(corners), [corners])

  useEffect(() => {
    if (corners.length > 0) {
      const bounds = L.latLngBounds(corners.map((c) => [c.lat, c.lng]))
      map.fitBounds(bounds, { padding: [50, 50] })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cornersKey, map])

  return null
}

export function BoundaryCapture({ initialBoundary, onChange, disabled = false, boundaryType = 'GEOJSON' }: BoundaryCaptureProps) {
  const [method, setMethod] = useState<CaptureMethod>('gps')
  const [corners, setCorners] = useState<Corner[]>([])
  const [isCapturing, setIsCapturing] = useState(false)
  const [gpsError, setGpsError] = useState<string | null>(null)
  // Show every reading, however rough: hiding them left laptops on "Acquiring…"
  const geo = useGeolocation({
    enableHighAccuracy: true,
    timeout: 30000,
    maximumAge: 0,
    minAccuracy: Infinity,
    distanceThreshold: 0,
  })

  // Parse initial boundary when component mounts
  useEffect(() => {
    if (initialBoundary && initialBoundary.trim()) {
      try {
        const parsed = JSON.parse(initialBoundary) as unknown

        // If it's a GeoJSON Polygon
        if (parsed && typeof parsed === 'object' && parsed !== null) {
          const parsedObj = parsed as Record<string, unknown>
          if (parsedObj.type === 'Polygon') {
            const parsedCorners = geoJSONToCorners(parsed as GeoJSONPolygon)
            // Add IDs to parsed corners
            const cornersWithIds = parsedCorners.map((c, idx) => ({ ...c, id: `corner-init-${idx}` }))
            setCorners(cornersWithIds)
            return
          }
        }

        // If it's an array of captured points (our CAPTURED_POINTS format)
        if (Array.isArray(parsed)) {
          const pts = parsed
            .map((p: unknown, idx: number) => {
              if (!p) return null
              if (typeof p === 'object' && p !== null && 'lat' in p && 'lng' in p) {
                const point = p as Record<string, unknown>
                return {
                  id: `corner-init-${idx}`,
                  lat: Number(point.lat),
                  lng: Number(point.lng),
                  accuracy: point.accuracy === undefined ? undefined : Number(point.accuracy),
                  timestamp: point.timestamp === undefined ? undefined : String(point.timestamp),
                  status: 'captured' as const,
                }
              }
              if (Array.isArray(p) && p.length >= 2) {
                // assume [lat, lng]
                return {
                  id: `corner-init-${idx}`,
                  lat: Number(p[0]),
                  lng: Number(p[1]),
                  status: 'captured' as const,
                }
              }
              return null
            })
            .filter((item): item is {
              id: string
              lat: number
              lng: number
              accuracy?: number
              timestamp?: string
              status: 'captured'
            } => item !== null)
          if (pts.length > 0) setCorners(pts)
          return
        }

        // If it's an object with a `points` array
        if (parsed && typeof parsed === 'object' && parsed !== null) {
          const parsedObj = parsed as Record<string, unknown>
          if (Array.isArray(parsedObj.points)) {
            const pts = parsedObj.points
              .map((p: unknown, idx: number) => {
                if (p && typeof p === 'object' && p !== null && 'lat' in p && 'lng' in p) {
                  const point = p as Record<string, unknown>
                  return { id: `corner-init-${idx}`, lat: Number(point.lat), lng: Number(point.lng), status: 'captured' as const }
                }
                return null
              })
              .filter((item): item is { id: string; lat: number; lng: number; status: 'captured' } => item !== null)
            if (pts.length > 0) setCorners(pts)
            return
          }
        }
      } catch (err) {
        // If parsing fails, leave corners empty
        logger.error('Failed to parse initial boundary:', err)
      }
    }
  }, [initialBoundary])

  // Validate the current polygon and apply reordering if needed
  // Use useMemo to prevent infinite re-renders
  const validation = useMemo(
    () => {
      if (corners.length < 3) return null
      const result = validatePolygon(corners)
      return result
    },
    [corners]
  )
  
  // Memoize polygon positions to prevent unnecessary Polygon re-renders
  // Use reordered points if validation returned them, otherwise use original order
  const normalizedCorners = useMemo(() => {
    if (validation && validation.valid && validation.reordered) {
      return validation.reordered
    }
    return corners
  }, [corners, validation])
  
  // Calculate area from normalized corners (reordered if needed for valid polygon)
  const area = normalizedCorners.length >= 3 ? calculatePolygonArea(normalizedCorners) : 0

  const polygonPositions = useMemo(
    () => normalizedCorners.map((c) => [c.lat, c.lng] as [number, number]),
    [normalizedCorners]
  )

  // Update parent whenever corners change
  // Use normalized corners (reordered if needed) for form submission
  useEffect(() => {
    if (normalizedCorners.length >= 3) {
      try {
        if (boundaryType === 'CAPTURED_POINTS') {
          // Emit raw captured points array
          onChange(JSON.stringify(normalizedCorners))
        } else {
          // For GEOJSON, emit the actual GeoJSON object (NOT a JSON string)
          // The parent form will handle stringification if needed
          const geoJson = cornersToGeoJSON(normalizedCorners)
          onChange(JSON.stringify(geoJson))
        }
      } catch (err) {
        logger.error('Failed to generate boundary:', err)
      }
    } else if (corners.length === 0) {
      onChange('')
    }
  }, [normalizedCorners, corners.length, onChange, boundaryType])

  const handleCaptureGPS = async (cornerIndex: number) => {
    setIsCapturing(true)
    setGpsError(null)

    try {
      // Always request a fresh location (maximumAge=0 in hook)
      const pos = await geo.captureLocation()

      if (!pos.latitude || !pos.longitude) {
        setGpsError(pos.error ?? 'Failed to capture location')
        setIsCapturing(false)
        return
      }

      // Enforce accuracy threshold (prefer 5-10 meters)
      if (pos.accuracy && pos.accuracy > REQUIRED_ACCURACY_METERS) {
        setGpsError(
          `This device's location is only accurate to ${Math.round(pos.accuracy)} m, and corners need ` +
            `${REQUIRED_ACCURACY_METERS} m or better. Try a phone outdoors, or use Manual Entry.`,
        )
        setIsCapturing(false)
        return
      }

      const newCorner: Corner = {
        id: `corner-${Date.now()}-${Math.random()}`,
        lat: pos.latitude,
        lng: pos.longitude,
        accuracy: pos.accuracy ?? undefined,
        timestamp: pos.timestamp ?? new Date().toISOString(),
        status: 'captured',
      }

      const validation = isValidCoordinate(newCorner.lat, newCorner.lng)
      if (!validation.valid) {
        setGpsError(validation.error)
        setIsCapturing(false)
        return
      }

      setCorners((prev) => {
        const updated = [...prev]
        updated[cornerIndex] = newCorner
        return updated
      })

      setGpsError(null)
    } catch {
      setGpsError('Failed to capture GPS coordinates')
    } finally {
      setIsCapturing(false)
    }
  }

  const handleAddCorner = () => {
    setCorners((prev) => [...prev, { lat: 0, lng: 0, id: `corner-${Date.now()}-${Math.random()}` }])
  }

  const handleRemoveCorner = (index: number) => {
    setCorners((prev) => prev.filter((_, i) => i !== index))
  }

  const handleManualChange = (index: number, field: 'lat' | 'lng', value: string) => {
    const numValue = parseFloat(value)
    setCorners((prev) => {
      const updated = [...prev]
      // Preserve the corner's identity and only update the specific field
      updated[index] = { 
        ...updated[index], 
        [field]: isNaN(numValue) ? 0 : numValue 
      }
      return updated
    })
  }

  const handleClear = () => {
    setCorners([])
    setGpsError(null)
  }

  // Start real-time watch when in GPS mode, stop when leaving it
  useEffect(() => {
    if (method === 'gps') {
      geo.startWatching()
      return () => {
        geo.stopWatching()
      }
    }
    // stop any existing watch if switching to manual
    geo.stopWatching()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [method])

  // Default map center
  const defaultCenter: [number, number] = [12.9716, 77.5946] // Bangalore

  return (
    <div className="space-y-4">
      {/* Method Selection */}
      <div className="flex gap-2">
        <Button
          type="button"
          variant={method === 'gps' ? 'default' : 'outline'}
          onClick={() => setMethod('gps')}
          disabled={disabled}
          className="flex-1"
        >
          <Navigation className="mr-2 h-4 w-4" />
          GPS Capture
        </Button>
        <Button
          type="button"
          variant={method === 'manual' ? 'default' : 'outline'}
          onClick={() => setMethod('manual')}
          disabled={disabled}
          className="flex-1"
        >
          <MapPin className="mr-2 h-4 w-4" />
          Manual Entry
        </Button>
      </div>

      {/* GPS Error */}
      {gpsError && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>{gpsError}</AlertDescription>
        </Alert>
      )}

      {/* Validation Error */}
      {validation && !validation.valid && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>{validation.error}</AlertDescription>
        </Alert>
      )}

      {/* Corner Entry */}
      <div className="space-y-3">
        {corners.map((corner, index) => (
          <Card key={corner.id || `corner-${index}`}>
            <CardContent className="pt-4">
              <div className="flex items-start gap-3">
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground">
                  {index + 1}
                </div>

                <div className="flex-1 space-y-2">
                  {method === 'gps' ? (
                    // GPS Mode
                    <>
                      {corner.status === 'captured' ? (
                        <div className="space-y-1 text-sm">
                          <div className="flex items-center gap-2 text-green-600">
                            <Check className="h-4 w-4" />
                            <span className="font-medium">Captured</span>
                          </div>
                          <div className="text-muted-foreground">
                            Lat: {corner.lat.toFixed(6)}, Lng: {corner.lng.toFixed(6)}
                          </div>
                          {corner.accuracy && (
                            <div className="text-muted-foreground">Accuracy: ±{Math.round(corner.accuracy)}m</div>
                          )}
                        </div>
                      ) : (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => handleCaptureGPS(index)}
                          disabled={disabled || isCapturing}
                        >
                          {isCapturing ? (
                            <>
                              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                              Capturing...
                            </>
                          ) : (
                            <>
                              <Navigation className="mr-2 h-4 w-4" />
                              Capture Corner {index + 1}
                            </>
                          )}
                        </Button>
                      )}
                    </>
                  ) : (
                    // Manual Mode
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="text-xs text-muted-foreground">Latitude</label>
                        <Input
                          type="number"
                          step="0.000001"
                          value={corner.lat || ''}
                          onChange={(e) => handleManualChange(index, 'lat', e.target.value)}
                          placeholder="-90 to 90"
                          disabled={disabled}
                          className="mt-1"
                        />
                      </div>
                      <div>
                        <label className="text-xs text-muted-foreground">Longitude</label>
                        <Input
                          type="number"
                          step="0.000001"
                          value={corner.lng || ''}
                          onChange={(e) => handleManualChange(index, 'lng', e.target.value)}
                          placeholder="-180 to 180"
                          disabled={disabled}
                          className="mt-1"
                        />
                      </div>
                    </div>
                  )}
                </div>

                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  onClick={() => handleRemoveCorner(index)}
                  disabled={disabled}
                  aria-label={`Remove corner ${index + 1}`}
                  className="text-destructive hover:text-destructive"
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </CardContent>
          </Card>
        ))}

        {/* Add Corner Button */}
        <Button
          type="button"
          variant="outline"
          onClick={handleAddCorner}
          disabled={disabled}
          className="w-full"
        >
          <Plus className="mr-2 h-4 w-4" />
          Add Corner
        </Button>

        {/* Clear Button */}
        {corners.length > 0 && (
          <Button type="button" variant="outline" onClick={handleClear} disabled={disabled} className="w-full">
            Clear All Corners
          </Button>
        )}
      </div>

      {/* Map Preview */}
      {/* Live location panel (shows continuously while GPS mode active) */}
      {method === 'gps' && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <span className="font-medium">Current Location</span>
            <span className="text-muted-foreground">Accuracy: {geo.accuracy ? `±${Math.round(geo.accuracy)}m` : '—'}</span>
          </div>
          <div className="p-3 rounded bg-muted text-sm grid grid-cols-3 gap-2">
            <div>
              <p className="text-xs text-muted-foreground">Latitude</p>
              <p className="font-mono font-medium">{geo.latitude ? geo.latitude.toFixed(6) : '—'}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Longitude</p>
              <p className="font-mono font-medium">{geo.longitude ? geo.longitude.toFixed(6) : '—'}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Status</p>
              <p className="font-medium">{geo.loading ? 'Acquiring…' : geo.error ? 'Error' : 'Tracking'}</p>
            </div>
          </div>
        </div>
      )}

      {corners.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <span className="font-medium">Map Preview</span>
            {validation?.valid && (
              <span className="text-muted-foreground">Area: {formatArea(area)}</span>
            )}
          </div>
          <div className="h-[400px] overflow-hidden rounded-lg border">
            <MapContainer
              center={corners[0] ? [corners[0].lat, corners[0].lng] : defaultCenter}
              zoom={15}
              style={{ height: '100%', width: '100%' }}
            >
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />

              <MapBoundsUpdater corners={normalizedCorners} />

              {/* Draw markers for each corner */}
              {corners.map((corner, index) => (
                <Marker key={index} position={[corner.lat, corner.lng]}>
                  <Popup>
                    <div className="text-sm">
                      <div className="font-semibold">Corner {index + 1}</div>
                      <div className="text-muted-foreground">
                        Lat: {corner.lat.toFixed(6)}
                        <br />
                        Lng: {corner.lng.toFixed(6)}
                      </div>
                    </div>
                  </Popup>
                </Marker>
              ))}

              {/* Draw polygon if we have at least 3 corners */}
              {corners.length >= 3 && (
                <Polygon
                  positions={polygonPositions}
                  pathOptions={{
                    color: validation?.valid ? '#3b82f6' : '#ef4444',
                    fillColor: validation?.valid ? '#3b82f6' : '#ef4444',
                    fillOpacity: 0.2,
                  }}
                />
              )}

              {/* Live GPS position marker and accuracy circle */}
              {geo.latitude && geo.longitude && (
                <>
                  <Marker position={[geo.latitude, geo.longitude]}>
                    <Popup>
                      <div className="text-sm">
                        <div className="font-semibold">You are here</div>
                        <div className="text-muted-foreground">
                          Lat: {geo.latitude.toFixed(6)}
                          <br />
                          Lng: {geo.longitude.toFixed(6)}
                        </div>
                        {geo.accuracy && <div className="text-muted-foreground">Accuracy: ±{Math.round(geo.accuracy)}m</div>}
                      </div>
                    </Popup>
                  </Marker>
                </>
              )}
            </MapContainer>
          </div>
        </div>
      )}

      {/* Instructions */}
      <div className="rounded-lg bg-muted p-4 text-sm text-muted-foreground">
        {method === 'gps' ? (
          <div>
            <strong>GPS Capture Instructions:</strong>
            <ol className="mt-2 list-inside list-decimal space-y-1">
              <li>Add a corner for each boundary point</li>
              <li>Stand at the physical location of each corner</li>
              <li>Click "Capture Corner" to record GPS coordinates</li>
              <li>Minimum 3 corners required (4+ recommended)</li>
            </ol>
          </div>
        ) : (
          <div>
            <strong>Manual Entry Instructions:</strong>
            <ol className="mt-2 list-inside list-decimal space-y-1">
              <li>Add corners and enter latitude/longitude values</li>
              <li>Latitude: -90 to 90 (South to North)</li>
              <li>Longitude: -180 to 180 (West to East)</li>
              <li>Minimum 3 corners required (4+ recommended)</li>
            </ol>
          </div>
        )}
      </div>
    </div>
  )
}
