import { z } from 'zod'

/** Mirrors backend/app/schemas/user.py; the backend remains the authority. */
const newPassword = z
  .string()
  .min(8, 'Use at least 8 characters.')
  .max(128, 'Use at most 128 characters.')

export const createMemberSchema = z.object({
  full_name: z.string().trim().min(1, 'Name is required.').max(255, 'Name is too long.'),
  email: z.string().trim().min(1, 'Email is required.').email('Enter a valid email address.'),
  password: newPassword,
})

/** When editing, a blank password means "keep the current one". */
export const editMemberSchema = createMemberSchema.extend({
  password: newPassword.or(z.literal('')),
})

export type MemberFormValues = z.infer<typeof editMemberSchema>

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, 'Enter your current password.'),
    new_password: newPassword,
    confirm_password: z.string().min(1, 'Enter the new password again.'),
  })
  .refine((values) => values.new_password === values.confirm_password, {
    path: ['confirm_password'],
    message: 'The passwords do not match.',
  })

export type ChangePasswordFormValues = z.infer<typeof changePasswordSchema>
