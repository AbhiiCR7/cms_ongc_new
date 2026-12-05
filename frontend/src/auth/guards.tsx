// These guards only decide what to SHOW. The backend checks permission itself.
import { Navigate, Outlet } from 'react-router'
import type { Role } from '@/lib/api'
import { HOME_PATH } from '@/lib/roles'
import { NoAccess } from '@/pages/simple'
import { useAuth } from './context'

export function RequireSignIn() {
  return useAuth().user ? <Outlet /> : <Navigate to="/login" replace />
}

export function RequireRole({ roles }: { roles: Role[] }) {
  const { user } = useAuth()
  return user && roles.includes(user.role) ? <Outlet /> : <NoAccess />
}

export function RoleHome() {
  const { user } = useAuth()
  return <Navigate to={user ? HOME_PATH[user.role] : '/login'} replace />
}
