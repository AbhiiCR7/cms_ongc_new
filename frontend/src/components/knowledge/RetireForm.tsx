// Retiring takes a solution out of search. It asks for the password again and a reason.
import { useState, type FormEvent } from 'react'
import { ErrorMessage } from '@/components/states'
import { Button } from '@/components/ui/button'
import { TextAreaField, TextField } from '@/components/ui/field'
import { api, messageOf, type Solution } from '@/lib/api'
import { MIN_REASON } from '@/lib/knowledge'

interface Props {
  solutionId: number
  onDone: (solution: Solution, message: string) => void
}

export function RetireForm({ solutionId, onDone }: Props) {
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')

  async function send(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    try {
      const result = await api<Solution>(`/solutions/${solutionId}/retire`, 'POST', {
        password,
        reason: reason.trim(),
      })
      onDone(result, 'Retired. It no longer appears in search.')
    } catch (error) {
      setProblem(messageOf(error))
      setPassword('')
    } finally {
      setBusy(false)
    }
  }

  if (!open) {
    return (
      <Button variant="outline" onClick={() => setOpen(true)}>
        Retire this solution…
      </Button>
    )
  }

  return (
    <form onSubmit={send} className="space-y-3 rounded-md border border-border p-4">
      {problem && <ErrorMessage message={problem} />}
      <TextAreaField
        label="Why is it being retired?"
        hint={`At least ${MIN_REASON} characters. Shown on the solution.`}
        value={reason}
        maxLength={1000}
        className="min-h-20"
        onChange={(e) => setReason(e.target.value)}
      />
      <TextField
        label="Type your password to retire"
        type="password"
        autoComplete="current-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
      />
      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={busy || !password || reason.trim().length < MIN_REASON}>
          {busy ? 'Saving…' : 'Retire'}
        </Button>
        <Button variant="outline" disabled={busy} onClick={() => setOpen(false)}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
