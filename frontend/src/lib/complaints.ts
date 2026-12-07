// Words, colours and checks for complaints, shared by all complaint screens.
import type { Priority, Status, Team } from './api'

export const STATUS_LABELS: Record<Status, string> = {
  NEW: 'New',
  ASSIGNED: 'Assigned',
  IN_PROGRESS: 'In progress',
  WAITING_FOR_EMPLOYEE: 'Waiting for employee',
  WAITING_FOR_APPROVAL: 'Waiting for approval',
  ESCALATED: 'Escalated',
  RESOLVED: 'Resolved',
  CLOSED: 'Closed',
  REOPENED: 'Reopened',
}

export const STATUS_STYLES: Record<Status, string> = {
  NEW: 'bg-muted text-foreground',
  REOPENED: 'bg-muted text-foreground',
  ASSIGNED: 'bg-warning-soft text-warning',
  IN_PROGRESS: 'bg-warning-soft text-warning',
  WAITING_FOR_EMPLOYEE: 'bg-warning-soft text-warning',
  WAITING_FOR_APPROVAL: 'bg-warning-soft text-warning',
  ESCALATED: 'bg-danger-soft text-danger',
  RESOLVED: 'bg-success-soft text-success',
  CLOSED: 'bg-success-soft text-success',
}

// Words on the status buttons for support staff.
export const STATUS_ACTIONS: Record<Status, string> = {
  NEW: 'Back to new',
  ASSIGNED: 'Assign',
  IN_PROGRESS: 'Start work',
  WAITING_FOR_EMPLOYEE: 'Wait for employee',
  WAITING_FOR_APPROVAL: 'Send for approval',
  ESCALATED: 'Escalate',
  RESOLVED: 'Mark resolved',
  CLOSED: 'Close',
  REOPENED: 'Reopen',
}

export const PRIORITY_LABELS: Record<Priority, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
}

export const TEAM_LABELS: Record<Team, string> = {
  hardware: 'Hardware team',
  software: 'Software team',
  uncertain: 'Not decided yet',
}

export const MAX_COMMENT = 2000
export const MAX_REMARK = 5000

// History rows: "Status changed from New to Assigned".
const FIELD_LABELS: Record<string, string> = {
  status: 'Status',
  team: 'Team',
  issue_type: 'Issue type',
  priority: 'Priority',
  action_by: 'Action by',
  remark: 'Remark',
}

export function historyValue(field: string, value: string | null) {
  if (value === null) return 'nothing'
  if (field === 'status') return STATUS_LABELS[value as Status] ?? value
  if (field === 'team') return TEAM_LABELS[value as Team] ?? value
  if (field === 'priority') return PRIORITY_LABELS[value as Priority] ?? value
  return value
}

export function fieldLabel(field: string) {
  return FIELD_LABELS[field] ?? field
}

// Must match the backend (.env MAX_UPLOAD_MB and max_files_per_complaint).
// The backend checks again; these checks only give faster feedback.
export const MAX_FILE_MB = 20
export const MAX_FILES = 5
export const MAX_DESCRIPTION = 5000
export const ALLOWED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.pdf', '.pptx', '.txt']
export const ALLOWED_LABEL = 'JPG, PNG, PDF, PPTX or TXT'

export interface FileRules {
  extensions: string[]
  label: string
}
export const COMPLAINT_FILES: FileRules = { extensions: ALLOWED_EXTENSIONS, label: ALLOWED_LABEL }

export function fileProblem(file: File, rules: FileRules = COMPLAINT_FILES): string | null {
  const dot = file.name.lastIndexOf('.')
  const extension = dot >= 0 ? file.name.slice(dot).toLowerCase() : ''
  if (!rules.extensions.includes(extension)) return `Use ${rules.label}.`
  if (file.size === 0) return 'The file is empty.'
  if (file.size > MAX_FILE_MB * 1024 * 1024) return `Larger than ${MAX_FILE_MB} MB.`
  return null
}

const dateFormat = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' })

export function formatDate(iso: string) {
  return dateFormat.format(new Date(iso))
}

export function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}
