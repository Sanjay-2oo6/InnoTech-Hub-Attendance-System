import type { User } from './auth'

/** Account row from GET /users (administrators only). */
export interface ManagedUser extends User {
  created_at: string
}

export interface CreateMemberRequest {
  full_name: string
  email: string
  password: string
}

/** Omitted fields are left unchanged. */
export type UpdateMemberRequest = Partial<CreateMemberRequest>

export interface ChangePasswordRequest {
  current_password: string
  new_password: string
}
