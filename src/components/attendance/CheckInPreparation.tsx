import { AlertCircle, Camera, Info, MapPin, ShieldCheck } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { formatReportingInterval } from '@/lib/attendance-utils'
import { formatEventDate, formatEventTime } from '@/lib/event-utils'
import type { EventDetail } from '@/types/event'

/**
 * Pre-flight screen shown before any device access is requested.
 *
 * This exists because the capture components request GPS as soon as they
 * mount. Without a gate, a volunteer's first experience of check-in was a
 * browser permission prompt with no explanation of what was being collected or
 * why. Location and a live photo are personal data, so asking for consent
 * *before* the prompt — not after — is the point of this step.
 *
 * Nothing here is a security control; the backend re-validates eligibility,
 * boundary and photo on submission.
 */
export interface CheckInPreparationProps {
  session: EventDetail
  /** False when the session is outside its check-in window. */
  canCheckIn: boolean
  onContinue: () => void
  onCancel: () => void
}

export function CheckInPreparation({
  session,
  canCheckIn,
  onContinue,
  onCancel,
}: CheckInPreparationProps) {
  return (
    <div className="space-y-4">
      {/* Eligibility — stated before anything else, so an ineligible member is
          not walked through capture only to be refused at the end. */}
      {!canCheckIn && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription>
            This session is not currently open for check-in. Check-in is available between the
            start time and the end of the grace period.
          </AlertDescription>
        </Alert>
      )}

      {/* Session information */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">{session.title}</CardTitle>
          {session.purpose && <CardDescription>{session.purpose}</CardDescription>}
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
            <Detail label="Date" value={formatEventDate(session.date ?? session.start_time)} />
            <Detail label="Starts" value={formatEventTime(session.start_time)} />
            <Detail label="Ends" value={formatEventTime(session.end_time)} />
            <Detail label="Grace period" value={`${session.grace_period_minutes} min`} />
          </dl>
        </CardContent>
      </Card>

      {/* What is required */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Info className="h-5 w-5" aria-hidden="true" />
            What you will need
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="space-y-3 text-sm">
            <Requirement
              icon={MapPin}
              title="Your current location"
              body="Captured live from this device and checked against the session boundary by the server. A saved or approximate location will not work."
            />
            <Requirement
              icon={Camera}
              title="A photo taken now"
              body="Taken with this device's camera as proof of attendance. You can retake it before submitting."
            />
            <Requirement
              icon={ShieldCheck}
              title="To be on site, within the time window"
              body={`Check-in is open from the start time until ${session.grace_period_minutes} minutes after the session ends.`}
            />
          </ul>
        </CardContent>
      </Card>

      {/* Privacy notice — deliberately before the permission prompts. */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            Before we ask for permissions
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm text-muted-foreground">
          <p>
            Continuing will ask your browser for <strong>location</strong> and{' '}
            <strong>camera</strong> access. Your device will show its own prompt — you can decline,
            and you can change your mind in your browser settings afterwards.
          </p>
          <ul className="list-disc space-y-1 pl-5">
            <li>
              Your coordinates and accuracy are captured when you check in, and sent to the
              organisation&apos;s server to verify you were on site.
            </li>
            <li>
              Your photo is taken on this device and sent with the check-in. It is not shared
              publicly.
            </li>
            <li>
              After you check in, your location keeps being sent about every{' '}
              {formatReportingInterval(session.gps_update_interval)} while that page stays open, so
              the organiser can see you are on site. It stops when you check out or close the page.
            </li>
          </ul>
          <p>
            Declining either permission means check-in cannot be completed; you can ask an
            administrator about alternatives.
          </p>
        </CardContent>
      </Card>

      <div className="space-y-2">
        <Button className="w-full" onClick={onContinue} disabled={!canCheckIn}>
          I understand — continue
        </Button>
        <Button variant="outline" className="w-full" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  )
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value}</dd>
    </div>
  )
}

function Requirement({
  icon: Icon,
  title,
  body,
}: {
  icon: typeof MapPin
  title: string
  body: string
}) {
  return (
    <li className="flex gap-3">
      <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <Icon className="h-4 w-4" aria-hidden="true" />
      </span>
      <div>
        <p className="font-medium">{title}</p>
        <p className="text-muted-foreground">{body}</p>
      </div>
    </li>
  )
}
