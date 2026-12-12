import type { AttendanceStatus } from '@/types/attendance'

export function getAttendanceStatusLabel(status: AttendanceStatus): string {
  const labels: Record<AttendanceStatus, string> = {
    present: 'Present',
    late: 'Late',
    pending_verification: 'Pending Verification',
    rejected: 'Rejected',
  }
  return labels[status] || status
}

export function getAttendanceStatusColor(status: AttendanceStatus): string {
  const colors: Record<AttendanceStatus, string> = {
    present: 'bg-green-100 text-green-800',
    late: 'bg-yellow-100 text-yellow-800',
    pending_verification: 'bg-blue-100 text-blue-800',
    rejected: 'bg-red-100 text-red-800',
  }
  return colors[status] || 'bg-gray-100 text-gray-800'
}

export function calculateDistance(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371000
  const φ1 = (lat1 * Math.PI) / 180
  const φ2 = (lat2 * Math.PI) / 180
  const Δφ = ((lat2 - lat1) * Math.PI) / 180
  const Δλ = ((lon2 - lon1) * Math.PI) / 180
  const a =
    Math.sin(Δφ / 2) * Math.sin(Δφ / 2) + Math.cos(φ1) * Math.cos(φ2) * Math.sin(Δλ / 2) * Math.sin(Δλ / 2)
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))
  return R * c
}

export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  if (hours > 0) {
    return `${hours}h ${mins}m`
  }
  return `${mins}m`
}

export function formatAttendanceTime(isoTime: string): string {
  try {
    const date = new Date(isoTime)
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return isoTime
  }
}

/** Emergency leave form for one attendance record. */
export function emergencyRequestPath(record: { id: string; session_title: string }): string {
  const params = new URLSearchParams({
    attendance_id: record.id,
    session_title: record.session_title,
  })
  return `/member/emergency-request?${params}`
}

/** "15 seconds", "2 minutes" — how often a checked-in device reports its location. */
export function formatReportingInterval(seconds: number): string {
  if (seconds < 60) return `${seconds} seconds`
  const minutes = Math.round(seconds / 60)
  return minutes === 1 ? 'minute' : `${minutes} minutes`
}

export function isCheckInAllowed(
  sessionStartTime: string,
  sessionEndTime: string,
  gracePeriodMinutes: number = 0,
): boolean {
  const now = new Date()
  const start = new Date(sessionStartTime)
  const end = new Date(sessionEndTime)
  const endWithGrace = new Date(end.getTime() + gracePeriodMinutes * 60000)
  return now >= start && now <= endWithGrace
}

export function getCheckInStatusMessage(status: AttendanceStatus, rejectionReason?: string): string {
  switch (status) {
    case 'present':
      return 'You have checked in successfully and marked as present.'
    case 'late':
      return 'You have checked in successfully, but marked as late.'
    case 'pending_verification':
      return 'Your check-in has been received and is awaiting verification.'
    case 'rejected':
      return rejectionReason || 'Your check-in was rejected. Please contact the organizer.'
    default:
      return 'Unknown status.'
  }
}

/** The backend reports 0 for anybody inside the venue. */
export function formatVenueDistance(meters: number): string {
  return meters === 0 ? 'Inside the venue' : `${Math.round(meters)} m`
}
