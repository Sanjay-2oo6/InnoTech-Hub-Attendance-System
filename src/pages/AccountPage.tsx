import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { AlertCircle } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form'
import { Input } from '@/components/ui/input'
import { useToast } from '@/components/ui/toast'
import { useAuth } from '@/hooks/use-auth'
import { useChangePassword } from '@/hooks/use-users'
import { changePasswordSchema, type ChangePasswordFormValues } from '@/lib/validations/user'
import { PageHeader } from './PageHeader'

const FIELDS = [
  { name: 'current_password', label: 'Current password', autoComplete: 'current-password' },
  { name: 'new_password', label: 'New password', autoComplete: 'new-password' },
  { name: 'confirm_password', label: 'Confirm new password', autoComplete: 'new-password' },
] as const

/** The signed-in user's own account: who they are, and changing their password. */
export function AccountPage() {
  const { user, logout } = useAuth()
  const { toast } = useToast()
  const changePassword = useChangePassword()

  const form = useForm<ChangePasswordFormValues>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: '', new_password: '', confirm_password: '' },
  })

  function onSubmit({ current_password, new_password }: ChangePasswordFormValues) {
    changePassword.mutate(
      { current_password, new_password },
      {
        onSuccess: () => {
          toast({
            variant: 'success',
            title: 'Password changed',
            description: 'Sign in again with your new password.',
          })
          // The backend has revoked every existing token, including this one.
          logout()
        },
      },
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader title="My account" description={`${user?.full_name} · ${user?.email}`} />

      <Card className="max-w-md">
        <CardHeader>
          <CardTitle className="text-lg">Change password</CardTitle>
          <CardDescription>You will be signed out on all your devices.</CardDescription>
        </CardHeader>
        <CardContent>
          <Form {...form}>
            <form className="space-y-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
              {changePassword.isError && (
                <Alert variant="destructive">
                  <AlertCircle className="h-4 w-4" aria-hidden="true" />
                  <AlertDescription>{changePassword.error.message}</AlertDescription>
                </Alert>
              )}
              {FIELDS.map(({ name, label, autoComplete }) => (
                <FormField
                  key={name}
                  control={form.control}
                  name={name}
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>{label}</FormLabel>
                      <FormControl>
                        <Input type="password" autoComplete={autoComplete} {...field} />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              ))}
              <Button type="submit" loading={changePassword.isPending}>
                Change password
              </Button>
            </form>
          </Form>
        </CardContent>
      </Card>
    </div>
  )
}
