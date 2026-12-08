// "Raise an issue": issue type, description and optional files.
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { Suggestions } from '@/components/ai/Suggestions'
import { FilePicker, type PickedFile } from '@/components/FilePicker'
import { ErrorMessage, Loading } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { SelectField, TextAreaField } from '@/components/ui/field'
import {
  api,
  ApiError,
  messageOf,
  uploadFile,
  type Complaint,
  type IssueType,
} from '@/lib/api'
import { MAX_DESCRIPTION, MAX_FILES } from '@/lib/complaints'

export interface CreatedState {
  created: true
  failed: { name: string; message: string }[]
}

export function NewComplaint() {
  const navigate = useNavigate()
  const [types, setTypes] = useState<IssueType[]>()
  const [loadProblem, setLoadProblem] = useState('')
  const [typeId, setTypeId] = useState('')
  // Filled in when coming from "Search" with a problem that had no answer.
  const start = (useLocation().state as { description?: string } | null)?.description ?? ''
  const [description, setDescription] = useState(start)
  const [files, setFiles] = useState<PickedFile[]>([])
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})

  const [reload, setReload] = useState(0)

  useEffect(() => {
    let current = true
    api<IssueType[]>('/issue-types').then(
      (result) => current && setTypes(result),
      (error) => current && setLoadProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [reload])

  const retry = useCallback(() => {
    setLoadProblem('')
    setReload((n) => n + 1)
  }, [])

  function setProgress(key: string, progress: number) {
    setFiles((list) => list.map((f) => (f.key === key ? { ...f, progress } : f)))
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setProblem('')
    if (!description.trim()) {
      setFields({ description: 'Please describe the problem.' })
      return
    }
    setFields({})
    setBusy(true)

    let complaint: Complaint
    try {
      complaint = await api<Complaint>('/complaints', 'POST', {
        issue_type_id: Number(typeId),
        description,
      })
    } catch (error) {
      setProblem(messageOf(error))
      if (error instanceof ApiError) setFields(error.fields)
      setBusy(false)
      return
    }

    // The complaint is saved. Files go one by one so each shows its progress.
    const failed: CreatedState['failed'] = []
    for (const { key, file } of files) {
      setProgress(key, 0)
      try {
        await uploadFile(`/complaints/${complaint.id}/files`, file, (p) => setProgress(key, p))
      } catch (error) {
        failed.push({ name: file.name, message: messageOf(error) })
      }
    }
    const state: CreatedState = { created: true, failed }
    navigate(`/complaints/${complaint.id}`, { state })
  }

  if (loadProblem) return <ErrorMessage message={loadProblem} onRetry={retry} />
  if (!types) return <Loading label="Loading the form…" />

  return (
    <>
      <h1 className="text-2xl font-bold">Raise an issue</h1>
      <Card>
        <form onSubmit={submit} className="space-y-5" noValidate>
          {problem && <ErrorMessage message={problem} />}
          <SelectField
            label="Issue type"
            required
            disabled={busy}
            error={fields.issue_type_id}
            value={typeId}
            onChange={(e) => setTypeId(e.target.value)}
          >
            <option value="" disabled>
              Choose the system or "Hardware"…
            </option>
            {types.map((type) => (
              <option key={type.id} value={type.id}>
                {type.name}
              </option>
            ))}
          </SelectField>
          <TextAreaField
            label="Describe the problem"
            required
            disabled={busy}
            maxLength={MAX_DESCRIPTION}
            hint={`What happened, any error message, and when it started. ${description.length}/${MAX_DESCRIPTION}`}
            error={fields.description}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <Suggestions text={description} />
          <FilePicker
            files={files}
            max={MAX_FILES}
            disabled={busy}
            onAdd={(added) => setFiles((list) => [...list, ...added])}
            onRemove={(key) => setFiles((list) => list.filter((f) => f.key !== key))}
          />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" variant="accent" disabled={busy || !typeId}>
              {busy ? (files.length ? 'Uploading…' : 'Sending…') : 'Submit complaint'}
            </Button>
            <Link
              to="/home"
              className="inline-flex h-11 items-center rounded-md border border-input bg-card px-4 font-semibold"
              aria-disabled={busy}
              onClick={(e) => busy && e.preventDefault()}
            >
              Cancel
            </Link>
          </div>
          {!typeId && <p className="text-sm text-muted-foreground">Choose an issue type to continue.</p>}
        </form>
      </Card>
    </>
  )
}
