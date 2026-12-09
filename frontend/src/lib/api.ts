import { useAuth, useUi } from '@/store/auth'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

type Options = Omit<RequestInit, 'body'> & { body?: unknown }

/** 统一请求：自动带 token、带 JSON 头，并记录后端的 data_mode。 */
export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const token = useAuth.getState().token
  const headers: Record<string, string> = { ...(options.headers as Record<string, string> | undefined) }
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(`/api${path}`, { ...options, headers, body: options.body !== undefined ? JSON.stringify(options.body) : undefined })
  const mode = res.headers.get('X-Data-Mode')
  if (mode) useUi.getState().setDataMode(mode)
  if (!res.ok) {
    let detail = ''
    try {
      const data = await res.json()
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      detail = res.statusText
    }
    if (res.status === 401 && token) useAuth.getState().logout()
    throw new ApiError(res.status, detail || `请求失败（${res.status}）`)
  }
  if (res.status === 204) return null as T
  return (await res.json()) as T
}

export const get = <T>(path: string) => api<T>(path)
export const post = <T>(path: string, body?: unknown) => api<T>(path, { method: 'POST', body })
export const put = <T>(path: string, body?: unknown) => api<T>(path, { method: 'PUT', body })
