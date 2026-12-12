import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ToastProvider } from '@/components/ui/toast'
import { usersService } from '@/services/users-service'
import type { ManagedUser } from '@/types/user'
import { AdminUsersPage } from './AdminUsersPage'

vi.mock('@/services/users-service')
const service = vi.mocked(usersService)

const ADMIN: ManagedUser = {
  id: 'a1', full_name: 'Asha Admin', email: 'asha@example.com', role: 'admin', created_at: '2026-01-01',
}
const MEMBER: ManagedUser = {
  id: 'm1', full_name: 'Mani Member', email: 'mani@example.com', role: 'member', created_at: '2026-01-01',
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <AdminUsersPage />
      </ToastProvider>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

beforeEach(() => {
  vi.resetAllMocks()
  service.list.mockResolvedValue([ADMIN, MEMBER])
})

describe('AdminUsersPage', () => {
  it('lists everyone but only offers editing for members', async () => {
    const user = renderPage()
    expect(await screen.findByText('Asha Admin')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Edit Mani Member' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Edit Asha Admin' })).not.toBeInTheDocument()

    await user.type(screen.getByLabelText('Search users'), 'MANI')
    expect(screen.queryByText('Asha Admin')).not.toBeInTheDocument()
  })

  it('validates and then creates a member', async () => {
    service.createMember.mockResolvedValue({ ...MEMBER, full_name: 'New Person' })
    const user = renderPage()
    await user.click(screen.getByRole('button', { name: 'Add member' }))
    const dialog = within(screen.getByRole('dialog'))

    await user.type(dialog.getByLabelText('Full name'), 'New Person')
    await user.type(dialog.getByLabelText('Email'), 'new@example.com')
    await user.type(dialog.getByLabelText('Temporary password'), 'short')
    await user.click(dialog.getByRole('button', { name: 'Add member' }))
    expect(await dialog.findByText('Use at least 8 characters.')).toBeInTheDocument()
    expect(service.createMember).not.toHaveBeenCalled()

    await user.type(dialog.getByLabelText('Temporary password'), '-but-longer')
    await user.click(dialog.getByRole('button', { name: 'Add member' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(service.createMember).toHaveBeenCalledWith({
      full_name: 'New Person', email: 'new@example.com', password: 'short-but-longer',
    })
  })

  it('keeps the dialog open and shows why a save failed', async () => {
    service.updateMember.mockRejectedValue({
      code: 'EMAIL_ALREADY_EXISTS', message: 'An account with this email already exists.', status: 409,
    })
    const user = renderPage()
    await user.click(await screen.findByRole('button', { name: 'Edit Mani Member' }))
    await user.click(screen.getByRole('button', { name: 'Save changes' }))

    expect(await screen.findByText('An account with this email already exists.')).toBeInTheDocument()
    // A blank password must not be sent: it means "keep the current one".
    expect(service.updateMember).toHaveBeenCalledWith('m1', {
      full_name: 'Mani Member', email: 'mani@example.com',
    })
  })
})
