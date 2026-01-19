import { Outlet, Link, useNavigate } from 'react-router-dom'
import { Database, MessageSquare, LogOut, User } from 'lucide-react'
import { useAuthStore } from '@/stores/authStore'

export function MainLayout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen flex">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-900 text-white flex flex-col">
        <div className="p-4 border-b border-gray-700">
          <h1 className="text-xl font-bold">EduBuddy</h1>
          <p className="text-sm text-gray-400">SQL Chat Assistant</p>
        </div>

        <nav className="flex-1 p-4">
          <ul className="space-y-2">
            <li>
              <Link
                to="/chat"
                className="flex items-center gap-3 px-4 py-2 rounded-lg hover:bg-gray-800 transition-colors"
              >
                <MessageSquare size={20} />
                <span>Chat</span>
              </Link>
            </li>
            <li>
              <Link
                to="/connections"
                className="flex items-center gap-3 px-4 py-2 rounded-lg hover:bg-gray-800 transition-colors"
              >
                <Database size={20} />
                <span>Connections</span>
              </Link>
            </li>
          </ul>
        </nav>

        <div className="p-4 border-t border-gray-700">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 bg-gray-700 rounded-full flex items-center justify-center">
              <User size={20} />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium truncate">{user?.full_name}</p>
              <p className="text-xs text-gray-400 truncate">{user?.email}</p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 text-sm text-gray-400 hover:text-white transition-colors"
          >
            <LogOut size={16} />
            <span>Logout</span>
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 bg-gray-50">
        <Outlet />
      </main>
    </div>
  )
}
