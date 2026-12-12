import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { reportingService } from '@/services/reporting-service'
import { AdminReportingHubPage } from './AdminReportingHubPage'

vi.mock('@/services/reporting-service')

it('shows the percentage the backend sends as it is', async () => {
  vi.mocked(reportingService.events).mockResolvedValue([
    {
      event_id: 's1',
      event_name: 'Clean-up',
      registered_volunteers: 6,
      checked_in: 5,
      checked_out: 4,
      presence_rate: 96.4,
      activities_completed: 2,
    },
  ])
  render(
    <QueryClientProvider client={new QueryClient()}>
      <AdminReportingHubPage />
    </QueryClientProvider>,
  )
  expect(await screen.findByText('Clean-up')).toBeInTheDocument()
  expect(screen.getByText('96.4%')).toBeInTheDocument()
})
