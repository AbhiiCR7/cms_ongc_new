// Write a new solution. It starts as a private draft; documents are added on the next screen.
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useAuth } from '@/auth/context'
import { ErrorMessage } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { SelectField, TextAreaField, TextField } from '@/components/ui/field'
import { api, ApiError, messageOf, type Solution, type SolutionTeam } from '@/lib/api'
import { MAX_BODY, MAX_TITLE, SOLUTION_TEAMS } from '@/lib/knowledge'

export function SolutionNew() {
  const { user } = useAuth()
  const navigate = useNavigate()
  // A team admin writes for their own team; the super admin chooses.
  const teams: SolutionTeam[] =
    user?.role === 'hardware_admin'
      ? ['hardware']
      : user?.role === 'software_admin'
        ? ['software']
        : ['hardware', 'software']
  const [title, setTitle] = useState('')
  const [team, setTeam] = useState<SolutionTeam>(teams[0])
  const [body, setBody] = useState('')
  const [complaint, setComplaint] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    setFields({})
    try {
      const made = await api<Solution>('/solutions', 'POST', {
        title: title.trim(),
        team,
        body: body.trim(),
        ...(complaint.trim() ? { complaint_id: Number(complaint) } : {}),
      })
      navigate(`/solutions/${made.id}`)
    } catch (error) {
      setProblem(messageOf(error))
      if (error instanceof ApiError) setFields(error.fields)
      setBusy(false)
    }
  }

  return (
    <>
      <h1 className="text-2xl font-bold">New solution</h1>
      <Card>
        <form onSubmit={save} className="space-y-4">
          {problem && <ErrorMessage message={problem} />}
          <TextField
            label="Title"
            value={title}
            maxLength={MAX_TITLE}
            error={fields.title}
            onChange={(e) => setTitle(e.target.value)}
          />
          {teams.length > 1 ? (
            <SelectField label="Team" value={team} onChange={(e) => setTeam(e.target.value as SolutionTeam)}>
              {teams.map((t) => (
                <option key={t} value={t}>
                  {SOLUTION_TEAMS[t]}
                </option>
              ))}
            </SelectField>
          ) : (
            <p>
              <span className="text-sm font-semibold">Team: </span>
              {SOLUTION_TEAMS[team]}
            </p>
          )}
          <TextAreaField
            label="Solution steps"
            hint={`Describe the fix step by step. Up to ${MAX_BODY} characters.`}
            value={body}
            maxLength={MAX_BODY}
            error={fields.body}
            className="min-h-48"
            onChange={(e) => setBody(e.target.value)}
          />
          <TextField
            label="Written from complaint number (optional)"
            hint="Only for a complaint your team handles. Approving the solution does not change the complaint."
            inputMode="numeric"
            value={complaint}
            error={fields.complaint_id}
            onChange={(e) => setComplaint(e.target.value.replace(/\D/g, ''))}
          />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={busy || !title.trim() || !body.trim()}>
              {busy ? 'Saving…' : 'Save as draft'}
            </Button>
            <Button variant="outline" disabled={busy} onClick={() => navigate('/solutions')}>
              Cancel
            </Button>
          </div>
        </form>
      </Card>
    </>
  )
}
