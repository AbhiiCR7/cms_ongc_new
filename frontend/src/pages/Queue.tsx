// The support team's queue: every complaint they may handle, with filters.
// Filters live in the address bar (?status=NEW&team=hardware...), so a reload,
// the Back button or a copied link keeps them.
import { Search, X } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useAuth } from '@/auth/context'
import { Pager } from '@/components/Pager'
import { StatusBadge } from '@/components/StatusBadge'
import { Empty, ErrorMessage, Loading } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { SelectField, TextField } from '@/components/ui/field'
import { api, messageOf, type Complaint, type IssueType, type Page, type Status } from '@/lib/api'
import { formatDate, PRIORITY_LABELS, STATUS_LABELS, TEAM_LABELS } from '@/lib/complaints'

const PAGE_SIZE = 20
const FILTERS = ['status', 'issue_type_id', 'team', 'q', 'start_date', 'end_date', 'mine'] as const
const PRIORITY_STYLES = { low: '', medium: '', high: 'font-semibold text-danger' }

interface Result {
  key: string // the query this answer belongs to
  data?: Page<Complaint>
  problem?: string
}

export function Queue() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const [types, setTypes] = useState<IssueType[]>([])
  const [result, setResult] = useState<Result>()
  const [reload, setReload] = useState(0)
  const [text, setText] = useState(params.get('q') ?? '')

  const page = Math.max(1, Number(params.get('page')) || 1)
  const start = params.get('start_date') ?? ''
  const end = params.get('end_date') ?? ''
  const datesWrong = Boolean(start && end && start > end)
  const filtered = FILTERS.some((name) => params.get(name))

  const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) })
  for (const name of FILTERS) {
    const value = params.get(name)
    if (value) query.set(name, value)
  }
  const key = `${query}#${reload}`

  useEffect(() => {
    api<IssueType[]>('/issue-types').then(setTypes, () => setTypes([]))
  }, [])

  useEffect(() => {
    if (datesWrong) return
    let current = true
    api<Page<Complaint>>(`/complaints?${key.split('#')[0]}`).then(
      (data) => current && setResult({ key, data }),
      (error) => current && setResult({ key, problem: messageOf(error) }),
    )
    return () => {
      current = false
    }
  }, [key, datesWrong])

  // Changing a filter starts again at page 1. replace: no Back-button clutter.
  // From the latest filters, not this render's copy: two quick changes (From date, then
  // To date) must not lose the first one (seen in the Day 10 release test run).
  function change(name: string, value: string) {
    setParams(
      (latest) => {
        const next = new URLSearchParams(latest)
        if (value) next.set(name, value)
        else next.delete(name)
        next.delete('page')
        return next
      },
      { replace: true },
    )
  }

  function search(event: FormEvent) {
    event.preventDefault()
    change('q', text.trim())
  }

  function clearAll() {
    setText('')
    setParams(new URLSearchParams(), { replace: true })
  }

  const retry = useCallback(() => setReload((n) => n + 1), [])
  const current = result?.key === key ? result : undefined
  const data = current?.data

  return (
    <>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-2xl font-bold">Complaint queue</h1>
        {user?.role !== 'super_admin' && (
          <p className="text-sm text-muted-foreground">
            {user?.role === 'hardware_admin' ? 'Hardware' : 'Software'} complaints, plus those
            no team has taken yet.
          </p>
        )}
      </div>

      <Card className="space-y-4">
        <h2 className="sr-only">Filters</h2>
        <form onSubmit={search} role="search" className="flex flex-wrap items-end gap-2">
          <div className="min-w-60 flex-1">
            <TextField
              label="Search"
              hint="Words from the description, the person's name, or an Issue ID like #12"
              value={text}
              maxLength={200}
              onChange={(e) => setText(e.target.value)}
            />
          </div>
          <Button type="submit" className="mb-6">
            <Search aria-hidden className="size-4" />
            Search
          </Button>
        </form>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <SelectField
            label="Status"
            value={params.get('status') ?? ''}
            onChange={(e) => change('status', e.target.value)}
          >
            <option value="">Any status</option>
            {(Object.keys(STATUS_LABELS) as Status[]).map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </SelectField>
          <SelectField
            label="Issue type"
            value={params.get('issue_type_id') ?? ''}
            onChange={(e) => change('issue_type_id', e.target.value)}
          >
            <option value="">Any type</option>
            {types.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            label="Team"
            value={params.get('team') ?? ''}
            onChange={(e) => change('team', e.target.value)}
          >
            <option value="">Any team</option>
            {(['hardware', 'software', 'uncertain'] as const).map((t) => (
              <option key={t} value={t}>
                {TEAM_LABELS[t]}
              </option>
            ))}
          </SelectField>
          <TextField
            label="From date"
            type="date"
            value={start}
            max={end || undefined}
            error={datesWrong ? 'Must be on or before the "To" date.' : undefined}
            onChange={(e) => change('start_date', e.target.value)}
          />
          <TextField
            label="To date"
            type="date"
            value={end}
            min={start || undefined}
            onChange={(e) => change('end_date', e.target.value)}
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              className="size-5"
              checked={params.get('mine') === 'true'}
              onChange={(e) => change('mine', e.target.checked ? 'true' : '')}
            />
            Only complaints where I am "Action by"
          </label>
          {filtered && (
            <Button variant="outline" size="sm" onClick={clearAll}>
              <X aria-hidden className="size-4" />
              Clear filters
            </Button>
          )}
        </div>
      </Card>

      <Card className="p-0">
        <h2 className="p-5 pb-3 text-lg font-semibold" aria-live="polite">
          {data ? `${data.total} complaint${data.total === 1 ? '' : 's'}` : 'Complaints'}
        </h2>
        {datesWrong ? (
          <p className="p-5 pt-0 text-danger">Fix the dates to see complaints.</p>
        ) : current?.problem ? (
          <div className="p-4">
            <ErrorMessage message={current.problem} onRetry={retry} />
          </div>
        ) : !data ? (
          <Loading label="Loading the queue…" />
        ) : data.total === 0 ? (
          <Empty title={filtered ? 'No complaints match these filters' : 'The queue is empty'}>
            {filtered && (
              <button type="button" className="font-semibold underline" onClick={clearAll}>
                Clear filters
              </button>
            )}
          </Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[52rem] text-left">
              <thead className="bg-muted text-sm">
                <tr>
                  {[
                    'Issue ID',
                    'User',
                    'Issue type',
                    'Description',
                    'Status',
                    'Priority',
                    'Reported on',
                    'Action by',
                  ].map((heading) => (
                    <th key={heading} scope="col" className="whitespace-nowrap p-3">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.items.map((c) => (
                  <tr key={c.id} className="border-t border-border align-top">
                    <td className="p-3">
                      <Link
                        to={`/complaints/${c.id}`}
                        className="font-semibold underline"
                        aria-label={`Open complaint ${c.id}`}
                      >
                        #{c.id}
                      </Link>
                    </td>
                    <td className="p-3">{c.user.full_name}</td>
                    <td className="p-3">
                      {c.issue_type.name}
                      {c.team === 'uncertain' && (
                        <span className="block text-sm text-muted-foreground">Team not decided</span>
                      )}
                    </td>
                    <td className="max-w-xs p-3">
                      <span className="line-clamp-2 break-words">{c.description}</span>
                    </td>
                    <td className="p-3">
                      <StatusBadge status={c.status} />
                    </td>
                    <td className={`p-3 ${PRIORITY_STYLES[c.priority]}`}>
                      {PRIORITY_LABELS[c.priority]}
                    </td>
                    <td className="whitespace-nowrap p-3">{formatDate(c.reported_on)}</td>
                    <td className="p-3">{c.action_by?.full_name ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {data && (
        <Pager
          page={page}
          total={data.total}
          pageSize={PAGE_SIZE}
          onPage={(n) => {
            const next = new URLSearchParams(params)
            next.set('page', String(n))
            setParams(next)
          }}
        />
      )}
    </>
  )
}
