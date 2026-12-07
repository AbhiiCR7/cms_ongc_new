// For support staff only: move the status on, and change the details
// (issue type, team, priority, Action by, remark). The backend checks every
// rule again; this panel only shows what the backend said is allowed.
import { useEffect, useState, type FormEvent } from 'react'
import { ErrorMessage } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { SelectField, TextAreaField, TextField } from '@/components/ui/field'
import {
  api,
  ApiError,
  messageOf,
  type Complaint,
  type IssueType,
  type PersonRef,
  type Priority,
  type Status,
  type Team,
} from '@/lib/api'
import {
  MAX_REMARK,
  PRIORITY_LABELS,
  STATUS_ACTIONS,
  STATUS_LABELS,
  TEAM_LABELS,
} from '@/lib/complaints'

interface Props {
  complaint: Complaint
  onSaved: (complaint: Complaint, notice: string) => void
  onStale: () => void // someone else changed the complaint first: load the latest
}

// Someone else saved first: the server refuses, and we fetch the latest version.
function isStale(error: unknown) {
  return error instanceof ApiError && error.code === 'stale_version'
}

export function ManagePanel({ complaint, onSaved, onStale }: Props) {
  return (
    <>
      <StatusActions complaint={complaint} onSaved={onSaved} onStale={onStale} />
      {complaint.status !== 'CLOSED' && (
        // key: a fresh form with the saved values after every change.
        <DetailsForm
          key={complaint.version}
          complaint={complaint}
          onSaved={onSaved}
          onStale={onStale}
        />
      )}
    </>
  )
}

function StatusActions({ complaint, onSaved, onStale }: Props) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const needsRemark = complaint.next_statuses.includes('RESOLVED') && !complaint.remark

  async function move(status: Status) {
    setBusy(true)
    setProblem('')
    try {
      const saved = await api<Complaint>(`/complaints/${complaint.id}/status`, 'POST', {
        version: complaint.version,
        status,
        note: note.trim() || undefined,
      })
      setNote('')
      onSaved(saved, `Status changed to "${STATUS_LABELS[status]}".`)
    } catch (error) {
      if (isStale(error)) return onStale()
      setProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="space-y-4">
      <h2 className="text-lg font-semibold">Next step</h2>
      {problem && <ErrorMessage message={problem} />}
      <TextField
        label="Note for the history (optional)"
        value={note}
        maxLength={1000}
        onChange={(e) => setNote(e.target.value)}
      />
      <div className="flex flex-wrap gap-2">
        {complaint.next_statuses.map((status, index) => (
          <Button
            key={status}
            variant={index === 0 ? 'primary' : 'outline'}
            disabled={busy || (status === 'RESOLVED' && needsRemark)}
            onClick={() => move(status)}
          >
            {status === 'ASSIGNED' && !complaint.action_by ? 'Take it' : STATUS_ACTIONS[status]}
          </Button>
        ))}
      </div>
      {needsRemark && (
        <p className="text-sm text-muted-foreground">
          To mark it resolved, first save the remark (action taken) below.
        </p>
      )}
    </Card>
  )
}

function DetailsForm({ complaint, onSaved, onStale }: Props) {
  const [types, setTypes] = useState<IssueType[]>([])
  const [people, setPeople] = useState<PersonRef[]>([])
  const [typeId, setTypeId] = useState(String(complaint.issue_type.id))
  const [team, setTeam] = useState<Team>(complaint.team)
  const [priority, setPriority] = useState<Priority>(complaint.priority)
  const [actionBy, setActionBy] = useState(String(complaint.action_by?.id ?? ''))
  const [remark, setRemark] = useState(complaint.remark ?? '')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})

  useEffect(() => {
    api<IssueType[]>('/issue-types').then(setTypes, () => setTypes([]))
    api<PersonRef[]>(`/complaints/${complaint.id}/assignees`).then(setPeople, () => setPeople([]))
  }, [complaint.id])

  // Only what was changed is sent, so nothing is overwritten by accident.
  const changes: Record<string, unknown> = { version: complaint.version }
  if (typeId !== String(complaint.issue_type.id)) changes.issue_type_id = Number(typeId)
  if (team !== complaint.team) changes.team = team
  if (priority !== complaint.priority) changes.priority = priority
  if (actionBy && actionBy !== String(complaint.action_by?.id ?? '')) {
    changes.action_by_id = Number(actionBy)
  }
  if (remark.trim() !== (complaint.remark ?? '')) changes.remark = remark.trim()
  const changed = Object.keys(changes).length > 1 // more than just the version
  const teamChanging = changes.team !== undefined
  const pickedType = types.find((t) => String(t.id) === typeId)

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    setFields({})
    try {
      const saved = await api<Complaint>(`/complaints/${complaint.id}`, 'PATCH', changes)
      onSaved(
        saved,
        saved.can_manage
          ? 'Changes saved.'
          : `Changes saved. The complaint now belongs to the ${TEAM_LABELS[saved.team].toLowerCase()} and has left your queue.`,
      )
    } catch (error) {
      if (isStale(error)) return onStale()
      setProblem(messageOf(error))
      if (error instanceof ApiError) setFields(error.fields)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <form onSubmit={save} className="space-y-4">
        <h2 className="text-lg font-semibold">Details</h2>
        {problem && <ErrorMessage message={problem} />}
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label="Issue type"
            value={typeId}
            error={fields.issue_type_id}
            onChange={(e) => {
              setTypeId(e.target.value)
              // Software and hardware types decide the team, like on the server.
              const type = types.find((t) => String(t.id) === e.target.value)
              if (type && type.team !== 'uncertain') setTeam(type.team)
            }}
          >
            {types.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            label="Team"
            value={team}
            error={fields.team}
            hint={
              pickedType && pickedType.team !== 'uncertain'
                ? `${pickedType.name} always goes to the ${TEAM_LABELS[pickedType.team].toLowerCase()}.`
                : undefined
            }
            disabled={pickedType !== undefined && pickedType.team !== 'uncertain'}
            onChange={(e) => setTeam(e.target.value as Team)}
          >
            {(['hardware', 'software', 'uncertain'] as const).map((t) => (
              <option key={t} value={t}>
                {TEAM_LABELS[t]}
              </option>
            ))}
          </SelectField>
          <SelectField
            label="Priority"
            value={priority}
            error={fields.priority}
            onChange={(e) => setPriority(e.target.value as Priority)}
          >
            {(['low', 'medium', 'high'] as const).map((p) => (
              <option key={p} value={p}>
                {PRIORITY_LABELS[p]}
              </option>
            ))}
          </SelectField>
          <SelectField
            label="Action by"
            value={actionBy}
            error={fields.action_by_id}
            hint={teamChanging ? 'Save the new team first, then choose a person.' : undefined}
            disabled={teamChanging}
            onChange={(e) => setActionBy(e.target.value)}
          >
            <option value="" disabled>
              Not assigned yet
            </option>
            {people.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name}
              </option>
            ))}
          </SelectField>
        </div>
        <TextAreaField
          label="Remark (action taken)"
          hint="The employee sees this. It also goes into the Word report."
          value={remark}
          maxLength={MAX_REMARK}
          error={fields.remark}
          className="min-h-24"
          onChange={(e) => setRemark(e.target.value)}
        />
        <Button type="submit" disabled={!changed || busy}>
          {busy ? 'Saving…' : 'Save changes'}
        </Button>
      </form>
    </Card>
  )
}
