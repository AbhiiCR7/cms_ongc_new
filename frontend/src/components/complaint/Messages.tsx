// Messages between the employee and the support team.
// Internal notes are for staff; the backend never sends them to employees.
import { Lock } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Empty, ErrorMessage, Loading } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { TextAreaField } from '@/components/ui/field'
import { api, messageOf, type Comment } from '@/lib/api'
import { formatDate, MAX_COMMENT } from '@/lib/complaints'
import { cn } from '@/lib/utils'

interface Props {
  complaintId: number
  canManage: boolean
  closed: boolean
  version: number // changes whenever the complaint changes: reload the messages
}

export function Messages({ complaintId, canManage, closed, version }: Props) {
  const [comments, setComments] = useState<Comment[]>()
  const [problem, setProblem] = useState('')
  const [reload, setReload] = useState(0)
  const [text, setText] = useState('')
  const [internal, setInternal] = useState(false)
  const [busy, setBusy] = useState(false)
  const [sendProblem, setSendProblem] = useState('')

  useEffect(() => {
    let current = true
    api<Comment[]>(`/complaints/${complaintId}/comments`).then(
      (list) => current && setComments(list),
      (error) => current && setProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [complaintId, reload, version])

  const retry = useCallback(() => {
    setProblem('')
    setReload((n) => n + 1)
  }, [])

  async function send(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setSendProblem('')
    try {
      const added = await api<Comment>(`/complaints/${complaintId}/comments`, 'POST', {
        text: text.trim(),
        internal,
      })
      setComments((list) => [...(list ?? []), added])
      setText('')
      setInternal(false)
    } catch (error) {
      setSendProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="space-y-4">
      <h2 className="text-lg font-semibold">Messages</h2>
      {problem ? (
        <ErrorMessage message={problem} onRetry={retry} />
      ) : !comments ? (
        <Loading label="Loading messages…" />
      ) : comments.length === 0 ? (
        <Empty title="No messages yet" />
      ) : (
        <ol className="space-y-3" aria-label="Messages">
          {comments.map((c) => (
            <li
              key={c.id}
              className={cn(
                'rounded-md border p-3',
                c.internal ? 'border-warning bg-warning-soft' : 'border-border',
              )}
            >
              <p className="mb-1 flex flex-wrap items-center gap-x-2 text-sm text-muted-foreground">
                <span className="font-semibold text-foreground">{c.author.full_name}</span>
                <span>{formatDate(c.created_at)}</span>
                {c.internal && (
                  <span className="inline-flex items-center gap-1 font-semibold text-warning">
                    <Lock aria-hidden className="size-3.5" />
                    Internal note
                  </span>
                )}
              </p>
              <p className="whitespace-pre-wrap break-words">{c.text}</p>
            </li>
          ))}
        </ol>
      )}

      {closed ? (
        <p className="text-sm text-muted-foreground">This complaint is closed.</p>
      ) : (
        <form onSubmit={send} className="space-y-3">
          {sendProblem && <ErrorMessage message={sendProblem} />}
          <TextAreaField
            label={internal ? 'Internal note' : 'Write a message'}
            hint={`Up to ${MAX_COMMENT} characters.`}
            value={text}
            maxLength={MAX_COMMENT}
            className="min-h-24"
            onChange={(e) => setText(e.target.value)}
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            {canManage ? (
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  className="size-5"
                  checked={internal}
                  onChange={(e) => setInternal(e.target.checked)}
                />
                Internal note (only support staff can see it)
              </label>
            ) : (
              <span />
            )}
            <Button type="submit" disabled={busy || !text.trim()}>
              {busy ? 'Sending…' : internal ? 'Save note' : 'Send message'}
            </Button>
          </div>
        </form>
      )}
    </Card>
  )
}
