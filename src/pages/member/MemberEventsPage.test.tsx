import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { ToastProvider } from '@/components/ui/toast'
import type { AttendanceHistoryItem } from '@/types/attendance'
import { MemberEventsPage } from './MemberEventsPage'

const history = vi.hoisted(() => ({ records: [] as AttendanceHistoryItem[] }))
const checkOut = vi.hoisted(() => vi.fn())
const captureLocation = vi.hoisted(() => vi.fn())

const hour = 3_600_000
const session = {
  id: 's1',
  title: 'Robotics workshop',
  status: 'open',
  date: new Date().toISOString(),
  start_time: new Date(Date.now() - hour).toISOString(),
  end_time: new Date(Date.now() + hour).toISOString(),
}

vi.mock('@/hooks/use-events', () => ({
  useEvents: () => ({ data: [session], isPending: false, isError: false }),
}))
vi.mock('@/hooks/use-attendance', () => ({
  useAttendanceHistory: () => ({ data: history.records }),
  useCheckOut: () => ({ mutateAsync: checkOut }),
}))
vi.mock('@/hooks/use-geolocation', () => ({ useGeolocation: () => ({ captureLocation }) }))

const record: AttendanceHistoryItem = {
  id: 'att1',
  session_id: 's1',
  session_title: 'Robotics workshop',
  check_in_time: session.start_time,
  check_out_time: null,
  checked_out: false,
  final_status: 'present',
}

function Where() {
  const { pathname, search } = useLocation()
  return <p data-testid="where">{pathname + search}</p>
}

function setup(records: AttendanceHistoryItem[]) {
  history.records = records
  render(
    <ToastProvider>
      <MemoryRouter initialEntries={['/member/events']}>
        <Routes>
          <Route path="/member/events" element={<MemberEventsPage />} />
          <Route path="*" element={<Where />} />
        </Routes>
      </MemoryRouter>
    </ToastProvider>,
  )
  return userEvent.setup()
}

describe('leaving a session from the sessions list', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
    captureLocation.mockResolvedValue({ latitude: 17.4, longitude: 78.5, accuracy: 9, error: null })
  })

  it('opens emergency leave on a device that was not used to check in', async () => {
    const user = setup([record])
    await user.click(screen.getByRole('button', { name: /request emergency leave/i }))
    expect(screen.getByTestId('where')).toHaveTextContent(
      '/member/emergency-request?attendance_id=att1&session_title=Robotics+workshop',
    )
  })

  it('checks out with the current location, only after confirming', async () => {
    checkOut.mockResolvedValue({})
    const user = setup([record])

    await user.click(screen.getByRole('button', { name: 'Check out' }))
    expect(checkOut).not.toHaveBeenCalled()

    const dialog = screen.getByRole('dialog', { name: /check out of robotics workshop/i })
    await user.click(screen.getAllByRole('button', { name: 'Check out' }).find((b) => dialog.contains(b))!)
    expect(checkOut).toHaveBeenCalledWith({
      attendanceId: 'att1',
      latitude: 17.4,
      longitude: 78.5,
      accuracy: 9,
    })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('says why check-out could not go ahead', async () => {
    captureLocation.mockResolvedValue({
      latitude: null,
      longitude: null,
      accuracy: null,
      error: 'Location permission denied.',
    })
    const user = setup([record])
    await user.click(screen.getByRole('button', { name: 'Check out' }))
    const dialog = screen.getByRole('dialog')
    await user.click(screen.getAllByRole('button', { name: 'Check out' }).find((b) => dialog.contains(b))!)

    expect(await screen.findByText('Location permission denied.')).toBeInTheDocument()
    expect(checkOut).not.toHaveBeenCalled()
  })

  it('offers neither once the member has checked out', () => {
    setup([{ ...record, checked_out: true, check_out_time: new Date().toISOString() }])
    expect(screen.getByText(/you checked out at/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /check out|emergency leave|share my location/i })).toBeNull()
  })
})
