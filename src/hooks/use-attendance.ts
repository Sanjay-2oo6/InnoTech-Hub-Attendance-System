import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { attendanceService } from '@/services/attendance-service'
import type { AttendanceHistoryResponse, CheckOutResponse } from '@/types/attendance'

/**
 * Get member's attendance history.
 * Per contract: GET /attendance/history returns bare array of AttendanceRecord[].
 */
export function useAttendanceHistory() {
  return useQuery<AttendanceHistoryResponse>({
    queryKey: ['attendanceHistory'],
    queryFn: () => attendanceService.getAttendanceHistory(),
  })
}

/** End the member's attendance, then refresh everything that shows it. */
export function useCheckOut() {
  const queryClient = useQueryClient()
  return useMutation<
    CheckOutResponse,
    Error,
    { attendanceId: string; latitude: number; longitude: number; accuracy: number }
  >({
    mutationFn: ({ attendanceId, ...position }) =>
      attendanceService.checkOut(attendanceId, position),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ['attendanceHistory'] })
      void queryClient.invalidateQueries({ queryKey: ['currentSession'] })
    },
  })
}

/**
 * Get the member's currently active session.
 * Returns session info if checked in to an open session, otherwise null.
 */
export function useCurrentSession() {
  return useQuery({
    queryKey: ['currentSession'],
    queryFn: () => attendanceService.getCurrentSession(),
    staleTime: 5000, // Relatively fresh - check-in state doesn't change often
    gcTime: 60000,
  })
}
