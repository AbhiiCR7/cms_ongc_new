// The only file that talks to the backend. Shapes follow docs/API.md.

export type Role = 'employee' | 'hardware_admin' | 'software_admin' | 'approver' | 'super_admin'

export interface User {
  id: number
  username: string
  full_name: string
  department: string | null
  role: Role
  active: boolean
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export class ApiError extends Error {
  status: number
  fields: Record<string, string>

  constructor(status: number, message: string, fields: Record<string, string> = {}) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

export const SIGNED_OUT_EVENT = 'smartdesk:signed-out'

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: {
        'X-Requested-With': 'smartdesk',
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check your network and try again.')
  }
  if (response.status === 204) return undefined as T

  const data = await response.json().catch(() => null)
  if (response.ok && data !== null) return data as T

  // A session that expired while the page was open sends the user to sign in.
  if (response.status === 401 && !path.startsWith('/auth/')) {
    window.dispatchEvent(new Event(SIGNED_OUT_EVENT))
  }
  const fields: Record<string, string> = {}
  for (const detail of data?.error?.details ?? []) fields[detail.field] = detail.message
  throw new ApiError(
    response.status,
    data?.error?.message ?? 'The server is not responding correctly. Try again shortly.',
    fields,
  )
}

export function messageOf(error: unknown) {
  return error instanceof ApiError ? error.message : 'Something went wrong. Try again.'
}
