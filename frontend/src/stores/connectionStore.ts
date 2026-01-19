import { create } from 'zustand'
import type { Connection } from '@/types/api'

interface ConnectionState {
  connections: Connection[]
  activeConnection: Connection | null
  setConnections: (connections: Connection[]) => void
  setActiveConnection: (connection: Connection | null) => void
  addConnection: (connection: Connection) => void
  removeConnection: (id: string) => void
}

export const useConnectionStore = create<ConnectionState>((set) => ({
  connections: [],
  activeConnection: null,

  setConnections: (connections) => set({ connections }),

  setActiveConnection: (connection) => set({ activeConnection: connection }),

  addConnection: (connection) =>
    set((state) => ({ connections: [...state.connections, connection] })),

  removeConnection: (id) =>
    set((state) => ({
      connections: state.connections.filter((c) => c.id !== id),
      activeConnection:
        state.activeConnection?.id === id ? null : state.activeConnection,
    })),
}))
