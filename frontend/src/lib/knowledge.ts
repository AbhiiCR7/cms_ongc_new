// Words and colours for solutions, shared by the knowledge screens.
import type { SolutionTeam, VersionStatus } from './api'

export const VERSION_LABELS: Record<VersionStatus, string> = {
  draft: 'Draft',
  pending: 'Waiting for approval',
  approved: 'Approved (live)',
  rejected: 'Sent back',
  superseded: 'Replaced',
}

export const VERSION_STYLES: Record<VersionStatus, string> = {
  draft: 'bg-muted text-foreground',
  pending: 'bg-warning-soft text-warning',
  approved: 'bg-success-soft text-success',
  rejected: 'bg-danger-soft text-danger',
  superseded: 'bg-muted text-foreground',
}

export const SOLUTION_TEAMS: Record<SolutionTeam, string> = {
  hardware: 'Hardware team',
  software: 'Software team',
}

// Must match the backend (SOLUTION_TYPES). The backend checks again.
export const SOLUTION_FILES = {
  extensions: ['.pdf', '.docx', '.pptx', '.txt'],
  label: 'PDF, DOCX, PPTX or TXT',
}
export const MAX_SOLUTION_FILES = 5
export const MAX_TITLE = 200
export const MAX_BODY = 20000
export const MIN_REASON = 5
