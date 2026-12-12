import { CalendarDays } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  formatEventDate,
  formatEventTime,
  getEventStatusLabel,
  getEventStatusColor,
} from '@/lib/event-utils'
import type { EventSummary } from '@/types/event'

interface EventCardProps {
  event: EventSummary
  onView?: (event: EventSummary) => void
  onClose?: (event: EventSummary) => void
  showActions?: boolean
  isClosing?: boolean
}

/**
 * Reusable session card for lists and dashboards. Shows only the fields the
 * contract's GET /sessions list returns (title, status, date/time).
 */
export function EventCard({
  event,
  onView,
  onClose,
  showActions = false,
  isClosing = false,
}: EventCardProps) {
  return (
    <Card className="flex min-w-0 flex-col">
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-4">
          <CardTitle className="min-w-0 break-words text-lg">{event.title}</CardTitle>
          <Badge className={getEventStatusColor(event.status)}>{getEventStatusLabel(event.status)}</Badge>
        </div>
      </CardHeader>

      <CardContent className="flex-1 flex flex-col gap-4">
        <div className="space-y-1 text-sm">
          <div className="flex items-center gap-2 text-muted-foreground">
            <CalendarDays className="h-4 w-4" aria-hidden="true" />
            <span>{formatEventDate(event.date ?? event.start_time)}</span>
          </div>
          <div className="pl-6 text-xs text-muted-foreground">
            {formatEventTime(event.start_time)} – {formatEventTime(event.end_time)}
          </div>
        </div>

        {showActions && (
          <div className="mt-auto flex gap-2 border-t pt-2">
            {onView && (
              <Button variant="outline" size="sm" onClick={() => onView(event)} className="flex-1">
                View
              </Button>
            )}
            {onClose && event.status === 'open' && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => onClose(event)}
                disabled={isClosing}
                className="flex-1"
              >
                Close
              </Button>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
