import { create } from 'zustand'
import type { ChatResponse, QueryResults, VegaLiteSpec } from '@/types/api'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
  sqlQuery?: string
  results?: QueryResults
  visualization?: VegaLiteSpec
  suggestions?: string[]
  isLoading?: boolean
  error?: string
}

interface ChatState {
  sessionId: string | null
  messages: ChatMessage[]
  isLoading: boolean
  setSessionId: (id: string | null) => void
  addMessage: (message: ChatMessage) => void
  updateMessage: (id: string, updates: Partial<ChatMessage>) => void
  clearMessages: () => void
  setLoading: (loading: boolean) => void
}

export const useChatStore = create<ChatState>((set) => ({
  sessionId: null,
  messages: [],
  isLoading: false,

  setSessionId: (id) => set({ sessionId: id }),

  addMessage: (message) =>
    set((state) => ({ messages: [...state.messages, message] })),

  updateMessage: (id, updates) =>
    set((state) => ({
      messages: state.messages.map((m) =>
        m.id === id ? { ...m, ...updates } : m
      ),
    })),

  clearMessages: () => set({ messages: [], sessionId: null }),

  setLoading: (loading) => set({ isLoading: loading }),
}))
