import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { BulkAssignmentDialog } from './BulkAssignmentDialog'

const mutate = vi.fn()
const mutationState = { isPending: false, isError: false, error: null as unknown }

vi.mock('@/hooks/use-activity-management', () => ({
  useAssignMembers: () => ({
    mutate,
    get isPending() {
      return mutationState.isPending
    },
    get isError() {
      return mutationState.isError
    },
    get error() {
      return mutationState.error
    },
  }),
}))

const members = [
  { id: 'u1', name: 'Alice Smith', email: 'alice@x.c' },
  { id: 'u2', name: 'Bob Jones', email: 'bob@x.c' },
  { id: 'u3', name: 'Carla Alvarez', email: 'carla@x.c' },
]

function setup(over: Partial<React.ComponentProps<typeof BulkAssignmentDialog>> = {}) {
  const onClose = vi.fn()
  const onSuccess = vi.fn()
  render(
    <BulkAssignmentDialog
      activityId="a1"
      activityTitle="Cleanup"
      existingAssignments={[]}
      availableMembers={members}
      onClose={onClose}
      onSuccess={onSuccess}
      {...over}
    />,
  )
  return { onClose, onSuccess }
}

describe('BulkAssignmentDialog', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mutationState.isPending = false
    mutationState.isError = false
    mutationState.error = null
  })

  it('has dialog semantics with an accessible name', () => {
    setup()
    expect(screen.getByRole('dialog')).toHaveAttribute('aria-modal', 'true')
    expect(screen.getByRole('dialog')).toHaveAccessibleName(/assign members to cleanup/i)
  })

  it('excludes already-assigned members from the eligible list', () => {
    setup({
      existingAssignments: [{ assigned_to_user_id: 'u1' } as never],
    })
    expect(screen.queryByText('Alice Smith')).not.toBeInTheDocument()
    expect(screen.getByText('Bob Jones')).toBeInTheDocument()
    expect(screen.getByText(/1 member already assigned/i)).toBeInTheDocument()
  })

  it('assigns a single selected member and reports success', async () => {
    // Individual assignment = a one-member bulk selection.
    const user = userEvent.setup()
    mutate.mockImplementation((_ids, options) => options.onSuccess())
    const { onSuccess } = setup()

    await user.click(screen.getByLabelText(/Bob Jones/i))
    await user.click(screen.getByRole('button', { name: /next/i }))
    await user.click(screen.getByRole('button', { name: /confirm assignment/i }))

    expect(mutate).toHaveBeenCalledWith(['u2'], expect.anything())
    expect(onSuccess).toHaveBeenCalledTimes(1)
  })

  it('shows why the backend refused the assignment', () => {
    mutationState.isError = true
    mutationState.error = { code: 'HTTP_ERROR', message: 'Server unavailable', status: 500 }
    setup()
    expect(screen.getByText('Server unavailable')).toBeInTheDocument()
  })

  it('disables Next until at least one member is selected', async () => {
    setup()
    expect(screen.getByRole('button', { name: /^next$/i })).toBeDisabled()
  })
})
