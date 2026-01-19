import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import api from '@/services/api'
import { useConnectionStore } from '@/stores/connectionStore'
import type { Connection } from '@/types/api'

interface CreateConnectionData {
  name: string
  dialect: string
  host: string
  port: number
  database: string
  username: string
  password: string
  ssl_enabled: boolean
}

export function useConnections() {
  const { setConnections } = useConnectionStore()

  return useQuery({
    queryKey: ['connections'],
    queryFn: async () => {
      const response = await api.get<Connection[]>('/connections')
      setConnections(response.data)
      return response.data
    },
  })
}

export function useCreateConnection() {
  const queryClient = useQueryClient()
  const { addConnection } = useConnectionStore()

  return useMutation({
    mutationFn: async (data: CreateConnectionData) => {
      const response = await api.post<Connection>('/connections', data)
      return response.data
    },
    onSuccess: (data) => {
      addConnection(data)
      queryClient.invalidateQueries({ queryKey: ['connections'] })
    },
  })
}

export function useDeleteConnection() {
  const queryClient = useQueryClient()
  const { removeConnection } = useConnectionStore()

  return useMutation({
    mutationFn: async (id: string) => {
      await api.delete(`/connections/${id}`)
      return id
    },
    onSuccess: (id) => {
      removeConnection(id)
      queryClient.invalidateQueries({ queryKey: ['connections'] })
    },
  })
}

export function useTestConnection() {
  return useMutation({
    mutationFn: async (data: CreateConnectionData) => {
      const response = await api.post<{ success: boolean; error?: string }>(
        '/connections/test',
        data
      )
      return response.data
    },
  })
}
