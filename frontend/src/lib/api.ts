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

export type Team = 'hardware' | 'software' | 'uncertain'

export type Status =
  | 'NEW'
  | 'ASSIGNED'
  | 'IN_PROGRESS'
  | 'WAITING_FOR_EMPLOYEE'
  | 'WAITING_FOR_APPROVAL'
  | 'ESCALATED'
  | 'RESOLVED'
  | 'CLOSED'
  | 'REOPENED'

export type Priority = 'low' | 'medium' | 'high'

export interface PersonRef {
  id: number
  full_name: string
}

export interface IssueType {
  id: number
  name: string
  team: Team
}

export interface FileInfo {
  id: number
  name: string
  content_type: string
  size: number
}

export interface Complaint {
  id: number
  user: PersonRef
  issue_type: { id: number; name: string }
  team: Team
  description: string
  status: Status
  priority: Priority
  reported_on: string
  updated_at: string
  resolved_on: string | null
  remark: string | null
  action_by: PersonRef | null
  files: FileInfo[]
  can_manage: boolean // may the person asking change it?
  next_statuses: Status[] // status buttons to show them
  can_confirm: boolean // the owner may answer "Is it fixed?"
  version: number // send it back when changing the complaint
}

export interface Comment {
  id: number
  author: PersonRef
  text: string
  internal: boolean
  created_at: string
}

export interface HistoryEntry {
  id: number
  at: string
  actor: PersonRef | null
  field: string
  old_value: string | null
  new_value: string | null
  note: string | null
}

export interface Notice {
  id: number
  type: string
  complaint_id: number | null
  solution_id: number | null
  message: string
  created_at: string
  read_at: string | null
}

export interface NoticeList {
  items: Notice[]
  unread: number
}

export type VersionStatus = 'draft' | 'pending' | 'approved' | 'rejected' | 'superseded'
export type SolutionTeam = 'hardware' | 'software'

export interface SolutionVersion {
  id: number
  number: number
  title: string
  body: string
  status: VersionStatus
  author: PersonRef
  created_at: string
  submitted_at: string | null
  reviewed_by: PersonRef | null
  reviewed_at: string | null
  reject_reason: string | null
  files: FileInfo[]
  can_edit: boolean
  can_submit: boolean
  can_withdraw: boolean
  can_review: boolean
}

export interface Solution {
  id: number
  title: string
  team: SolutionTeam
  status: 'active' | 'retired'
  complaint_id: number | null
  created_by: PersonRef
  created_at: string
  retired_at: string | null
  retire_reason: string | null
  current_version_id: number | null
  versions: SolutionVersion[]
  can_new_version: boolean
  can_retire: boolean
  can_restore: boolean
}

export interface SolutionRow {
  id: number
  title: string
  team: SolutionTeam
  status: 'active' | 'retired'
  latest_status: VersionStatus
  latest_version_id: number
  updated_at: string
  author: PersonRef
}

export interface ReviewRow {
  version_id: number
  solution_id: number
  title: string
  team: SolutionTeam
  number: number
  author: PersonRef
  submitted_at: string | null
}

export interface SearchHit {
  solution_id: number
  version_id: number
  title: string
  team: SolutionTeam
  snippet: string
  score: number // keyword points
  match: 'keyword' | 'meaning' | 'both'
  similarity: number | null // meaning match, 0 to 1
}

// ---------- AI (Day 8) ----------

export type DraftStatus =
  | 'generating'
  | 'pending'
  | 'no_match'
  | 'failed'
  | 'approved'
  | 'rejected'
  | 'replaced'

export interface DraftSource {
  number: number
  solution_id: number
  version_id: number
  title: string
  team: SolutionTeam
  source: string // "Solution text" or a document name
  similarity: number
  cited: boolean // the reply uses it
  can_open: boolean
}

export interface AiDraft {
  id: number
  complaint_id: number
  status: DraftStatus
  text: string | null
  sources: DraftSource[]
  best_score: number | null
  note: string | null
  model: string | null
  created_at: string
  finished_at: string | null
  requested_by: PersonRef | null
  reviewed_by: PersonRef | null
  reviewed_at: string | null
  final_text: string | null
  reject_reason: string | null
  can_review: boolean
}

export interface Answer {
  text: string
  approved_by: PersonRef
  approved_at: string
  titles: string[]
  files: FileInfo[]
}

export interface SelfHelpHit {
  solution_id: number
  title: string
  team: SolutionTeam
  body: string
  similarity: number | null
  files: FileInfo[]
}

export interface SelfHelpPage {
  items: SelfHelpHit[]
  mode: 'meaning' | 'keyword' // keyword: the AI was not reachable
}

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface ChatSource {
  number: number
  solution_id: number
  title: string
  source: string
  similarity: number
  cited: boolean
}

export interface ChatReply {
  answer: string
  found: boolean // false: no approved solution fits, nothing was invented
  sources: ChatSource[]
}

