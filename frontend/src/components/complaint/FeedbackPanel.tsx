// "Is it fixed?" for the person who raised a resolved complaint.
// Yes closes the complaint. No reopens it and needs a short reason.
import { useState, type FormEvent } from 'react'
import { ErrorMessage } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { TextAreaField } from '@/components/ui/field'
import { api, ApiError, messageOf, type Complaint } from '@/lib/api'

const MIN_REASON = 5

interface Props {
  complaint: Complaint
  onSaved: (result: Complaint, message: string) => void
  onStale: () => void
}

export function FeedbackPanel({ complaint, onSaved, onStale }: Props) {
  const [asking, setAsking] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')

  async function answer(solved: boolean) {
    setBusy(true)
    setProblem('')
    try {
      const result = await api<Complaint>(`/complaints/${complaint.id}/feedback`, 'POST', {
        version: complaint.version,
        solved,
        ...(solved ? {} : { reason: reason.trim() }),
      })
      onSaved(
        result,
        solved
          ? 'Thank you. The complaint is closed.'
          : 'The complaint has been reopened. The support team has been told.',
      )
    } catch (error) {
      if (error instanceof ApiError && error.code === 'stale_version') onStale()
      else setProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (reason.trim().length >= MIN_REASON) answer(false)
  }

  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-semibold">Did this solve your problem?</h2>
      <p>The support team marked this complaint as resolved. Please tell us if it is fixed.</p>
      {problem && <ErrorMessage message={problem} />}
      {asking ? (
        <form onSubmit={submit} className="space-y-3">
          <TextAreaField
            label="What is still wrong?"
            hint={`At least ${MIN_REASON} characters. The support team will read this.`}
            value={reason}
            maxLength={1000}
            className="min-h-24"
            onChange={(e) => setReason(e.target.value)}
          />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={busy || reason.trim().length < MIN_REASON}>
              {busy ? 'Sending…' : 'Reopen the complaint'}
            </Button>
            <Button variant="outline" disabled={busy} onClick={() => setAsking(false)}>
              Back
            </Button>
          </div>
        </form>
      ) : (
        <div className="flex flex-wrap gap-3">
          <Button variant="accent" disabled={busy} onClick={() => answer(true)}>
            {busy ? 'Saving…' : 'Yes, it is fixed'}
          </Button>
          <Button variant="outline" disabled={busy} onClick={() => setAsking(true)}>
            No, it is not fixed
          </Button>
        </div>
      )}
    </Card>
  )
}
