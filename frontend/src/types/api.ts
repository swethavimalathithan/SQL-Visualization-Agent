// API response types

export interface User {
  id: string
  email: string
  full_name: string
  created_at: string
  is_active: boolean
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface Connection {
  id: string
  name: string
  dialect: string
  host: string
  port: number
  database: string
  username: string
  ssl_enabled: boolean
  created_at: string
  last_used_at: string | null
}

export interface ChatResponse {
  session_id: string
  message: string
  sql_query: string | null
  results: QueryResults | null
  visualization: VegaLiteSpec | null
  suggestions: string[]
  execution_time_ms: number
  error: string | null
}

export interface QueryResults {
  columns: string[]
  rows: Record<string, unknown>[]
  row_count: number
  was_truncated: boolean
}

export interface VegaLiteSpec {
  $schema: string
  title?: string
  data: { values: unknown[] }
  mark: unknown
  encoding: unknown
  [key: string]: unknown
}

export interface Session {
  session_id: string
  connection_id: string
  message_count: number
  created_at: string
  last_activity: string
}

export interface ApiError {
  detail: string
}
