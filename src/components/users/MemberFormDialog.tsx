import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { AlertCircle } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form'
import { Input } from '@/components/ui/input'
import { useToast } from '@/components/ui/toast'
import { useSaveMember } from '@/hooks/use-users'
import { createMemberSchema, editMemberSchema, type MemberFormValues } from '@/lib/validations/user'
import type { ManagedUser } from '@/types/user'

interface MemberFormDialogProps {
  /** Member to edit; omit to add a new one. */
  member?: ManagedUser
  onClose: () => void
}

/** Add a member, or edit an existing member's details and password. */
export function MemberFormDialog({ member, onClose }: MemberFormDialogProps) {
  const { toast } = useToast()
  const save = useSaveMember()

  const form = useForm<MemberFormValues>({
    resolver: zodResolver(member ? editMemberSchema : createMemberSchema),
    defaultValues: {
      full_name: member?.full_name ?? '',
      email: member?.email ?? '',
      password: '',
    },
  })

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  function onSubmit({ password, ...details }: MemberFormValues) {
    save.mutate(
      member
        ? { id: member.id, payload: password ? { ...details, password } : details }
        : { payload: { ...details, password } },
      {
        onSuccess: (saved) => {
          toast({
            variant: 'success',
            title: member ? 'Member updated' : 'Member added',
            description: member
              ? saved.full_name
              : `${saved.full_name} can now sign in with ${saved.email}.`,
          })
          onClose()
        },
      },
    )
  }

  return (
    <div className="fixed inset-0 z-50 !m-0 flex items-center justify-center bg-black/50 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="member-dialog-title"
        className="max-h-full w-full max-w-md overflow-y-auto rounded-lg border bg-card text-card-foreground shadow-lg"
      >
        <Form {...form}>
          <form onSubmit={form.handleSubmit(onSubmit)} noValidate autoComplete="off">
            <div className="border-b p-6">
              <h2 id="member-dialog-title" className="text-lg font-semibold">
                {member ? 'Edit member' : 'Add member'}
              </h2>
            </div>

            <div className="space-y-4 p-6">
              {save.isError && (
                <Alert variant="destructive">
                  <AlertCircle className="h-4 w-4" aria-hidden="true" />
                  <AlertDescription>{save.error.message}</AlertDescription>
                </Alert>
              )}

              <FormField
                control={form.control}
                name="full_name"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Full name</FormLabel>
                    <FormControl>
                      <Input autoFocus autoComplete="off" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="email"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Email</FormLabel>
                    <FormControl>
                      <Input type="email" autoComplete="off" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={form.control}
                name="password"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>{member ? 'New password (optional)' : 'Temporary password'}</FormLabel>
                    <FormControl>
                      {/* Plain text on purpose: the administrator has to pass this on. */}
                      <Input type="text" autoComplete="off" spellCheck={false} {...field} />
                    </FormControl>
                    <FormDescription>
                      {member
                        ? 'Leave blank to keep the current password. Setting one signs the member out.'
                        : 'Share this with the member. They can change it after signing in.'}
                    </FormDescription>
                    <FormMessage />
                  </FormItem>
                )}
              />
            </div>

            <div className="flex justify-end gap-2 border-t p-4">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" loading={save.isPending}>
                {member ? 'Save changes' : 'Add member'}
              </Button>
            </div>
          </form>
        </Form>
      </div>
    </div>
  )
}
