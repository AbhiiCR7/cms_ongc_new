// Employee home: a large "Raise an issue" action and "My complaints".
// The columns follow the existing CMS: Issue_ID, Issue_Type,
// Complaint_Description, Status, Reported_on, Remark, Action_by.
import { SquarePen } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/context'
import { StatusBadge } from '@/components/StatusBadge'
import { Empty, ErrorMessage, Loading } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { api, messageOf, type Complaint, type Page } from '@/lib/api'
import { formatDate } from '@/lib/complaints'

const PAGE_SIZE = 10

function RaiseLink({ large }: { large?: boolean }) {
  return (
    <Link
      to="/new"
      className={
        large
          ? 'inline-flex h-16 items-center gap-2 rounded-md bg-accent px-8 text-lg font-semibold text-accent-foreground hover:opacity-90'
          : 'font-semibold underline'
      }
    >
      {large && <SquarePen aria-hidden />}
      Raise an issue
    </Link>
  )
}

export function EmployeeHome() {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const [reload, setReload] = useState(0)
  const [data, setData] = useState<Page<Complaint>>()
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let current = true
    api<Page<Complaint>>(`/complaints?page=${page}&page_size=${PAGE_SIZE}`).then(
      (result) => current && setData(result),
      (error) => current && setProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [page, reload])

  const retry = useCallback(() => {
    setProblem('')
    setReload((n) => n + 1)
  }, [])

  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  return (
    <>
      <h1 className="text-2xl font-bold">Hello, {user?.full_name}</h1>
      <Card className="flex flex-col items-center gap-2 text-center">
        <RaiseLink large />
        <p className="text-sm text-muted-foreground">
          Describe the problem and attach a photo or screenshot if you have one.
        </p>
      </Card>

      <Card className="p-0">
        <h2 className="p-5 pb-3 text-lg font-semibold">My complaints</h2>
        {problem ? (
          <div className="p-4">
            <ErrorMessage message={problem} onRetry={retry} />
          </div>
        ) : !data ? (
          <Loading label="Loading your complaints…" />
        ) : data.total === 0 ? (
          <Empty title="You have not raised any complaints yet">
            <RaiseLink />
          </Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[56rem] text-left">
              <thead className="bg-muted text-sm">
                <tr>
                  {['Issue ID', 'Issue type', 'Description', 'Status', 'Reported on', 'Remark', 'Action by'].map(
                    (heading) => (
                      <th key={heading} scope="col" className="p-3">
                        {heading}
                      </th>
                    ),
                  )}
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
                    <td className="p-3">{c.issue_type.name}</td>
                    <td className="max-w-xs p-3">
                      <span className="line-clamp-2 break-words">{c.description}</span>
                    </td>
                    <td className="p-3">
                      <StatusBadge status={c.status} />
                    </td>
                    <td className="whitespace-nowrap p-3">{formatDate(c.reported_on)}</td>
                    <td className="max-w-xs p-3">
                      <span className="line-clamp-2 break-words">{c.remark ?? '-'}</span>
                    </td>
                    <td className="p-3">{c.action_by?.full_name ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
