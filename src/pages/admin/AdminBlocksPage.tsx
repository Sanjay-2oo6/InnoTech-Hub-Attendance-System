/**
 * Volunteer Blocks — administrator management page (Phase 2).
 *
 * Lists blocked volunteers per API_contract.md → Volunteer Blocking:
 *   - GET /blocks                      (filters: status, volunteer_id)
 *   - GET /blocks/{blockId}            (detail)
 *   - POST /blocks/{blockId}/remove    (admin lift-block with reason)
 *
 * Removing a block requires a `reason` string per the contract.
 */

import { useMemo, useState } from 'react'
import { AlertCircle, Loader2, ShieldOff } from 'lucide-react'
import { useBlockDetail, useBlocks, useRemoveBlock } from '@/hooks/use-blocks'
import { PageHeader } from '@/pages/PageHeader'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import type { BlockFilters, BlockStatus } from '@/types/blocks'

const STATUS_OPTIONS: BlockStatus[] = ['ACTIVE', 'COMPLETED', 'REMOVED']

function getBlockStatusColor(status: BlockStatus | string): string {
  switch (status) {
    case 'ACTIVE':
      return 'bg-red-100 text-red-800'
    case 'COMPLETED':
      return 'bg-gray-100 text-gray-800'
    case 'REMOVED':
      return 'bg-green-100 text-green-800'
    default:
      return 'bg-gray-100 text-gray-800'
  }
}

function formatBlockDate(iso?: string): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString()
  } catch {
    return iso
  }
}

