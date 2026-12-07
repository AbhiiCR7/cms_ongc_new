// One version of a solution: its words, documents, state, and what the person may do.
import { Download, FileText } from 'lucide-react'
import { useState } from 'react'
import { DraftEditor } from '@/components/knowledge/DraftEditor'
import { ReviewPanel } from '@/components/knowledge/ReviewPanel'
import { VersionBadge } from '@/components/knowledge/VersionBadge'
import { ErrorMessage } from '@/components/states'
import { Button } from '@/components/ui/button'
import { api, messageOf, solutionFileUrl, type Solution, type SolutionVersion } from '@/lib/api'
import { formatDate, formatSize } from '@/lib/complaints'

interface Props {
  solutionId: number
  version: SolutionVersion
  onChanged: (solution: Solution, message?: string) => void
  onReload: () => void
}

export function VersionCard({ solutionId, version, onChanged, onReload }: Props) {
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)

  async function withdraw() {
    setBusy(true)
    setProblem('')
    try {
      onChanged(
        await api<Solution>(`/versions/${version.id}/withdraw`, 'POST'),
        'Taken back. It is a draft again.',
      )
    } catch (error) {
      setProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <article
      aria-label={`Version ${version.number}`}
      className="space-y-3 rounded-md border border-border p-4"
    >
      <header className="flex flex-wrap items-center gap-3">
        <h3 className="text-base font-semibold">Version {version.number}</h3>
        <VersionBadge status={version.status} />
        <span className="text-sm text-muted-foreground">
          Written by {version.author.full_name}, {formatDate(version.created_at)}
        </span>
      </header>

      {problem && <ErrorMessage message={problem} />}

      {version.can_edit ? (
        <DraftEditor
          solutionId={solutionId}
          version={version}
          onChanged={onChanged}
          onReload={onReload}
        />
      ) : (
        <>
          <p className="font-semibold">{version.title}</p>
          <p className="whitespace-pre-wrap break-words">{version.body}</p>
          {version.files.length > 0 && (
            <ul className="divide-y divide-border rounded-md border border-border">
              {version.files.map((file) => (
                <li key={file.id} className="flex flex-wrap items-center gap-3 p-3">
                  <FileText aria-hidden className="size-5 shrink-0 text-muted-foreground" />
                  <span className="min-w-0 flex-1 break-all">{file.name}</span>
                  <span className="text-sm text-muted-foreground">{formatSize(file.size)}</span>
                  <a
                    href={solutionFileUrl(file.id)}
                    download={file.name}
                    aria-label={`Download ${file.name}`}
                    className="inline-flex items-center gap-1 font-semibold underline"
                  >
                    <Download aria-hidden className="size-4" />
                    Download
                  </a>
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {version.reviewed_by && version.status !== 'pending' && (
        <p className="text-sm text-muted-foreground">
          {version.status === 'rejected' ? 'Sent back' : 'Approved'} by{' '}
          {version.reviewed_by.full_name}
          {version.reviewed_at && `, ${formatDate(version.reviewed_at)}`}
        </p>
      )}
      {version.reject_reason && (
        <p className="rounded-md bg-danger-soft p-3 text-danger">
          <span className="font-semibold">Reason: </span>
          {version.reject_reason}
        </p>
      )}

      {version.status === 'pending' && !version.can_review && !version.can_withdraw && (
        <p className="text-sm text-muted-foreground">Waiting for an approver.</p>
      )}
      {version.can_withdraw && (
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-sm text-muted-foreground">Waiting for an approver.</span>
          <Button variant="outline" size="sm" disabled={busy} onClick={withdraw}>
            Take it back
          </Button>
        </div>
      )}
      {version.can_review && <ReviewPanel versionId={version.id} onDone={onChanged} />}
    </article>
  )
}
