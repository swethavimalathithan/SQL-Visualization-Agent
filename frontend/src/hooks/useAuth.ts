import { useMutation, useQuery } from '@tanstack/react-query'
import api from '@/services/api'
import { useAuthStore } from '@/stores/authStore'
import type { TokenResponse, User } from '@/types/api'

interface LoginCredentials {
  email: string
  password: string
}

interface RegisterData {
  email: string
  password: string
  full_name: string
}

export function useLogin() {
  const { setTokens, setUser } = useAuthStore()

  return useMutation({
    mutationFn: async (credentials: LoginCredentials) => {
      const response = await api.post<TokenResponse>('/auth/login', credentials)
      return response.data
    },
    onSuccess: async (data) => {
      setTokens(data.access_token, data.refresh_token)
      // Fetch user info
      const userResponse = await api.get<User>('/auth/me')
      setUser(userResponse.data)
    },
  })
}

export function useRegister() {
  return useMutation({
    mutationFn: async (data: RegisterData) => {
      const response = await api.post<User>('/auth/register', data)
      return response.data
    },
  })
}

export function useCurrentUser() {
  const { isAuthenticated } = useAuthStore()

  return useQuery({
    queryKey: ['currentUser'],
    queryFn: async () => {
      const response = await api.get<User>('/auth/me')
      return response.data
    },
    enabled: isAuthenticated,
  })
}

export function useLogout() {
  const { logout } = useAuthStore()

  return () => {
    logout()
  }
}
