import { useState } from 'react'
import { ConnectionForm } from '@/components/connection/ConnectionForm'
import { ConnectionList } from '@/components/connection/ConnectionList'
import { Plus, X } from 'lucide-react'

export function ConnectionsPage() {
  const [showForm, setShowForm] = useState(false)

  return (
    <div className="p-8">
      <div className="max-w-4xl mx-auto">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Database Connections</h1>
            <p className="text-gray-500">Manage your database connections</p>
          </div>
          <button
            onClick={() => setShowForm(!showForm)}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            {showForm ? (
              <>
                <X className="w-4 h-4" />
                Cancel
              </>
            ) : (
              <>
                <Plus className="w-4 h-4" />
                Add Connection
              </>
            )}
          </button>
        </div>

        {showForm && (
          <div className="mb-8 p-6 bg-white rounded-lg shadow-sm border">
            <h2 className="text-lg font-semibold mb-4">New Connection</h2>
            <ConnectionForm onSuccess={() => setShowForm(false)} />
          </div>
        )}

        <div className="bg-white rounded-lg shadow-sm border">
          <ConnectionList />
        </div>
      </div>
    </div>
  )
}
