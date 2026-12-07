// One solution: what it says now, every version, and what the person may do next.
import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { useAuth } from '@/auth/context'
import { RetireForm } from '@/components/knowledge/RetireForm'
import { VersionCard } from '@/components/knowledge/VersionCard'
import { ErrorMessage, Loading, Success } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { api, ApiError, messageOf, type Solution } from '@/lib/api'
import { formatDate } from '@/lib/complaints'
import { SOLUTION_TEAMS } from '@/lib/knowledge'
import { HOME_PATH } from '@/lib/roles'

export function SolutionDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const [solution, setSolution] = useState<Solution>()
  const [problem, setProblem] = useState<unknown>(null)
  const [notice, setNotice] = useState('')
  const [actionProblem, setActionProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let current = true
    api<Solution>(`/solutions/${id}`).then(
      (result) => current && setSolution(result),
      (error) => current && setProblem(error),
    )
    return () => {
      current = false
    }
  }, [id, reload])

  const load = useCallback(() => {
    setProblem(null)
    setReload((n) => n + 1)
  }, [])

  function changed(result: Solution, message?: string) {
    setSolution(result)
    setActionProblem('')
    if (message) setNotice(message)
  }

  async function start(path: 'versions' | 'restore', message: string) {
    setBusy(true)
    setActionProblem('')
    try {
      changed(await api<Solution>(`/solutions/${id}/${path}`, 'POST'), message)
    } catch (error) {
      setActionProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  if (problem) {
    if (problem instanceof ApiError && problem.status === 404) {
      return (
        <Card>
          <h1 className="text-2xl font-bold">Solution not found</h1>
          <p className="my-3">It does not exist, or you cannot see it.</p>
          <Link to={user ? HOME_PATH[user.role] : '/'} className="font-semibold underline">
            Go to my home page
          </Link>
        </Card>
      )
    }
    return <ErrorMessage message={messageOf(problem)} onRetry={load} />
  }
  if (!solution) return <Loading label="Loading the solution…" />

  const retired = solution.status === 'retired'
  const versions = [...solution.versions].reverse() // newest first

  return (
    <>
      {notice && <Success message={notice} />}
      {actionProblem && <ErrorMessage message={actionProblem} />}

      <div className="space-y-2">
        <h1 className="text-2xl font-bold">{solution.title}</h1>
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-muted-foreground">
          <span>{SOLUTION_TEAMS[solution.team]}</span>
          <span>Started by {solution.created_by.full_name}</span>
          <span>{formatDate(solution.created_at)}</span>
          <span className={retired ? 'font-semibold text-danger' : 'font-semibold text-success'}>
            {retired ? 'Retired (not searchable)' : 'Active'}
          </span>
          {solution.complaint_id && (
            <Link to={`/complaints/${solution.complaint_id}`} className="underline">
              From complaint #{solution.complaint_id}
            </Link>
          )}
        </p>
      </div>

      {retired && solution.retire_reason && (
        <p className="rounded-md bg-danger-soft p-3 text-danger">
          <span className="font-semibold">Retired: </span>
          {solution.retire_reason}
          {solution.can_restore && ' To bring it back, start a new version and have it approved.'}
        </p>
      )}

      {(solution.can_new_version || solution.can_restore || solution.can_retire) && (
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold">Actions</h2>
          <div className="flex flex-wrap gap-3">
            {solution.can_new_version && (
              <Button disabled={busy} onClick={() => start('versions', 'A new draft was started from the latest version.')}>
                Start a new version
              </Button>
            )}
            {solution.can_restore && (
              <Button disabled={busy} onClick={() => start('restore', 'A new draft was started. It goes live when it is approved.')}>
                Restore with a new version
              </Button>
            )}
          </div>
          {solution.can_retire && <RetireForm solutionId={solution.id} onDone={changed} />}
        </Card>
      )}

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Versions</h2>
        {versions.map((version) => (
          <VersionCard
            key={`${version.id}-${version.status}`}
            solutionId={solution.id}
            version={version}
            onChanged={changed}
            onReload={load}
          />
        ))}
      </Card>
    </>
  )
}
