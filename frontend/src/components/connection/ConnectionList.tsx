import { useConnections, useDeleteConnection } from '@/hooks/useConnections'
import { useConnectionStore } from '@/stores/connectionStore'
import { useChatStore } from '@/stores/chatStore'
import { Database, Trash2, Check } from 'lucide-react'
import type { Connection } from '@/types/api'
import clsx from 'clsx'

export function ConnectionList() {
  const { data: connections, isLoading } = useConnections()
  const deleteConnection = useDeleteConnection()
  const { activeConnection, setActiveConnection } = useConnectionStore()
  const { clearMessages } = useChatStore()

  const handleSelect = (connection: Connection) => {
    if (activeConnection?.id !== connection.id) {
      setActiveConnection(connection)
      clearMessages() // Clear chat when switching connections
    }
  }

  const handleDelete = (id: string, e: React.MouseEvent) => {
    e.stopPropagation()
    if (confirm('Are you sure you want to delete this connection?')) {
      deleteConnection.mutate(id)
    }
  }

  if (isLoading) {
    return <div className="text-center py-4 text-gray-500">Loading...</div>
  }

  if (!connections || connections.length === 0) {
    return (
      <div className="text-center py-8 text-gray-500">
        <Database className="mx-auto h-12 w-12 text-gray-400" />
        <p className="mt-2">No connections yet</p>
        <p className="text-sm">Add a database connection to get started</p>
      </div>
    )
  }

  return (
    <ul className="divide-y divide-gray-200">
      {connections.map((connection) => (
        <li
          key={connection.id}
          onClick={() => handleSelect(connection)}
          className={clsx(
            'p-4 cursor-pointer hover:bg-gray-50 transition-colors',
            activeConnection?.id === connection.id && 'bg-blue-50 border-l-4 border-blue-500'
          )}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Database className="h-5 w-5 text-gray-400" />
              <div>
                <h3 className="font-medium text-gray-900">{connection.name}</h3>
                <p className="text-sm text-gray-500">
                  {connection.dialect} • {connection.host}:{connection.port}/{connection.database}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {activeConnection?.id === connection.id && (
                <Check className="h-5 w-5 text-blue-500" />
              )}
              <button
                onClick={(e) => handleDelete(connection.id, e)}
                className="p-1 text-gray-400 hover:text-red-500 transition-colors"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>
        </li>
      ))}
    </ul>
  )
}