export function AdminBlocksPage() {
  const [statusFilter, setStatusFilter] = useState<'' | BlockStatus>('')
  const [volunteerIdFilter, setVolunteerIdFilter] = useState('')
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null)
  const [showRemoveDialog, setShowRemoveDialog] = useState(false)
  const [removalReason, setRemovalReason] = useState('')

  const filters = useMemo<BlockFilters | undefined>(() => {
    const f: BlockFilters = {}
    if (statusFilter) f.status = statusFilter
    if (volunteerIdFilter.trim()) f.volunteer_id = volunteerIdFilter.trim()
    return Object.keys(f).length ? f : undefined
  }, [statusFilter, volunteerIdFilter])

  const blocksQuery = useBlocks(filters)
  const detailQuery = useBlockDetail(selectedBlockId ?? undefined)
  const removeBlock = useRemoveBlock()

  const blocks = blocksQuery.data ?? []
  const detail = detailQuery.data

  function openDetail(blockId: string) {
    setSelectedBlockId(blockId)
  }

  function closeDetail() {
    setSelectedBlockId(null)
    setShowRemoveDialog(false)
    setRemovalReason('')
    removeBlock.reset()
  }

  async function handleConfirmRemove() {
    if (!selectedBlockId || !removalReason.trim()) return
    try {
      await removeBlock.mutateAsync({
        blockId: selectedBlockId,
        payload: { reason: removalReason.trim() },
      })
      closeDetail()
    } catch {
      // Error surfaced inline via removeBlock.isError.
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Volunteer blocks"
        description="Review active, completed, and removed volunteer blocks. Administrators can lift an active block."
      />

      {/* Filters */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Filters</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="blocks-status">Status</Label>
              <Select
                value={statusFilter}
                onValueChange={(value) => setStatusFilter(value as '' | BlockStatus)}
              >
                <SelectTrigger id="blocks-status">
                  <SelectValue placeholder="All statuses" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="">All statuses</SelectItem>
                  {STATUS_OPTIONS.map((s) => (
                    <SelectItem key={s} value={s}>
                      {s}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="blocks-volunteer">Volunteer ID</Label>
              <Input
                id="blocks-volunteer"
                placeholder="Filter by volunteer ID"
                value={volunteerIdFilter}
                onChange={(e) => setVolunteerIdFilter(e.target.value)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* List */}
      {blocksQuery.isLoading && (
        <div className="flex items-center gap-2 text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading blocks…
        </div>
      )}

      {blocksQuery.isError && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription>Failed to load blocks. Please try again.</AlertDescription>
        </Alert>
      )}

      {!blocksQuery.isLoading && !blocksQuery.isError && blocks.length === 0 && (
        <div className="rounded-lg border border-dashed p-12 text-center">
          <ShieldOff className="mx-auto mb-3 h-8 w-8 text-muted-foreground" aria-hidden="true" />
          <p className="text-sm text-muted-foreground">No blocks match the current filters.</p>
        </div>
      )}

      {!blocksQuery.isLoading && !blocksQuery.isError && blocks.length > 0 && (
        <ul className="space-y-3">
          {blocks.map((b) => (
            <li key={b.block_id}>
              <Card>
                <CardContent className="flex flex-col gap-3 py-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-medium">Volunteer {b.volunteer_id}</p>
                      <Badge className={getBlockStatusColor(b.status)}>{b.status}</Badge>
                      {typeof b.blocked_events_remaining === 'number' && (
                        <Badge variant="outline">
                          {b.blocked_events_remaining} event
                          {b.blocked_events_remaining === 1 ? '' : 's'} remaining
                        </Badge>
                      )}
                    </div>
                    {b.reason && (
                      <p className="mt-1 text-sm">{b.reason}</p>
                    )}
                    {b.blocked_since && (
                      <p className="mt-1 text-xs text-muted-foreground">
                        Blocked since {formatBlockDate(b.blocked_since)}
                      </p>
                    )}
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => openDetail(b.block_id)}
                  >
                    View
                  </Button>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}

      {/* Detail / Remove dialog */}
      {selectedBlockId && (
        <div className="fixed inset-0 z-50 !m-0 flex items-center justify-center bg-black/50 p-4">
          <Card className="w-full max-w-lg">
            <CardHeader>
              <CardTitle>Block detail</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {detailQuery.isLoading && (
                <div className="flex items-center gap-2 text-muted-foreground">
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Loading…
                </div>
              )}
              {detailQuery.isError && (
                <Alert variant="destructive">
                  <AlertCircle className="h-4 w-4" aria-hidden="true" />
                  <AlertDescription>Failed to load block detail.</AlertDescription>
                </Alert>
              )}
              {detail && (
                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between gap-4">
                    <dt className="text-muted-foreground">Block ID</dt>
                    <dd className="break-all font-mono text-xs">{detail.block_id}</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-muted-foreground">Volunteer ID</dt>
                    <dd className="break-all font-mono text-xs">{detail.volunteer_id}</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-muted-foreground">Status</dt>
                    <dd>
                      <Badge className={getBlockStatusColor(detail.status)}>{detail.status}</Badge>
                    </dd>
                  </div>
                  {detail.reason && (
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted-foreground">Reason</dt>
                      <dd className="text-right">{detail.reason}</dd>
                    </div>
                  )}
                  {typeof detail.blocked_events_remaining === 'number' && (
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted-foreground">Events remaining</dt>
                      <dd>{detail.blocked_events_remaining}</dd>
                    </div>
                  )}
                  {detail.blocked_since && (
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted-foreground">Blocked since</dt>
                      <dd>{formatBlockDate(detail.blocked_since)}</dd>
                    </div>
                  )}
                  {detail.removed_at && (
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted-foreground">Removed at</dt>
                      <dd>{formatBlockDate(detail.removed_at)}</dd>
                    </div>
                  )}
                  {detail.removal_reason && (
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted-foreground">Removal reason</dt>
                      <dd className="text-right">{detail.removal_reason}</dd>
                    </div>
                  )}
                </dl>
              )}

              {removeBlock.isError && (
                <Alert variant="destructive">
                  <AlertCircle className="h-4 w-4" aria-hidden="true" />
                  <AlertDescription>
                    {removeBlock.error?.message ?? 'Failed to remove block.'}
                  </AlertDescription>
                </Alert>
              )}

              {showRemoveDialog && detail?.status === 'ACTIVE' && (
                <div className="space-y-2 border-t pt-4">
                  <Label htmlFor="removal-reason">Reason for removal</Label>
                  <Textarea
                    id="removal-reason"
                    value={removalReason}
                    onChange={(e) => setRemovalReason(e.target.value)}
                    placeholder="Administrative review completed."
                    rows={3}
                  />
                </div>
              )}
            </CardContent>
            <CardContent className="flex justify-end gap-2 border-t pt-4">
              <Button variant="outline" onClick={closeDetail}>
                Close
              </Button>
              {detail?.status === 'ACTIVE' && !showRemoveDialog && (
                <Button
                  variant="destructive"
                  onClick={() => setShowRemoveDialog(true)}
                >
                  Remove block
                </Button>
              )}
              {showRemoveDialog && detail?.status === 'ACTIVE' && (
                <Button
                  onClick={handleConfirmRemove}
                  disabled={!removalReason.trim() || removeBlock.isPending}
                  className="gap-2"
                >
                  {removeBlock.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                  Confirm remove
                </Button>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
