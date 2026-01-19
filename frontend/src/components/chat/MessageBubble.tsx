import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism'
import { User, Bot, Loader2 } from 'lucide-react'
import type { ChatMessage } from '@/stores/chatStore'
import { DataTable } from '../visualization/DataTable'
import { ChartRenderer } from '../visualization/ChartRenderer'
import clsx from 'clsx'

interface MessageBubbleProps {
  message: ChatMessage
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === 'user'

  return (
    <div
      className={clsx(
        'flex gap-4',
        isUser ? 'flex-row-reverse' : 'flex-row'
      )}
    >
      {/* Avatar */}
      <div
        className={clsx(
          'flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center',
          isUser ? 'bg-blue-600' : 'bg-gray-700'
        )}
      >
        {isUser ? (
          <User className="w-5 h-5 text-white" />
        ) : (
          <Bot className="w-5 h-5 text-white" />
        )}
      </div>

      {/* Content */}
      <div
        className={clsx(
          'max-w-3xl rounded-lg px-4 py-3',
          isUser ? 'bg-blue-600 text-white' : 'bg-white shadow-sm border'
        )}
      >
        {message.isLoading ? (
          <div className="flex items-center gap-2">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Thinking...</span>
          </div>
        ) : (
          <>
            {/* Message text */}
            <p className={clsx('whitespace-pre-wrap', message.error && 'text-red-600')}>
              {message.content}
            </p>

            {/* SQL Query */}
            {message.sqlQuery && (
              <div className="mt-4">
                <p className="text-sm font-medium mb-2 text-gray-500">SQL Query:</p>
                <SyntaxHighlighter
                  language="sql"
                  style={oneDark}
                  customStyle={{
                    borderRadius: '0.5rem',
                    fontSize: '0.875rem',
                  }}
                >
                  {message.sqlQuery}
                </SyntaxHighlighter>
              </div>
            )}

            {/* Results Table */}
            {message.results && message.results.rows.length > 0 && (
              <div className="mt-4">
                <p className="text-sm font-medium mb-2 text-gray-500">
                  Results ({message.results.row_count} rows
                  {message.results.was_truncated && ' - truncated'}):
                </p>
                <DataTable
                  columns={message.results.columns}
                  rows={message.results.rows}
                />
              </div>
            )}

            {/* Visualization */}
            {message.visualization && (
              <div className="mt-4">
                <p className="text-sm font-medium mb-2 text-gray-500">Visualization:</p>
                <ChartRenderer spec={message.visualization} />
              </div>
            )}

            {/* Suggestions */}
            {message.suggestions && message.suggestions.length > 0 && (
              <div className="mt-4">
                <p className="text-sm font-medium mb-2 text-gray-500">
                  Follow-up suggestions:
                </p>
                <div className="flex flex-wrap gap-2">
                  {message.suggestions.map((suggestion, idx) => (
                    <span
                      key={idx}
                      className="inline-block px-3 py-1 bg-gray-100 text-gray-700 text-sm rounded-full"
                    >
                      {suggestion}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
