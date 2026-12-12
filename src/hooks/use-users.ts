import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { usersService } from '@/services/users-service'
import type { ApiError } from '@/types/api'
import type {
  ChangePasswordRequest,
  CreateMemberRequest,
  ManagedUser,
  UpdateMemberRequest,
} from '@/types/user'

const usersKey = ['users'] as const

/** GET /users — all accounts (admin). */
export function useUsers() {
  return useQuery<ManagedUser[], ApiError>({
    queryKey: usersKey,
    queryFn: () => usersService.list(),
  })
}

/** Create a member, or update one when `id` is given. */
export function useSaveMember() {
  const queryClient = useQueryClient()
  return useMutation<
    ManagedUser,
    ApiError,
    { id: string; payload: UpdateMemberRequest } | { id?: undefined; payload: CreateMemberRequest }
  >({
    mutationFn: (request) =>
      request.id
        ? usersService.updateMember(request.id, request.payload)
        : usersService.createMember(request.payload as CreateMemberRequest),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: usersKey }),
  })
}

/** Change the signed-in user's own password. */
export function useChangePassword() {
  return useMutation<void, ApiError, ChangePasswordRequest>({
    mutationFn: (payload) => usersService.changePassword(payload),
  })
}
