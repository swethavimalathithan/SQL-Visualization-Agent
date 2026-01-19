import { useMutation } from '@tanstack/react-query'
import api from '@/services/api'
import { useChatStore, type ChatMessage } from '@/stores/chatStore'
import type { ChatResponse } from '@/types/api'

interface SendMessageData {
  message: string
  connection_id: string
  session_id?: string
}

export function useSendMessage() {
  const { sessionId, addMessage, updateMessage, setSessionId, setLoading } =
    useChatStore()

  return useMutation({
    mutationFn: async (data: SendMessageData) => {
      const messageId = `msg-${Date.now()}`

      // Add user message
      const userMessage: ChatMessage = {
        id: `user-${messageId}`,
        role: 'user',
        content: data.message,
        timestamp: new Date(),
      }
      addMessage(userMessage)

      // Add placeholder for assistant
      const assistantMessageId = `assistant-${messageId}`
      const assistantMessage: ChatMessage = {
        id: assistantMessageId,
        role: 'assistant',
        content: '',
        timestamp: new Date(),
        isLoading: true,
      }
      addMessage(assistantMessage)

      setLoading(true)

      const response = await api.post<ChatResponse>('/chat', {
        message: data.message,
        connection_id: data.connection_id,
        session_id: data.session_id || sessionId,
      })

      return { response: response.data, assistantMessageId }
    },
    onSuccess: ({ response, assistantMessageId }) => {
      setSessionId(response.session_id)
      updateMessage(assistantMessageId, {
        content: response.message,
        sqlQuery: response.sql_query || undefined,
        results: response.results || undefined,
        visualization: response.visualization || undefined,
        suggestions: response.suggestions,
        isLoading: false,
        error: response.error || undefined,
      })
      setLoading(false)
    },
    onError: (error, _, context) => {
      setLoading(false)
      // Update the assistant message with error
      const messages = useChatStore.getState().messages
      const lastAssistant = messages.filter((m) => m.role === 'assistant').pop()
      if (lastAssistant) {
        updateMessage(lastAssistant.id, {
          isLoading: false,
          error: error instanceof Error ? error.message : 'An error occurred',
          content: 'Sorry, something went wrong. Please try again.',
        })
      }
    },
  })
}
