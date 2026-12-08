import {
  BookOpen,
  ClipboardList,
  FileText,
  House,
  Info,
  LifeBuoy,
  LogOut,
  Menu,
  Phone,
  Search,
  ShieldCheck,
  SquarePen,
  UserRound,
  Users,
  type LucideIcon,
} from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet } from 'react-router'
import { useAuth } from '@/auth/context'
import { NotificationBell } from '@/components/NotificationBell'
import { ErrorMessage } from '@/components/states'
import { ThemeToggle } from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import { messageOf, type Role } from '@/lib/api'
import { ROLE_LABELS } from '@/lib/roles'
import { cn } from '@/lib/utils'
import { usePageAnnounce } from '@/lib/usePageAnnounce'

interface Item {
  label: string
  icon: LucideIcon
  to?: string // no address yet = coming on a later day
  roles?: Role[] // missing = everyone
}

const ADMINS: Role[] = ['hardware_admin', 'software_admin']

// Same words as the existing CMS menu, so people feel at home.
const MENU: Item[] = [
  { label: 'Home', icon: House, to: '/home', roles: ['employee'] },
  { label: 'Queue', icon: ClipboardList, to: '/queue', roles: [...ADMINS, 'super_admin'] },
  { label: 'Approvals', icon: ShieldCheck, to: '/approvals', roles: ['approver'] },
  { label: 'Users', icon: Users, to: '/users', roles: ['super_admin'] },
  { label: 'New Issue', icon: SquarePen, to: '/new', roles: ['employee'] },
  { label: 'Search', icon: Search, to: '/assistant' },
  { label: 'Solutions', icon: BookOpen, to: '/solutions', roles: [...ADMINS, 'super_admin', 'approver'] },
  { label: 'Report', icon: FileText, to: '/report', roles: [...ADMINS, 'super_admin'] },
  { label: 'Contact Us', icon: Phone, to: '/contact' },
  { label: 'About', icon: Info, to: '/about' },
  { label: 'Docs', icon: LifeBuoy, to: '/docs' },
  { label: 'Profile', icon: UserRound, to: '/profile' },
]

const row = 'flex items-center gap-3 rounded-md px-3 py-2.5'

export function Layout() {
  const { user, signOut } = useAuth()
  const [open, setOpen] = useState(false)
  const [problem, setProblem] = useState('')
  usePageAnnounce()
  if (!user) return null

  const items = MENU.filter((item) => !item.roles || item.roles.includes(user.role))

  return (
    <div className="min-h-screen md:flex">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:absolute focus:z-10 focus:bg-card focus:p-3"
      >
        Skip to content
      </a>
      <aside className="bg-sidebar text-sidebar-foreground md:min-h-screen md:w-60 md:shrink-0">
        <div className="flex items-center justify-between p-4">
          <p className="text-xl font-bold">SmartDesk AI</p>
          <Button
            variant="ghost"
            size="sm"
            className="md:hidden"
            aria-label="Menu"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            <Menu aria-hidden className="size-6" />
          </Button>
        </div>
        <nav aria-label="Main" className={cn('space-y-1 px-3 pb-4 md:block', !open && 'hidden')}>
          {items.map(({ label, icon: Icon, to }) =>
            to ? (
              <NavLink
                key={label}
                to={to}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  cn(row, 'hover:bg-sidebar-active', isActive && 'bg-sidebar-active font-semibold')
                }
              >
                <Icon aria-hidden className="size-5" />
                {label}
              </NavLink>
            ) : (
              <span key={label} aria-disabled="true" className={cn(row, 'opacity-60')}>
                <Icon aria-hidden className="size-5" />
                {label}
                <span className="ml-auto text-xs">Soon</span>
              </span>
            ),
          )}
        </nav>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="flex flex-wrap items-center justify-end gap-3 border-b border-border bg-card px-4 py-2">
          <p className="mr-auto text-sm">
            <span className="font-semibold">{user.full_name}</span>
            <span className="ml-2 rounded-full bg-muted px-2 py-0.5 text-muted-foreground">
              {ROLE_LABELS[user.role]}
            </span>
          </p>
          <NotificationBell />
          <ThemeToggle />
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setProblem('')
              signOut().catch((error) => setProblem(messageOf(error)))
            }}
          >
            <LogOut aria-hidden className="size-4" />
            Sign out
          </Button>
        </header>
        <main id="content" className="mx-auto max-w-5xl space-y-5 p-4 md:p-8">
          {problem && <ErrorMessage message={problem} />}
          <Outlet />
        </main>
      </div>
    </div>
  )
}
