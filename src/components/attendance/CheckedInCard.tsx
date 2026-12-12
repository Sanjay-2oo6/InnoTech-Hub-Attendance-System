import { useNavigate } from 'react-router-dom'
import { CheckCircle } from 'lucide-react'
import { CheckOutButton } from '@/components/attendance/CheckOutButton'
import { PresenceReporter } from '@/components/attendance/PresenceReporter'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { emergencyRequestPath, formatAttendanceTime } from '@/lib/attendance-utils'
import type { AttendanceHistoryItem } from '@/types/attendance'

interface CheckedInCardProps {
  record: AttendanceHistoryItem
  /** The session is still running, so there is attendance left to report or end. */
  isSessionRunning: boolean
  intervalSeconds?: number
}

/**
 * What a member sees on opening check-in for a session they already joined:
 * where they stand, instead of a capture flow the backend would refuse. It also
 * resumes location sharing, which stops whenever the page is left.
 */
export function CheckedInCard({ record, isSessionRunning, intervalSeconds }: CheckedInCardProps) {
  const navigate = useNavigate()
  const isActive = isSessionRunning && !record.checked_out

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <CheckCircle className="h-5 w-5 text-success" aria-hidden="true" />
            {record.checked_out ? 'You checked out of this session' : 'You are checked in'}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-xs text-muted-foreground">Checked in at</dt>
              <dd className="font-medium">{formatAttendanceTime(record.check_in_time)}</dd>
            </div>
            {record.check_out_time && (
              <div>
                <dt className="text-xs text-muted-foreground">Checked out at</dt>
                <dd className="font-medium">{formatAttendanceTime(record.check_out_time)}</dd>
              </div>
            )}
          </dl>

          <div className="space-y-2 border-t pt-4">
            {isActive && (
              <>
                <CheckOutButton
                  attendanceId={record.id}
                  sessionTitle={record.session_title}
                  className="w-full"
                />
                <Button
                  size="sm"
                  variant="outline"
                  className="w-full"
                  onClick={() => navigate(emergencyRequestPath(record))}
                >
                  Request Emergency Leave
                </Button>
              </>
            )}
            <Button
              size="sm"
              variant={isActive ? 'ghost' : 'default'}
              className="w-full"
              onClick={() => navigate('/member/events')}
            >
              Back to sessions
            </Button>
          </div>
        </CardContent>
      </Card>

      {isActive && <PresenceReporter attendanceId={record.id} intervalSeconds={intervalSeconds} />}
    </>
  )
}
