// The approver's list: solution versions waiting for a decision, oldest first.
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Empty, ErrorMessage, Loading } from '@/components/states'
import { Card } from '@/components/ui/card'
import { api, LIVE_EVENT, messageOf, type LiveEvent, type ReviewRow } from '@/lib/api'
import { formatDate } from '@/lib/complaints'
import { SOLUTION_TEAMS } from '@/lib/knowledge'

export function Approvals() {
  const [rows, setRows] = useState<ReviewRow[]>()
  const [problem, setProblem] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let current = true
    api<ReviewRow[]>('/approvals').then(
      (list) => current && setRows(list),
      (error) => current && setProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [reload])

  // A version sent for approval while this page is open appears without a reload (Day 10).
  useEffect(() => {
    const onLive = (event: Event) => {
      if ((event as CustomEvent<LiveEvent>).detail?.solution_id) setReload((n) => n + 1)
    }
    window.addEventListener(LIVE_EVENT, onLive)
    return () => window.removeEventListener(LIVE_EVENT, onLive)
  }, [])

  return (
    <>
      <h1 className="text-2xl font-bold">Approvals</h1>
      <Card className="space-y-3">
        <p>Solutions written by support staff wait here for you. You can never approve your own.</p>
        {problem ? (
          <ErrorMessage
            message={problem}
            onRetry={() => {
              setProblem('')
              setReload((n) => n + 1)
            }}
          />
        ) : !rows ? (
          <Loading label="Loading approvals…" />
        ) : rows.length === 0 ? (
          <Empty title="Nothing is waiting for approval" />
        ) : (
          <ul className="divide-y divide-border rounded-md border border-border">
            {rows.map((row) => (
              <li key={row.version_id} className="flex flex-wrap items-center gap-3 p-3">
                <Link to={`/solutions/${row.solution_id}`} className="min-w-0 flex-1 font-semibold underline">
                  {row.title}
                </Link>
                <span className="text-sm text-muted-foreground">
                  Version {row.number}, {SOLUTION_TEAMS[row.team]}
                </span>
                <span className="text-sm text-muted-foreground">by {row.author.full_name}</span>
                {row.submitted_at && (
                  <span className="text-sm text-muted-foreground">{formatDate(row.submitted_at)}</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  )
}
