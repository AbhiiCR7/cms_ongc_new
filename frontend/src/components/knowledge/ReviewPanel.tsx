// The approver's decision on a pending version. Approving asks for the password again
// (step-up), so a stolen open session alone cannot publish knowledge.
import { useState, type FormEvent } from 'react'
import { ErrorMessage } from '@/components/states'
import { Button } from '@/components/ui/button'
import { TextAreaField, TextField } from '@/components/ui/field'
import { api, messageOf, type Solution } from '@/lib/api'
import { MIN_REASON } from '@/lib/knowledge'

interface Props {
  versionId: number
  onDone: (solution: Solution, message: string) => void
}

export function ReviewPanel({ versionId, onDone }: Props) {
  const [mode, setMode] = useState<'approve' | 'reject' | null>(null)
  const [password, setPassword] = useState('')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')

  async function send(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    try {
      if (mode === 'approve') {
        const result = await api<Solution>(`/versions/${versionId}/approve`, 'POST', { password })
        onDone(result, 'Approved. This version is now live and searchable.')
      } else {
        const result = await api<Solution>(`/versions/${versionId}/reject`, 'POST', {
          reason: reason.trim(),
        })
        onDone(result, 'Sent back to the author with your reason.')
      }
    } catch (error) {
      setProblem(messageOf(error))
      setPassword('') // never keep a typed password after a failure
    } finally {
      setBusy(false)
    }
  }

  if (!mode) {
    return (
      <div className="flex flex-wrap gap-3">
        <Button variant="accent" onClick={() => setMode('approve')}>
          Approve…
        </Button>
        <Button variant="outline" onClick={() => setMode('reject')}>
          Send back…
        </Button>
      </div>
    )
  }

  return (
    <form onSubmit={send} className="space-y-3 rounded-md border border-border p-4">
      {problem && <ErrorMessage message={problem} />}
      {mode === 'approve' ? (
        <TextField
          label="Type your password to approve"
          hint="You approve this exact version. Once approved it is live and cannot be edited."
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      ) : (
        <TextAreaField
          label="What must the author change?"
          hint={`At least ${MIN_REASON} characters. The author will read this.`}
          value={reason}
          maxLength={1000}
          className="min-h-24"
          onChange={(e) => setReason(e.target.value)}
        />
      )}
      <div className="flex flex-wrap gap-3">
        <Button
          type="submit"
          variant={mode === 'approve' ? 'accent' : 'primary'}
          disabled={busy || (mode === 'approve' ? !password : reason.trim().length < MIN_REASON)}
        >
          {busy ? 'Saving…' : mode === 'approve' ? 'Approve this version' : 'Send back'}
        </Button>
        <Button variant="outline" disabled={busy} onClick={() => setMode(null)}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
