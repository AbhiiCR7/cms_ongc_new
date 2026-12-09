// Solutions: search the approved ones, and see the list the person may open.
// Filters live in the address bar, so Back and reload keep them.
import { Plus, Search } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useAuth } from '@/auth/context'
import { VersionBadge } from '@/components/knowledge/VersionBadge'
import { Pager } from '@/components/Pager'
import { Empty, ErrorMessage, Loading } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { SelectField, TextField } from '@/components/ui/field'
import { api, messageOf, searchSolutions, type Page, type SearchHit, type SolutionRow } from '@/lib/api'
import { formatDate } from '@/lib/complaints'
import { percent } from '@/lib/features'
import { SOLUTION_TEAMS } from '@/lib/knowledge'
import { KNOWLEDGE_WRITERS } from '@/lib/roles'

const PAGE_SIZE = 20
const FILTERS = ['status', 'team', 'q', 'waiting'] as const

interface Result {
  key: string
  data?: Page<SolutionRow>
  problem?: string
}

export function Solutions() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const [result, setResult] = useState<Result>()
  const [word, setWord] = useState('')
  const [hits, setHits] = useState<SearchHit[]>()
  const [searchProblem, setSearchProblem] = useState('')
  const [meaningMissing, setMeaningMissing] = useState(false)
  const [titleText, setTitleText] = useState(params.get('q') ?? '')

  const page = Math.max(1, Number(params.get('page')) || 1)
  const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) })
  for (const name of FILTERS) {
    const value = params.get(name)
    if (value) query.set(name, value)
  }
  const key = String(query)

  useEffect(() => {
    let current = true
    api<Page<SolutionRow>>(`/solutions?${key}`).then(
      (data) => current && setResult({ key, data }),
      (error) => current && setResult({ key, problem: messageOf(error) }),
    )
    return () => {
      current = false
    }
  }, [key])

  // From the latest filters, so two quick changes never lose the first (as in Queue.tsx).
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

  async function search(event: FormEvent) {
    event.preventDefault()
    setSearchProblem('')
    try {
      const found = await searchSolutions(word.trim())
      setHits(found.hits)
      setMeaningMissing(found.meaningMissing)
    } catch (error) {
      setHits(undefined)
      setSearchProblem(messageOf(error))
    }
  }

  const loading = !result || result.key !== key
  const canWrite = user && KNOWLEDGE_WRITERS.includes(user.role)

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Solutions</h1>
        {canWrite && (
          <Link
            to="/solutions/new"
            className="inline-flex h-11 items-center gap-2 rounded-md bg-primary px-4 font-semibold text-primary-foreground"
          >
            <Plus aria-hidden className="size-5" />
            New solution
          </Link>
        )}
      </div>

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Search approved solutions</h2>
        <form onSubmit={search} className="flex flex-wrap items-end gap-3">
          <div className="min-w-60 flex-1">
            <TextField
              label="Words to find"
              hint="Finds the same words and the same meaning in other words (also Hindi). Only approved, current solutions are searched."
              value={word}
              maxLength={200}
              onChange={(e) => setWord(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={!word.trim()}>
            <Search aria-hidden className="size-4" />
            Search
          </Button>
        </form>
        {searchProblem && <ErrorMessage message={searchProblem} />}
        {hits && meaningMissing && (
          <p className="text-sm text-muted-foreground">
            Searching by meaning is not available right now, so only exact words were matched.
          </p>
        )}
        {hits && (
          <ul aria-label="Search results" className="divide-y divide-border rounded-md border border-border">
            {hits.length === 0 && (
              <li className="p-3">
                <Empty title="No approved solution matches" />
              </li>
            )}
            {hits.map((hit) => (
              <li key={hit.version_id} className="space-y-1 p-3">
                <Link to={`/solutions/${hit.solution_id}`} className="font-semibold underline">
                  {hit.title}
                </Link>
                <span className="ml-2 text-sm text-muted-foreground">{SOLUTION_TEAMS[hit.team]}</span>
                <span className="ml-2 text-sm text-muted-foreground">
                  {hit.match === 'keyword' ? 'same words' : `meaning match ${percent(hit.similarity)}`}
                </span>
                <p className="text-sm">{hit.snippet}</p>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">All solutions</h2>
        <form
          className="grid gap-3 sm:grid-cols-4"
          onSubmit={(event) => {
            event.preventDefault()
            change('q', titleText.trim())
          }}
        >
          <TextField label="Title contains" value={titleText} onChange={(e) => setTitleText(e.target.value)} />
          <SelectField label="State" value={params.get('status') ?? ''} onChange={(e) => change('status', e.target.value)}>
            <option value="">All</option>
            <option value="active">Active</option>
            <option value="retired">Retired</option>
          </SelectField>
          <SelectField label="Team" value={params.get('team') ?? ''} onChange={(e) => change('team', e.target.value)}>
            <option value="">All</option>
            <option value="hardware">Hardware team</option>
            <option value="software">Software team</option>
          </SelectField>
          <SelectField
            label="Waiting for approval"
            value={params.get('waiting') ?? ''}
            onChange={(e) => change('waiting', e.target.value)}
          >
            <option value="">Any</option>
            <option value="true">Only those waiting</option>
          </SelectField>
          <div className="sm:col-span-4">
            <Button type="submit" variant="outline" size="sm">
              Apply title filter
            </Button>
          </div>
        </form>

        {loading ? (
          <Loading label="Loading solutions…" />
        ) : result.problem ? (
          <ErrorMessage message={result.problem} onRetry={() => setResult(undefined)} />
        ) : result.data!.items.length === 0 ? (
          <Empty title="No solutions to show">
            {canWrite && <p>Press “New solution” to write the first one.</p>}
          </Empty>
        ) : (
          <>
            <ul className="divide-y divide-border rounded-md border border-border">
              {result.data!.items.map((row) => (
                <li key={row.id} className="flex flex-wrap items-center gap-3 p-3">
                  <Link to={`/solutions/${row.id}`} className="min-w-0 flex-1 font-semibold underline">
                    {row.title}
                  </Link>
                  <span className="text-sm text-muted-foreground">{SOLUTION_TEAMS[row.team]}</span>
                  <VersionBadge status={row.latest_status} />
                  {row.status === 'retired' && (
                    <span className="text-sm font-semibold text-danger">Retired</span>
                  )}
                  <span className="text-sm text-muted-foreground">{formatDate(row.updated_at)}</span>
                </li>
              ))}
            </ul>
            <Pager
              page={page}
              total={result.data!.total}
              pageSize={PAGE_SIZE}
              onPage={(next) => {
                const p = new URLSearchParams(params)
                p.set('page', String(next))
                setParams(p)
              }}
            />
          </>
        )}
      </Card>
    </>
  )
}
