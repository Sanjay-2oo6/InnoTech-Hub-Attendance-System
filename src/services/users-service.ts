import { api } from '@/lib/api'
import type {
  ChangePasswordRequest,
  CreateMemberRequest,
  ManagedUser,
  UpdateMemberRequest,
} from '@/types/user'

/** User management API — per API_contract.md → User Management. */
export const usersService = {
  /** GET /users → every account, ordered by name (admin). */
  async list(): Promise<ManagedUser[]> {
    const { data } = await api.get<ManagedUser[]>('/users')
    return data
  },

  /** POST /users → create a member account (admin). */
  async createMember(payload: CreateMemberRequest): Promise<ManagedUser> {
    const { data } = await api.post<ManagedUser>('/users', payload)
    return data
  },

  /** PATCH /users/{id} → edit a member or reset their password (admin). */
  async updateMember(id: string, payload: UpdateMemberRequest): Promise<ManagedUser> {
    const { data } = await api.patch<ManagedUser>(`/users/${id}`, payload)
    return data
  },

  /** POST /auth/change-password → change the signed-in user's own password. */
  async changePassword(payload: ChangePasswordRequest): Promise<void> {
    await api.post('/auth/change-password', payload)
  },
}
