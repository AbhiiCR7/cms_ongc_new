// Small pages. The queue and approvals arrive on Day 4 and Day 6.
import { Link } from 'react-router'
import { useAuth } from '@/auth/context'
import { Empty } from '@/components/states'
import { Card } from '@/components/ui/card'
import { ROLE_LABELS } from '@/lib/roles'

function Placeholder({ title, note }: { title: string; note: string }) {
  return (
    <>
      <h1 className="text-2xl font-bold">{title}</h1>
      <Card>
        <Empty title="Nothing to show yet">
          <p>{note}</p>
        </Empty>
      </Card>
    </>
  )
}

export function Queue() {
  return <Placeholder title="Complaint queue" note="The queue is coming soon." />
}

export function Approvals() {
  return <Placeholder title="Approvals" note="Solution approvals are coming soon." />
}

export function Profile() {
  const { user } = useAuth()
  if (!user) return null
  const rows = [
    ['Name', user.full_name],
    ['Username', user.username],
    ['Department', user.department ?? 'Not set'],
    ['Role', ROLE_LABELS[user.role]],
  ]
  return (
    <>
      <h1 className="text-2xl font-bold">Profile</h1>
      <Card>
        <dl className="grid gap-3 sm:grid-cols-[10rem_1fr]">
          {rows.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="font-semibold">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>
    </>
  )
}

function Message({ title, text }: { title: string; text: string }) {
  return (
    <Card>
      <h1 className="text-2xl font-bold">{title}</h1>
      <p className="my-3">{text}</p>
      <Link to="/" className="font-semibold underline">
        Go to my home page
      </Link>
    </Card>
  )
}

export function NoAccess() {
  return <Message title="No access" text="Your role cannot open this page." />
}

export function NotFound() {
  return (
    <main className="mx-auto max-w-lg p-4">
      <Message title="Page not found" text="That address does not exist." />
    </main>
  )
}
