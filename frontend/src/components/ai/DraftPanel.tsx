// The AI side panel for support staff (Day 8). The AI writes a reply from approved
// solutions only; the employee sees nothing until a team admin approves it here.
import { Bot, RefreshCw } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { SourceList } from '@/components/ai/SourceList'
import { Empty, ErrorMessage, Loading, Success } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { TextAreaField } from '@/components/ui/field'
import {
  api,
  ApiError,
  LIVE_EVENT,
  messageOf,
  type AiDraft,
  type Complaint,
  type LiveEvent,
} from '@/lib/api'
import { formatDate } from '@/lib/complaints'
import { percent } from '@/lib/features'

const POLL_MS = 4000 // while the AI writes; a live event usually comes first
const MIN_REASON = 5

interface Props {
  complaint: Complaint
  onSaved: (result: Complaint, message: string) => void
  onStale: () => void
}

export function DraftPanel({ complaint, onSaved, onStale }: Props) {
  const [draft, setDraft] = useState<AiDraft | null>()
  const [problem, setProblem] = useState('')
  const [text, setText] = useState('')
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [reload, setReload] = useState(0)
  const shown = useRef('') // which draft (id:status) the reply box was filled from
  const open = !['RESOLVED', 'CLOSED'].includes(complaint.status)

  const load = useCallback(() => setReload((n) => n + 1), [])

  useEffect(() => {
    let current = true
    api<AiDraft | null>(`/complaints/${complaint.id}/draft`).then(
      (result) => {
        if (!current) return
        setDraft(result)
        // Replace the reply box only when the draft itself changed (new draft or new
        // status). A repeated live event must never wipe what the admin is typing (Day 10).
        const key = result ? `${result.id}:${result.status}` : ''
        if (key !== shown.current) {
          shown.current = key
          setText(result?.text ?? '')
        }
        setProblem('')
      },
      (error) => current && setProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [complaint.id, reload])

  useEffect(() => {
    const onLive = (event: Event) => {
      const live = (event as CustomEvent<LiveEvent>).detail
      if (live?.complaint_id === complaint.id && live.type.startsWith('draft.')) load()
    }
    window.addEventListener(LIVE_EVENT, onLive)
    const poll = draft?.status === 'generating' ? window.setInterval(load, POLL_MS) : undefined
    return () => {
      window.removeEventListener(LIVE_EVENT, onLive)
      window.clearInterval(poll)
    }
  }, [complaint.id, draft?.status, load])

  async function act(run: () => Promise<void>) {
    setBusy(true)
    setProblem('')
    setNotice('')
    try {
      await run()
    } catch (error) {
      if (error instanceof ApiError && error.code === 'stale_version') onStale()
      else setProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  const requestNew = () =>
    act(async () => {
      const result = await api<AiDraft>(`/complaints/${complaint.id}/draft`, 'POST')
      setDraft(result)
      setText('')
      setRejecting(false)
    })

  function approve(event: FormEvent) {
    event.preventDefault()
    if (!draft) return
    act(async () => {
      const result = await api<Complaint>(`/drafts/${draft.id}/approve`, 'POST', {
        version: complaint.version,
        text: text.trim(),
      })
      onSaved(result, 'The reply was sent to the employee and the complaint is resolved.')
      load()
    })
  }

  function reject(event: FormEvent) {
    event.preventDefault()
    if (!draft) return
    act(async () => {
      const result = await api<AiDraft>(`/drafts/${draft.id}/reject`, 'POST', { reason: reason.trim() })
      setDraft(result)
      setRejecting(false)
      setReason('')
      setNotice('The draft was rejected. The employee did not see it.')
    })
  }

  const newDraftButton = open && (
    <Button variant="outline" size="sm" disabled={busy} onClick={requestNew}>
      <RefreshCw aria-hidden className="size-4" />
      Write a new draft
    </Button>
  )

  return (
    <Card className="space-y-4" aria-labelledby="ai-draft-heading">
      <div className="flex flex-wrap items-center gap-2">
        <Bot aria-hidden className="size-5 text-accent" />
        <h2 id="ai-draft-heading" className="text-lg font-semibold">
          AI draft reply
        </h2>
        {draft?.best_score != null && (
          <span className="text-sm text-muted-foreground">closest solution: {percent(draft.best_score)}</span>
        )}
      </div>
      {notice && <Success message={notice} />}
      {problem && <ErrorMessage message={problem} onRetry={draft === undefined ? load : undefined} />}

      {draft === undefined && !problem && <Loading label="Loading the AI draft…" />}

      {draft === null && (
        <Empty title="No AI draft for this complaint">
          {newDraftButton}
        </Empty>
      )}

      {draft?.status === 'generating' && (
        <Loading label="The AI is writing a draft from approved solutions. This can take a minute…" />
      )}

      {draft?.status === 'pending' && (
        <form onSubmit={approve} className="space-y-4">
          <p className="rounded-md bg-warning-soft p-3 text-warning">
            Check the reply before sending it. The employee sees nothing until you approve.
            You may edit it.
          </p>
          <TextAreaField
            label="Reply to the employee"
            value={text}
            maxLength={5000}
            disabled={!draft.can_review || busy}
            onChange={(e) => setText(e.target.value)}
          />
          <SourceList sources={draft.sources} />
          {draft.can_review && !rejecting && (
            <div className="flex flex-wrap gap-3">
              <Button type="submit" variant="accent" disabled={busy || !text.trim()}>
                {busy ? 'Sending…' : 'Approve and send'}
              </Button>
              <Button variant="outline" disabled={busy} onClick={() => setRejecting(true)}>
                Reject…
              </Button>
              {newDraftButton}
            </div>
          )}
        </form>
      )}

      {draft?.status === 'pending' && rejecting && (
        <form onSubmit={reject} className="space-y-3 rounded-md border border-border p-4">
          <TextAreaField
            label="Why is this draft wrong?"
            hint={`At least ${MIN_REASON} characters. Kept for the team; the employee never sees it.`}
            value={reason}
            maxLength={1000}
            className="min-h-24"
            onChange={(e) => setReason(e.target.value)}
          />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={busy || reason.trim().length < MIN_REASON}>
              Reject the draft
            </Button>
            <Button variant="outline" disabled={busy} onClick={() => setRejecting(false)}>
              Cancel
            </Button>
          </div>
        </form>
      )}

      {draft?.status === 'no_match' && (
        <div className="space-y-3">
          <div className="rounded-md bg-warning-soft p-3 text-warning">
            <p className="font-semibold">{draft.note}</p>
            <p>
              The AI did not write an answer, so nothing was invented. Please handle this complaint
              yourself. If you write a solution for it, the AI can use it next time.
            </p>
          </div>
          <SourceList sources={draft.sources} label="Closest solutions (not close enough)" />
          {newDraftButton}
        </div>
      )}

      {draft?.status === 'failed' && (
        <div className="space-y-3">
          <ErrorMessage message={draft.note ?? 'The AI draft failed.'} />
          {newDraftButton}
        </div>
      )}

      {draft?.status === 'approved' && (
        <div className="space-y-3">
          <Success
            message={`Sent to the employee by ${draft.reviewed_by?.full_name} on ${formatDate(draft.reviewed_at!)}.`}
          />
          <p className="whitespace-pre-wrap break-words">{draft.final_text}</p>
          <SourceList sources={draft.sources.filter((s) => s.cited)} />
          {newDraftButton}
        </div>
      )}

      {draft?.status === 'rejected' && (
        <div className="space-y-3">
          <p>
            Rejected by {draft.reviewed_by?.full_name}: {draft.reject_reason}
          </p>
          {newDraftButton}
        </div>
      )}
    </Card>
  )
}
