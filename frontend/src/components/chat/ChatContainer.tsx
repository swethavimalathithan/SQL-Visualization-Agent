import { useState } from 'react'
import { useChatStore } from '@/stores/chatStore'
import { useConnectionStore } from '@/stores/connectionStore'
import { useSendMessage } from '@/hooks/useChat'
import { MessageBubble } from './MessageBubble'
import { ChatInput } from './ChatInput'
import { Database, AlertCircle } from 'lucide-react'

export function ChatContainer() {
  const { messages, isLoading } = useChatStore()
  const { activeConnection } = useConnectionStore()
  const sendMessage = useSendMessage()

  const handleSendMessage = (message: string) => {
    if (!activeConnection) return

    sendMessage.mutate({
      message,
      connection_id: activeConnection.id,
    })
  }

  if (!activeConnection) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="text-center">
          <Database className="mx-auto h-12 w-12 text-gray-400" />
          <h3 className="mt-2 text-sm font-medium text-gray-900">
            No connection selected
          </h3>
          <p className="mt-1 text-sm text-gray-500">
            Select a database connection to start chatting
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="px-6 py-4 border-b bg-white">
        <div className="flex items-center gap-3">
          <Database className="h-5 w-5 text-gray-500" />
          <div>
            <h2 className="font-medium text-gray-900">{activeConnection.name}</h2>
            <p className="text-sm text-gray-500">
              {activeConnection.dialect} • {activeConnection.host}:{activeConnection.port}
            </p>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {messages.length === 0 ? (
          <div className="text-center text-gray-500 mt-8">
            <p>Start a conversation by asking a question about your data.</p>
            <p className="text-sm mt-2">
              Try: "Show me the top 10 customers by order total"
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <MessageBubble key={message.id} message={message} />
          ))
        )}
      </div>

      {/* Input */}
      <ChatInput onSend={handleSendMessage} disabled={isLoading} />
    </div>
  )
}
