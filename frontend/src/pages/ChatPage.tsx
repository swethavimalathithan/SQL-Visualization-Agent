import { ChatContainer } from '@/components/chat/ChatContainer'
import { ConnectionList } from '@/components/connection/ConnectionList'

export function ChatPage() {
  return (
    <div className="h-screen flex">
      {/* Connection Sidebar */}
      <aside className="w-80 border-r bg-white overflow-y-auto">
        <div className="p-4 border-b">
          <h2 className="font-semibold text-gray-900">Connections</h2>
          <p className="text-sm text-gray-500">Select a database to chat with</p>
        </div>
        <ConnectionList />
      </aside>

      {/* Chat Area */}
      <div className="flex-1">
        <ChatContainer />
      </div>
    </div>
  )
}
