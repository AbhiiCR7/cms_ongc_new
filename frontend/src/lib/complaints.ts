// Words, colours and checks for complaints, shared by all complaint screens.
import type { Status, Team } from './api'

export const STATUS_LABELS: Record<Status, string> = {
  NEW: 'New',
  ASSIGNED: 'Assigned',
  IN_PROGRESS: 'In progress',
  WAITING_FOR_EMPLOYEE: 'Waiting for employee',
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
  RESOLVED: 'bg-success-soft text-success',
  CLOSED: 'bg-success-soft text-success',
}

export const TEAM_LABELS: Record<Team, string> = {
  hardware: 'Hardware team',
  software: 'Software team',
  uncertain: 'Not decided yet',
}

// Must match the backend (.env MAX_UPLOAD_MB and max_files_per_complaint).
// The backend checks again; these checks only give faster feedback.
export const MAX_FILE_MB = 20
export const MAX_FILES = 5
export const MAX_DESCRIPTION = 5000
export const ALLOWED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.pdf', '.pptx', '.txt']
export const ALLOWED_LABEL = 'JPG, PNG, PDF, PPTX or TXT'

export function fileProblem(file: File): string | null {
  const dot = file.name.lastIndexOf('.')
  const extension = dot >= 0 ? file.name.slice(dot).toLowerCase() : ''
  if (!ALLOWED_EXTENSIONS.includes(extension)) return `Use ${ALLOWED_LABEL}.`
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
