/**
 * Bulk Assignment Dialog — Phase 3 Milestone 13
 *
 * Admins select members and assign them to an activity. The backend assigns
 * the whole selection or none of it, so a refusal leaves the selection in place
 * with the reason shown.
 *
 * A single-member selection is the "individual assignment" path.
 */

import { useEffect, useMemo, useState } from 'react'
import { AlertCircle, AlertTriangle, Check, Users } from 'lucide-react'
import { useAssignMembers } from '@/hooks/use-activity-management'
import { isApiError } from '@/lib/api'
import type { Assignment } from '@/types/activity'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Input } from '@/components/ui/input'

interface BulkAssignmentDialogProps {
  activityId: string
  activityTitle: string
  existingAssignments: Assignment[] | undefined
  availableMembers: Array<{ id: string; name: string; email: string }>
  onClose: () => void
  onSuccess: () => void
}

type Step = 'select' | 'confirm'

export function BulkAssignmentDialog({
  activityId,
  activityTitle,
  existingAssignments = [],
  availableMembers,
  onClose,
  onSuccess,
}: BulkAssignmentDialogProps) {
  const [selectedMembers, setSelectedMembers] = useState<string[]>([])
  const [searchTerm, setSearchTerm] = useState('')
  const [step, setStep] = useState<Step>('select')
  const assignMutation = useAssignMembers(activityId)

  // Escape closes the dialog (unless a request is in flight).
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape' && !assignMutation.isPending) onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose, assignMutation.isPending])

  const assignedMemberIds = useMemo(
    () => new Set(existingAssignments.map((a) => a.assigned_to_user_id)),
    [existingAssignments],
  )

  // Eligible = not already assigned, matching the search.
  const filteredMembers = useMemo(
    () =>
      availableMembers.filter(
        (member) =>
          !assignedMemberIds.has(member.id) &&
          (member.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
            member.email.toLowerCase().includes(searchTerm.toLowerCase())),
      ),
    [availableMembers, assignedMemberIds, searchTerm],
  )

  const memberById = useMemo(
    () => new Map(availableMembers.map((m) => [m.id, m])),
    [availableMembers],
  )
  const selectedMembersData = selectedMembers
    .map((id) => memberById.get(id))
    .filter((m): m is { id: string; name: string; email: string } => Boolean(m))

  function toggleMember(memberId: string) {
    setSelectedMembers((prev) =>
      prev.includes(memberId) ? prev.filter((id) => id !== memberId) : [...prev, memberId],
    )
  }

  function toggleSelectAll() {
    setSelectedMembers(
      selectedMembers.length === filteredMembers.length ? [] : filteredMembers.map((m) => m.id),
    )
  }

  function handleAssign() {
    assignMutation.mutate(selectedMembers, { onSuccess })
  }

  return (
    <div
      className="fixed inset-0 z-50 !m-0 flex items-center justify-center bg-foreground/40 p-4"
      onClick={() => !assignMutation.isPending && onClose()}
    >
      <Card
        role="dialog"
        aria-modal="true"
        aria-labelledby="bulk-assign-title"
        className="max-h-[90vh] w-full max-w-2xl overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <CardHeader>
          <CardTitle id="bulk-assign-title" className="flex items-center gap-2">
            <Users className="h-5 w-5" aria-hidden="true" />
            Assign members to {activityTitle}
          </CardTitle>
        </CardHeader>

        <CardContent className="space-y-4">
          {/* A total failure (network / 500), distinct from per-member conflicts. */}
          {assignMutation.isError && (
            <Alert variant="destructive">
              <AlertCircle className="h-4 w-4" aria-hidden="true" />
              <AlertDescription>
                {isApiError(assignMutation.error)
                  ? assignMutation.error.message
                  : 'The assignment request failed. Please try again.'}
              </AlertDescription>
            </Alert>
          )}

          {step === 'confirm' ? (
            <>
              <Alert>
                <AlertCircle className="h-4 w-4" aria-hidden="true" />
                <AlertDescription>
                  Assign {selectedMembers.length} member{selectedMembers.length !== 1 ? 's' : ''} to
                  this activity?
                </AlertDescription>
              </Alert>

              <div className="max-h-40 overflow-y-auto">
                <p className="mb-2 text-sm font-medium">Selected members:</p>
                <ul className="space-y-1">
                  {selectedMembersData.map((member) => (
                    <li
                      key={member.id}
                      className="flex items-center gap-2 rounded bg-muted p-2 text-sm"
                    >
                      <Check className="h-4 w-4 text-success" aria-hidden="true" />
                      <span>
                        {member.name} ({member.email})
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="flex justify-end gap-2">
                <Button
                  variant="outline"
                  onClick={() => setStep('select')}
                  disabled={assignMutation.isPending}
                >
                  Back
                </Button>
                <Button onClick={handleAssign} disabled={assignMutation.isPending} loading={assignMutation.isPending}>
                  Confirm assignment
                </Button>
              </div>
            </>
          ) : (
            <>
              {existingAssignments.length > 0 && (
                <Alert>
                  <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                  <AlertDescription>
                    {existingAssignments.length} member{existingAssignments.length !== 1 ? 's' : ''}{' '}
                    already assigned. They are not shown below.
                  </AlertDescription>
                </Alert>
              )}

              <div className="space-y-1.5">
                <label htmlFor="member-search" className="block text-sm font-medium">
                  Search members
                </label>
                <Input
                  id="member-search"
                  type="search"
                  placeholder="Search by name or email…"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                />
              </div>

              <div>
                <div className="mb-2 flex items-center justify-between">
                  <p className="text-sm font-medium">Eligible members ({filteredMembers.length})</p>
                  {filteredMembers.length > 0 && (
                    <Button size="sm" variant="outline" onClick={toggleSelectAll}>
                      {selectedMembers.length === filteredMembers.length ? 'Deselect all' : 'Select all'}
                    </Button>
                  )}
                </div>

                <div className="max-h-64 overflow-y-auto rounded-lg border">
                  {filteredMembers.length === 0 ? (
                    <div className="p-4 text-center text-sm text-muted-foreground">
                      {searchTerm
                        ? 'No members match this search.'
                        : availableMembers.length > 0
                          ? 'All members are already assigned.'
                          : 'There are no members yet. Add them on the Users page.'}
                    </div>
                  ) : (
                    <div className="divide-y">
                      {filteredMembers.map((member) => (
                        <label
                          key={member.id}
                          className="flex cursor-pointer items-center gap-3 p-3 hover:bg-muted"
                        >
                          <input
                            type="checkbox"
                            checked={selectedMembers.includes(member.id)}
                            onChange={() => toggleMember(member.id)}
                            className="h-4 w-4"
                          />
                          <div className="flex-1">
                            <p className="text-sm font-medium">{member.name}</p>
                            <p className="text-xs text-muted-foreground">{member.email}</p>
                          </div>
                        </label>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              <div className="flex items-center justify-between pt-2">
                <p className="text-sm font-medium" role="status" aria-live="polite">
                  {selectedMembers.length} member{selectedMembers.length !== 1 ? 's' : ''} selected
                </p>
                <div className="flex gap-2">
                  <Button variant="outline" onClick={onClose}>
                    Cancel
                  </Button>
                  <Button onClick={() => setStep('confirm')} disabled={selectedMembers.length === 0}>
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
