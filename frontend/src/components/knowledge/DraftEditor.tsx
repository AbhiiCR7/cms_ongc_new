// The author's draft: edit the words, attach documents, then send for approval.
// A draft is private to its author until it is submitted.
import { FileText, X } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { FilePicker, type PickedFile } from '@/components/FilePicker'
import { ErrorMessage } from '@/components/states'
import { Button } from '@/components/ui/button'
import { TextAreaField, TextField } from '@/components/ui/field'
import {
  api,
  messageOf,
  solutionFileUrl,
  uploadFile,
  type Solution,
  type SolutionVersion,
} from '@/lib/api'
import { formatSize } from '@/lib/complaints'
import { MAX_BODY, MAX_SOLUTION_FILES, MAX_TITLE, SOLUTION_FILES } from '@/lib/knowledge'

interface Props {
  solutionId: number
  version: SolutionVersion
  onChanged: (solution: Solution, message?: string) => void
  onReload: () => void
}

export function DraftEditor({ solutionId, version, onChanged, onReload }: Props) {
  const [title, setTitle] = useState(version.title)
  const [body, setBody] = useState(version.body)
  const [uploading, setUploading] = useState<PickedFile[]>([])
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')

  const unchanged = title.trim() === version.title && body.trim() === version.body

  async function run(action: () => Promise<Solution>, message: string) {
    setBusy(true)
    setProblem('')
    try {
      onChanged(await action(), message)
    } catch (error) {
      setProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  const save = (event: FormEvent) => {
    event.preventDefault()
    return run(
      () => api<Solution>(`/versions/${version.id}`, 'PATCH', { title: title.trim(), body: body.trim() }),
      'Draft saved.',
    )
  }

  // Unsaved edits are saved first, so what the approver reads is what is on screen.
  const submit = () =>
    run(async () => {
      if (!unchanged) {
        await api(`/versions/${version.id}`, 'PATCH', { title: title.trim(), body: body.trim() })
      }
      return api<Solution>(`/versions/${version.id}/submit`, 'POST')
    }, 'Sent for approval. You can no longer change this version.')

  async function addFiles(picked: PickedFile[]) {
    setProblem('')
    setUploading(picked.map((p) => ({ ...p, progress: 0 })))
    for (const { key, file } of picked) {
      try {
        await uploadFile(`/versions/${version.id}/files`, file, (progress) =>
          setUploading((list) => list.map((p) => (p.key === key ? { ...p, progress } : p))),
        )
        setUploading((list) => list.filter((p) => p.key !== key))
      } catch (error) {
        setUploading((list) =>
          list.map((p) => (p.key === key ? { ...p, error: messageOf(error) } : p)),
        )
      }
    }
    onReload()
  }

  const remove = (id: number) =>
    run(async () => {
      await api(`/versions/${version.id}/files/${id}`, 'DELETE')
      return api<Solution>(`/solutions/${solutionId}`)
    }, 'Document removed.')

  return (
    <form onSubmit={save} className="space-y-4">
      {problem && <ErrorMessage message={problem} />}
      <TextField
        label="Title"
        value={title}
        maxLength={MAX_TITLE}
        onChange={(e) => setTitle(e.target.value)}
      />
      <TextAreaField
        label="Solution steps"
        hint={`Describe the fix step by step. Up to ${MAX_BODY} characters.`}
        value={body}
        maxLength={MAX_BODY}
        className="min-h-48"
        onChange={(e) => setBody(e.target.value)}
      />

      <div className="space-y-2">
        <p className="text-sm font-semibold">Documents on this version</p>
        {version.files.length === 0 ? (
          <p className="text-sm text-muted-foreground">No documents attached.</p>
        ) : (
          <ul className="divide-y divide-border rounded-md border border-border">
            {version.files.map((file) => (
              <li key={file.id} className="flex flex-wrap items-center gap-3 p-3">
                <FileText aria-hidden className="size-5 shrink-0 text-muted-foreground" />
                <a href={solutionFileUrl(file.id)} download={file.name} className="min-w-0 flex-1 break-all underline">
                  {file.name}
                </a>
                <span className="text-sm text-muted-foreground">{formatSize(file.size)}</span>
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={busy}
                  aria-label={`Remove ${file.name}`}
                  onClick={() => remove(file.id)}
                >
                  <X aria-hidden className="size-4" />
                </Button>
              </li>
            ))}
          </ul>
        )}
        <FilePicker
          files={uploading}
          max={MAX_SOLUTION_FILES - version.files.length}
          rules={SOLUTION_FILES}
          noun="version"
          disabled={busy || uploading.some((p) => p.progress !== undefined && !p.error && p.progress < 1)}
          onAdd={addFiles}
        />
      </div>

      <div className="flex flex-wrap gap-3">
        <Button type="submit" variant="outline" disabled={busy || unchanged || !title.trim() || !body.trim()}>
          {busy ? 'Saving…' : 'Save draft'}
        </Button>
        <Button disabled={busy || !title.trim() || !body.trim()} onClick={submit}>
          Send for approval
        </Button>
      </div>
    </form>
  )
}
