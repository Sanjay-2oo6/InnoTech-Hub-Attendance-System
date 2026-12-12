/**
 * Users — administrators add members, edit their details and reset passwords.
 * Administrator accounts are listed but cannot be edited here.
 */

import { useState } from 'react'
import { AlertCircle, Loader2, Pencil, UserPlus } from 'lucide-react'
import { MemberFormDialog } from '@/components/users/MemberFormDialog'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { useUsers } from '@/hooks/use-users'
import { PageHeader } from '@/pages/PageHeader'
import type { ManagedUser } from '@/types/user'

export function AdminUsersPage() {
  const usersQuery = useUsers()
  const [search, setSearch] = useState('')
  /** null = closed, 'new' = adding, otherwise the member being edited. */
  const [editing, setEditing] = useState<ManagedUser | 'new' | null>(null)

  const users = usersQuery.data ?? []
  const term = search.trim().toLowerCase()
  const shown = users.filter((user) =>
    `${user.full_name} ${user.email}`.toLowerCase().includes(term),
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Users"
        description="Add members and manage their accounts."
        actions={
          <Button onClick={() => setEditing('new')}>
            <UserPlus className="mr-2 h-4 w-4" aria-hidden="true" />
            Add member
          </Button>
        }
      />

      <Input
        type="search"
        aria-label="Search users"
        placeholder="Search by name or email"
        autoComplete="off"
        className="max-w-sm"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />

      {usersQuery.isLoading && (
        <div className="flex items-center gap-2 text-muted-foreground" role="status">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading users…
        </div>
      )}

      {usersQuery.isError && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <AlertDescription>{usersQuery.error.message}</AlertDescription>
        </Alert>
      )}

      {usersQuery.isSuccess && (
        <Card>
          <ul className="divide-y">
            {shown.map((user) => (
              <li key={user.id} className="flex items-center justify-between gap-4 p-4">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium">{user.full_name}</p>
                    <Badge variant={user.role === 'admin' ? 'default' : 'outline'}>
                      {user.role === 'admin' ? 'Admin' : 'Member'}
                    </Badge>
                  </div>
                  <p className="truncate text-sm text-muted-foreground">{user.email}</p>
                </div>
                {user.role === 'member' && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setEditing(user)}
                    aria-label={`Edit ${user.full_name}`}
                  >
                    <Pencil className="h-4 w-4 sm:mr-2" aria-hidden="true" />
                    <span className="hidden sm:inline">Edit</span>
                  </Button>
                )}
              </li>
            ))}
            {shown.length === 0 && (
              <li className="p-8 text-center text-sm text-muted-foreground">
                No users match your search.
              </li>
            )}
          </ul>
        </Card>
      )}

      {editing && (
        <MemberFormDialog
          member={editing === 'new' ? undefined : editing}
          onClose={() => setEditing(null)}
        />
      )}
    </div>
  )
}