export interface Features {
  ai: boolean
  suggestions: boolean
  image_ocr: boolean
}

export interface Contact {
  id: number
  name: string
  position: string | null
  email: string | null
  phone: string | null
  sort_order: number
}

export class ApiError extends Error {
  status: number
  fields: Record<string, string>
  code: string // for example 'stale_version'; empty when unknown
  requestId: string // quote it when asking for help

  constructor(
    status: number,
    message: string,
    fields: Record<string, string> = {},
    code = '',
    requestId = '',
  ) {
    super(message)
    this.status = status
    this.fields = fields
    this.code = code
    this.requestId = requestId
  }
}

export const SIGNED_OUT_EVENT = 'smartdesk:signed-out'
// Sent inside the page for every live event (detail: the event), so open screens can
// refresh themselves, for example when an AI draft is ready.
export const LIVE_EVENT = 'smartdesk:live'

export interface LiveEvent {
  type: string
  complaint_id: number | null
  solution_id: number | null
  message: string
}
const HEADER = { 'X-Requested-With': 'smartdesk' }
const NETWORK_PROBLEM = 'Cannot reach the server. Check your network and try again.'

interface ErrorBody {
  error?: {
    code?: string
    message?: string
    request_id?: string
    details?: { field: string; message: string }[]
  }
}

function errorFrom(status: number, data: ErrorBody | null, path: string): ApiError {
  // A session that expired while the page was open sends the user to sign in.
  if (status === 401 && !path.startsWith('/auth/')) {
    window.dispatchEvent(new Event(SIGNED_OUT_EVENT))
  }
  const fields: Record<string, string> = {}
  for (const detail of data?.error?.details ?? []) fields[detail.field] = detail.message
  return new ApiError(
    status,
    data?.error?.message ?? 'The server is not responding correctly. Try again shortly.',
    fields,
    data?.error?.code ?? '',
    data?.error?.request_id ?? '',
  )
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: {
        ...HEADER,
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, NETWORK_PROBLEM)
  }
  if (response.status === 204) return undefined as T

  // `null` is a real answer (for example "no AI draft yet"), so a body that is not
  // JSON at all is told apart from a body that is JSON null.
  const NOT_JSON = Symbol('not json')
  const data = await response.json().catch(() => NOT_JSON)
  if (response.ok && data !== NOT_JSON) return data as T
  throw errorFrom(response.status, data === NOT_JSON ? null : data, path)
}

// Uploads use XMLHttpRequest because fetch cannot report upload progress.
export function uploadFile(
  path: string,
  file: File,
  onProgress: (fraction: number) => void,
): Promise<FileInfo> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('POST', `/api/v1${path}`)
    request.setRequestHeader('X-Requested-With', HEADER['X-Requested-With'])
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total)
    }
    request.onload = () => {
      let data = null
      try {
        data = JSON.parse(request.responseText)
      } catch {
        // not JSON: handled below
      }
      if (request.status >= 200 && request.status < 300 && data) resolve(data)
      else reject(errorFrom(request.status, data, path))
    }
    request.onerror = () => reject(new ApiError(0, NETWORK_PROBLEM))
    const form = new FormData()
    form.append('file', file)
    request.send(form)
  })
}

export function fileUrl(id: number) {
  return `/api/v1/files/${id}`
}

export function solutionFileUrl(id: number) {
  return `/api/v1/solution-files/${id}`
}

export function answerFileUrl(complaintId: number, fileId: number) {
  return `/api/v1/complaints/${complaintId}/solution/files/${fileId}`
}

export function selfHelpFileUrl(id: number) {
  return `/api/v1/self-help/files/${id}`
}

// Solution search also says when meaning search was not available (header).
export async function searchSolutions(q: string) {
  const path = `/search?q=${encodeURIComponent(q)}`
  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, { headers: HEADER })
  } catch {
    throw new ApiError(0, NETWORK_PROBLEM)
  }
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null) throw errorFrom(response.status, data, path)
  return {
    hits: data as SearchHit[],
    meaningMissing: response.headers.get('X-Search-Note') === 'meaning-unavailable',
  }
}

export function messageOf(error: unknown) {
  return error instanceof ApiError ? error.message : 'Something went wrong. Try again.'
}

// Report files are downloaded through the page (not a plain link) so that a
// problem, for example a wrong date range, can be shown as a message.
export async function downloadReport(kind: 'xlsx' | 'docx', start: string, end: string) {
  const path = `/reports/complaints.${kind}?start_date=${start}&end_date=${end}`
  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, { headers: HEADER })
  } catch {
    throw new ApiError(0, NETWORK_PROBLEM)
  }
  if (!response.ok) {
    throw errorFrom(response.status, await response.json().catch(() => null), path)
  }
  const blob = await response.blob()
  const name = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1]
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = name ?? `smartdesk-report.${kind}`
  link.click()
  URL.revokeObjectURL(link.href)
}
