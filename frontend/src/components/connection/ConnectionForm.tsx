import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useCreateConnection, useTestConnection } from '@/hooks/useConnections'
import { Loader2, CheckCircle, XCircle } from 'lucide-react'
import { useState } from 'react'

const connectionSchema = z.object({
  name: z.string().min(1, 'Name is required'),
  dialect: z.enum(['postgresql', 'mysql', 'sqlite']),
  host: z.string().min(1, 'Host is required'),
  port: z.coerce.number().min(1).max(65535),
  database: z.string().min(1, 'Database name is required'),
  username: z.string().min(1, 'Username is required'),
  password: z.string().min(1, 'Password is required'),
  ssl_enabled: z.boolean().default(false),
})

type ConnectionFormData = z.infer<typeof connectionSchema>

interface ConnectionFormProps {
  onSuccess?: () => void
}

export function ConnectionForm({ onSuccess }: ConnectionFormProps) {
  const createConnection = useCreateConnection()
  const testConnection = useTestConnection()
  const [testResult, setTestResult] = useState<{ success: boolean; error?: string } | null>(null)

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<ConnectionFormData>({
    resolver: zodResolver(connectionSchema),
    defaultValues: {
      dialect: 'postgresql',
      port: 5432,
      ssl_enabled: false,
    },
  })

  const formData = watch()

  const handleTest = async () => {
    setTestResult(null)
    try {
      const result = await testConnection.mutateAsync(formData)
      setTestResult(result)
    } catch (error) {
      setTestResult({ success: false, error: 'Connection test failed' })
    }
  }

  const onSubmit = async (data: ConnectionFormData) => {
    try {
      await createConnection.mutateAsync(data)
      onSuccess?.()
    } catch {
      // Error handled by mutation
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-gray-700">
          Connection Name
        </label>
        <input
          {...register('name')}
          className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
          placeholder="My Database"
        />
        {errors.name && (
          <p className="mt-1 text-sm text-red-600">{errors.name.message}</p>
        )}
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">
          Database Type
        </label>
        <select
          {...register('dialect')}
          className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
        >
          <option value="postgresql">PostgreSQL</option>
          <option value="mysql">MySQL</option>
          <option value="sqlite">SQLite</option>
        </select>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">Host</label>
          <input
            {...register('host')}
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
            placeholder="localhost"
          />
          {errors.host && (
            <p className="mt-1 text-sm text-red-600">{errors.host.message}</p>
          )}
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">Port</label>
          <input
            {...register('port')}
            type="number"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
          />
          {errors.port && (
            <p className="mt-1 text-sm text-red-600">{errors.port.message}</p>
          )}
        </div>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">
          Database Name
        </label>
        <input
          {...register('database')}
          className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
        />
        {errors.database && (
          <p className="mt-1 text-sm text-red-600">{errors.database.message}</p>
        )}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">
            Username
          </label>
          <input
            {...register('username')}
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
          />
          {errors.username && (
            <p className="mt-1 text-sm text-red-600">{errors.username.message}</p>
          )}
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">
            Password
          </label>
          <input
            {...register('password')}
            type="password"
            className="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500"
          />
          {errors.password && (
            <p className="mt-1 text-sm text-red-600">{errors.password.message}</p>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2">
        <input
          {...register('ssl_enabled')}
          type="checkbox"
          className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
        />
        <label className="text-sm text-gray-700">Enable SSL</label>
      </div>

      {/* Test result */}
      {testResult && (
        <div
          className={`flex items-center gap-2 p-3 rounded-md ${
            testResult.success ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'
          }`}
        >
          {testResult.success ? (
            <CheckCircle className="w-5 h-5" />
          ) : (
            <XCircle className="w-5 h-5" />
          )}
          <span>
            {testResult.success ? 'Connection successful!' : testResult.error}
          </span>
        </div>
      )}

      <div className="flex gap-3">
        <button
          type="button"
          onClick={handleTest}
          disabled={testConnection.isPending}
          className="flex-1 py-2 px-4 border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
        >
          {testConnection.isPending ? (
            <span className="flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin" />
              Testing...
            </span>
          ) : (
            'Test Connection'
          )}
        </button>

        <button
          type="submit"
          disabled={createConnection.isPending}
          className="flex-1 py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
        >
          {createConnection.isPending ? (
            <span className="flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin" />
              Saving...
            </span>
          ) : (
            'Save Connection'
          )}
        </button>
      </div>
    </form>
  )
}
