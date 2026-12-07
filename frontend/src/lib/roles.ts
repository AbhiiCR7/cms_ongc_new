import type { Role } from './api'

export const ROLE_LABELS: Record<Role, string> = {
  employee: 'Employee',
  hardware_admin: 'Hardware admin',
  software_admin: 'Software admin',
  approver: 'Approver',
  super_admin: 'Super admin',
}

// People who work on complaints and see the queue.
export const STAFF: Role[] = ['hardware_admin', 'software_admin', 'super_admin']

export const HOME_PATH: Record<Role, string> = {
  employee: '/home',
  hardware_admin: '/queue',
  software_admin: '/queue',
  approver: '/approvals',
  super_admin: '/users',
}

// People who open the Solutions pages: support staff and approvers (employees do not).
export const KNOWLEDGE_VIEWERS: Role[] = [...STAFF, 'approver']
// People who write solutions.
export const KNOWLEDGE_WRITERS: Role[] = STAFF
