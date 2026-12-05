// Super admin: list, create and edit users.
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '@/auth/context'
import { Empty, ErrorMessage, Loading, Success } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { SelectField, TextField } from '@/components/ui/field'
import { api, ApiError, messageOf, type Page, type Role, type User } from '@/lib/api'
import { ROLE_LABELS } from '@/lib/roles'

const PAGE_SIZE = 10

export function Users() {
  const [page, setPage] = useState(1)
  const [reload, setReload] = useState(0)
  const [data, setData] = useState<Page<User>>()
  const [problem, setProblem] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState<User | 'new' | null>(null)

  const refresh = useCallback(() => {
    setProblem('')
    setReload((n) => n + 1)
  }, [])

  useEffect(() => {
    // A slow, outdated answer must not overwrite a newer one.
    let current = true
    api<Page<User>>(`/users?page=${page}&page_size=${PAGE_SIZE}`).then(
      (result) => current && setData(result),
      (error) => current && setProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [page, reload])

  function saved(message: string) {
    setEditing(null)
    setNotice(message)
    refresh()
  }

  function open(target: User | 'new') {
    setNotice('')
    setEditing(target)
  }

  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Users</h1>
        <Button variant="accent" onClick={() => open('new')}>
          Add user
        </Button>
      </div>
      {notice && <Success message={notice} />}
      {editing && (
        <UserForm
          key={editing === 'new' ? 'new' : editing.id}
          user={editing === 'new' ? null : editing}
          onSaved={saved}
          onCancel={() => setEditing(null)}
        />
      )}
      <Card className="overflow-x-auto p-0">
        {problem ? (
          <div className="p-4">
            <ErrorMessage message={problem} onRetry={refresh} />
          </div>
        ) : !data ? (
          <Loading label="Loading users…" />
        ) : data.items.length === 0 ? (
          <Empty title="No users on this page" />
        ) : (
          <table className="w-full text-left">
            <thead className="bg-muted text-sm">
              <tr>
                {['Username', 'Name', 'Department', 'Role', 'Status'].map((heading) => (
                  <th key={heading} scope="col" className="p-3">
                    {heading}
                  </th>
                ))}
                <th scope="col" className="p-3">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((user) => (
                <tr key={user.id} className="border-t border-border">
                  <td className="p-3 font-semibold">{user.username}</td>
                  <td className="p-3">{user.full_name}</td>
                  <td className="p-3">{user.department ?? '-'}</td>
                  <td className="p-3">{ROLE_LABELS[user.role]}</td>
                  <td className="p-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-sm ${user.active ? 'bg-success-soft text-success' : 'bg-danger-soft text-danger'}`}
                    >
                      {user.active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td className="p-3 text-right">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => open(user)}
                      aria-label={`Edit ${user.username}`}
                    >
                      Edit
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      {pages > 1 && (
        <nav aria-label="Pages" className="flex items-center justify-end gap-3">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-sm">
            Page {page} of {pages}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={page >= pages}
            onClick={() => setPage(page + 1)}
          >
            Next
          </Button>
        </nav>
      )}
    </>
  )
}

function UserForm({
  user,
  onSaved,
  onCancel,
}: {
  user: User | null // null = create a new user
  onSaved: (message: string) => void
  onCancel: () => void
}) {
  const me = useAuth().user
  const own = me?.id === user?.id
  const [username, setUsername] = useState('')
  const [fullName, setFullName] = useState(user?.full_name ?? '')
  const [department, setDepartment] = useState(user?.department ?? '')
  const [role, setRole] = useState<Role>(user?.role ?? 'employee')
  const [active, setActive] = useState(user?.active ?? true)
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const fields = error instanceof ApiError ? error.fields : {}

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    const details = { full_name: fullName, department: department.trim() || null }
    try {
      if (user) {
        // Send role and password only when changed: the backend signs the
        // user out when either is sent.
        await api(`/users/${user.id}`, 'PATCH', {
          ...details,
          ...(role !== user.role ? { role } : {}),
          ...(active !== user.active ? { active } : {}),
          ...(password ? { password } : {}),
        })
        onSaved(`Saved changes to ${user.username}.`)
      } else {
        const created = await api<User>('/users', 'POST', { ...details, role, username, password })
        onSaved(`Created user ${created.username}.`)
      }
    } catch (problem) {
      setError(problem)
      setBusy(false)
    }
  }

  return (
    <Card>
      <h2 className="mb-4 text-lg font-semibold">{user ? `Edit ${user.username}` : 'New user'}</h2>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        {error !== null && (
          <div className="sm:col-span-2">
            <ErrorMessage message={messageOf(error)} />
          </div>
        )}
        {!user && (
          <TextField
            label="Username"
            required
            autoFocus
            autoComplete="off"
            maxLength={50}
            hint="3 to 50 letters, numbers, dot, dash or underscore"
            error={fields.username}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
        )}
        <TextField
          label="Full name"
          required
          maxLength={100}
          error={fields.full_name}
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />
        <TextField
          label="Department"
          maxLength={50}
          hint="For example SPIC or G&G"
          error={fields.department}
          value={department}
          onChange={(e) => setDepartment(e.target.value)}
        />
        <SelectField
          label="Role"
          disabled={own}
          value={role}
          onChange={(e) => setRole(e.target.value as Role)}
        >
          {Object.entries(ROLE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <TextField
          label={user ? 'New password (optional)' : 'Password'}
          type="password"
          autoComplete="new-password"
          required={!user}
          minLength={10}
          maxLength={128}
          hint="At least 10 characters"
          error={fields.password}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {user && (
          <label className="flex items-center gap-2 self-center">
            <input
              type="checkbox"
              className="size-5"
              checked={active}
              disabled={own}
              onChange={(e) => setActive(e.target.checked)}
            />
            Account is active
          </label>
        )}
        <div className="flex gap-3 sm:col-span-2">
          <Button type="submit" disabled={busy}>
            {busy ? 'Saving…' : 'Save'}
          </Button>
          <Button variant="outline" onClick={onCancel} disabled={busy}>
            Cancel
          </Button>
        </div>
      </form>
    </Card>
  )
}
