import { AlertCircle, MapPin, Radio } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { usePresenceHeartbeat } from '@/hooks/use-presence-heartbeat'
import { formatReportingInterval } from '@/lib/attendance-utils'

export interface PresenceReporterProps {
  /** Attendance record returned by check-in. */
  attendanceId: string
  /** Session's configured reporting cadence, in seconds. */
  intervalSeconds?: number
  /** Stop reporting (session ended, or the member opted out). */
  enabled?: boolean
}

/**
 * Member-facing presence reporting status.
 *
 * Runs the GPS heartbeat that feeds the administrator's monitoring dashboard,
 * and — importantly — makes that visible to the person being monitored. Sending
 * someone's location on a timer without showing them it is happening, or how to
 * stop it, would be covert tracking; the check-in privacy notice promises this
 * is sampled and visible.
 */
export function PresenceReporter({
  attendanceId,
  intervalSeconds,
  enabled = true,
}: PresenceReporterProps) {
  const heartbeat = usePresenceHeartbeat({ attendanceId, intervalSeconds, enabled })

  const reporting = enabled && heartbeat.failureCount === 0

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center justify-between gap-2 text-base">
          <span className="flex items-center gap-2">
            <Radio className="h-5 w-5" aria-hidden="true" />
            Presence reporting
          </span>
          <Badge
            className={
              !enabled
                ? 'bg-slate-100 text-slate-800'
                : reporting
                  ? 'bg-green-100 text-green-800'
                  : 'bg-amber-100 text-amber-800'
            }
          >
            {!enabled ? 'Off' : reporting ? 'Active' : 'Retrying'}
          </Badge>
        </CardTitle>
      </CardHeader>

      <CardContent className="space-y-3 text-sm">
        <p className="text-muted-foreground">
          While this session is running, your device sends its location
          {intervalSeconds ? ` about every ${formatReportingInterval(intervalSeconds)}` : ''} so the
          organiser can see you are on site. Close this page or check out to stop reporting.
        </p>

        <dl className="grid grid-cols-2 gap-3">
          <div>
            <dt className="text-xs text-muted-foreground">Updates sent</dt>
            <dd className="font-medium">{heartbeat.sentCount}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Last update</dt>
            <dd className="font-medium">
              {heartbeat.lastSentAt ? heartbeat.lastSentAt.toLocaleTimeString() : '—'}
            </dd>
          </div>
        </dl>

        {/* Only nag after repeated failures: one missed beat in the field is
            normal and not worth alarming the volunteer about. */}
        {heartbeat.failureCount >= 2 && heartbeat.lastError && (
          <Alert variant="warning">
            <AlertCircle className="h-4 w-4" aria-hidden="true" />
            <AlertDescription>
              {heartbeat.lastError} Your check-in is already recorded — the organiser may just not
              see live updates.
            </AlertDescription>
          </Alert>
        )}

        <Button
          variant="outline"
          size="sm"
          onClick={heartbeat.sendNow}
          disabled={heartbeat.isSending || !enabled}
          className="w-full"
        >
          <MapPin className="mr-2 h-4 w-4" aria-hidden="true" />
          {heartbeat.isSending ? 'Sending…' : 'Send an update now'}
        </Button>
      </CardContent>
    </Card>
  )
}
