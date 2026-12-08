// One complaint: details, files, messages and history. Support staff also
// get the panel to move it on (ManagePanel).
import { Download, FileText } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { useAuth } from '@/auth/context'
import { AnswerCard } from '@/components/ai/AnswerCard'
import { DraftPanel } from '@/components/ai/DraftPanel'
import { FeedbackPanel } from '@/components/complaint/FeedbackPanel'
import { HistoryList } from '@/components/complaint/HistoryList'
import { ManagePanel } from '@/components/complaint/ManagePanel'
import { Messages } from '@/components/complaint/Messages'
import { FilePicker, type PickedFile } from '@/components/FilePicker'
import { StatusBadge } from '@/components/StatusBadge'
import { Empty, ErrorMessage, Loading, Success } from '@/components/states'
import { Card } from '@/components/ui/card'
import { api, ApiError, fileUrl, messageOf, uploadFile, type Complaint } from '@/lib/api'
import { formatDate, formatSize, MAX_FILES, PRIORITY_LABELS, TEAM_LABELS } from '@/lib/complaints'
import { HOME_PATH } from '@/lib/roles'
import type { CreatedState } from './NewComplaint'

export function ComplaintDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  // Set by the "Raise an issue" page right after creating the complaint.
  const state = useLocation().state as Partial<CreatedState> | null
  const created = state?.created ? (state as CreatedState) : null
  const [complaint, setComplaint] = useState<Complaint>()
  const [problem, setProblem] = useState<unknown>(null)
  const [uploading, setUploading] = useState<PickedFile[]>([])
  const [uploadNotice, setUploadNotice] = useState('')
  const [notice, setNotice] = useState('')

  const [reload, setReload] = useState(0)

  useEffect(() => {
    let current = true
    api<Complaint>(`/complaints/${id}`).then(
      (result) => current && setComplaint(result),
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

  async function addFiles(picked: PickedFile[]) {
    setUploadNotice('')
    setUploading(picked.map((p) => ({ ...p, progress: 0 })))
    let done = 0
    for (const { key, file } of picked) {
      try {
        await uploadFile(`/complaints/${id}/files`, file, (progress) =>
          setUploading((list) => list.map((p) => (p.key === key ? { ...p, progress } : p))),
        )
        done++
        setUploading((list) => list.filter((p) => p.key !== key))
      } catch (error) {
        setUploading((list) =>
          list.map((p) => (p.key === key ? { ...p, error: messageOf(error) } : p)),
        )
      }
    }
    if (done) setUploadNotice(`${done} file${done > 1 ? 's' : ''} attached.`)
    load()
  }

  function saved(result: Complaint, message: string) {
    setComplaint(result)
    setNotice(message)
  }

  if (problem) {
    if (problem instanceof ApiError && problem.status === 404) {
      return (
        <Card>
          <h1 className="text-2xl font-bold">Complaint not found</h1>
          <p className="my-3">It does not exist, or you cannot see it.</p>
          <Link to={user ? HOME_PATH[user.role] : '/'} className="font-semibold underline">
            Go to my home page
          </Link>
        </Card>
      )
    }
    return <ErrorMessage message={messageOf(problem)} onRetry={load} />
  }
  if (!complaint) return <Loading label="Loading the complaint…" />

  const canAdd = complaint.status !== 'CLOSED' && complaint.files.length < MAX_FILES
  const details: [string, string][] = [
    ['Issue type', complaint.issue_type.name],
    ['Reported on', formatDate(complaint.reported_on)],
    ['Raised by', complaint.user.full_name],
    ['Handled by', TEAM_LABELS[complaint.team]],
    ['Action by', complaint.action_by?.full_name ?? 'Not assigned yet'],
    ['Priority', PRIORITY_LABELS[complaint.priority]],
    ['Last update', formatDate(complaint.updated_at)],
  ]

  return (
    <>
      {created && (
        <Success
          message={`Complaint #${complaint.id} has been raised. ${
            complaint.team === 'uncertain'
              ? 'The support teams will decide who handles it.'
              : `The ${TEAM_LABELS[complaint.team].toLowerCase()} will look at it.`
          }`}
        />
      )}
      {created && created.failed.length > 0 && (
        <div role="alert" className="rounded-md bg-danger-soft p-3 text-danger">
          <p className="font-semibold">These files could not be attached. You can add them below.</p>
          <ul className="list-inside list-disc">
            {created.failed.map((f) => (
              <li key={f.name}>
                {f.name}: {f.message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {notice && <Success message={notice} />}
      {complaint.status === 'WAITING_FOR_EMPLOYEE' && complaint.user.id === user?.id && (
        <div role="status" className="rounded-md bg-warning-soft p-3 font-semibold text-warning">
          The support team needs more information from you. Please reply under Messages.
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold">Complaint #{complaint.id}</h1>
        <StatusBadge status={complaint.status} />
      </div>

      <Card>
        <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
          {details.map(([label, value]) => (
            <div key={label}>
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className="font-semibold">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>

      <AnswerCard complaintId={complaint.id} version={complaint.version} />

      {complaint.can_confirm && (
        <FeedbackPanel
          complaint={complaint}
          onSaved={saved}
          onStale={() => {
            load()
            setNotice('This complaint has just changed. The latest version is shown.')
          }}
        />
      )}

      <Card>
        <h2 className="mb-2 text-lg font-semibold">Description</h2>
        <p className="whitespace-pre-wrap break-words">{complaint.description}</p>
      </Card>

      {complaint.can_manage && (
        <DraftPanel
          complaint={complaint}
          onSaved={saved}
          onStale={() => {
            load()
            setNotice('Someone else changed this complaint a moment ago. Check it and try again.')
          }}
        />
      )}

      {complaint.can_manage ? (
        <ManagePanel
          complaint={complaint}
          onSaved={saved}
          onStale={() => {
            load()
            setNotice(
              'Someone else changed this complaint a moment ago. The latest version is shown; please check it and try again.',
            )
          }}
        />
      ) : (
        <Card>
          <h2 className="mb-2 text-lg font-semibold">Remark (action taken)</h2>
          <p className="whitespace-pre-wrap break-words">
            {complaint.remark ?? 'No action recorded yet.'}
          </p>
        </Card>
      )}

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Files</h2>
        {uploadNotice && <Success message={uploadNotice} />}
        {complaint.files.length === 0 ? (
          <Empty title="No files attached" />
        ) : (
          <ul className="divide-y divide-border rounded-md border border-border">
            {complaint.files.map((file) => (
              <li key={file.id} className="flex flex-wrap items-center gap-3 p-3">
                <FileText aria-hidden className="size-5 shrink-0 text-muted-foreground" />
                <span className="min-w-0 flex-1 break-all">{file.name}</span>
                <span className="text-sm text-muted-foreground">{formatSize(file.size)}</span>
                <a
                  href={fileUrl(file.id)}
                  download={file.name}
                  className="inline-flex items-center gap-1 font-semibold underline"
                  aria-label={`Download ${file.name}`}
                >
                  <Download aria-hidden className="size-4" />
                  Download
                </a>
              </li>
            ))}
          </ul>
        )}
        {canAdd ? (
          <FilePicker
            files={uploading}
            max={MAX_FILES - complaint.files.length}
            disabled={uploading.some((p) => p.progress !== undefined && !p.error && p.progress < 1)}
            onAdd={addFiles}
          />
        ) : (
          <p className="text-sm text-muted-foreground">
            {complaint.status === 'CLOSED'
              ? 'This complaint is closed, so no more files can be added.'
              : `The limit of ${MAX_FILES} files has been reached.`}
          </p>
        )}
      </Card>

      <Messages
        complaintId={complaint.id}
        canManage={complaint.can_manage}
        closed={complaint.status === 'CLOSED'}
        version={complaint.version}
      />
      <HistoryList complaintId={complaint.id} version={complaint.updated_at} />
    </>
  )
}
