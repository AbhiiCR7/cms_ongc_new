// Choose files by button or drag and drop. Shows each file with its progress.
import { FileText, Paperclip, Upload, X } from 'lucide-react'
import { useRef, useState, type DragEvent } from 'react'
import { Button } from '@/components/ui/button'
import { COMPLAINT_FILES, fileProblem, formatSize, MAX_FILE_MB, type FileRules } from '@/lib/complaints'
import { cn } from '@/lib/utils'

// A simple counter for list keys. (crypto.randomUUID is not available on plain
// HTTP pages on the office network.)
let nextKey = 0

export interface PickedFile {
  key: string
  file: File
  progress?: number // 0 to 1 while uploading
  error?: string
}

interface Props {
  files: PickedFile[]
  max: number // how many more files are allowed
  disabled?: boolean
  onAdd: (files: PickedFile[]) => void
  onRemove?: (key: string) => void
  rules?: FileRules // which files are allowed (default: complaint files)
  noun?: string // "complaint" or "version", for the "at most" message
}

export function FilePicker({
  files,
  max,
  disabled,
  onAdd,
  onRemove,
  rules = COMPLAINT_FILES,
  noun = 'complaint',
}: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [rejected, setRejected] = useState<string[]>([])

  function add(list: FileList | null) {
    if (!list || disabled) return
    const problems: string[] = []
    const accepted: PickedFile[] = []
    const known = new Set(files.map((f) => `${f.file.name}:${f.file.size}`))
    for (const file of Array.from(list)) {
      const id = `${file.name}:${file.size}`
      const problem = fileProblem(file, rules)
      if (problem) problems.push(`${file.name}: ${problem}`)
      else if (known.has(id)) continue
      else if (files.length + accepted.length >= max)
        problems.push(`${file.name}: a ${noun} can have at most ${max} files.`)
      else {
        known.add(id)
        accepted.push({ key: `file-${++nextKey}`, file })
      }
    }
    setRejected(problems)
    if (accepted.length) onAdd(accepted)
  }

  function drop(event: DragEvent) {
    event.preventDefault()
    setDragging(false)
    add(event.dataTransfer.files)
  }

  return (
    <fieldset className="space-y-3" disabled={disabled}>
      <legend className="mb-1 text-sm font-semibold">Attachments (optional)</legend>
      <div
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
        className={cn(
          'flex flex-col items-center gap-2 rounded-lg border-2 border-dashed border-input p-6 text-center',
          dragging && 'border-accent bg-muted',
        )}
      >
        <Upload aria-hidden className="size-7 text-muted-foreground" />
        <p>Drag photos, screenshots or documents here, or</p>
        <Button variant="outline" size="sm" onClick={() => input.current?.click()}>
          <Paperclip aria-hidden className="size-4" />
          Choose files
        </Button>
        <p className="text-sm text-muted-foreground">
          {rules.label}, up to {MAX_FILE_MB} MB each.
        </p>
        <input
          ref={input}
          type="file"
          multiple
          accept={rules.extensions.join(',')}
          aria-label="Attach files"
          tabIndex={-1}
          className="sr-only"
          onChange={(event) => {
            add(event.target.files)
            event.target.value = '' // allows choosing the same file again
          }}
        />
      </div>

      {rejected.length > 0 && (
        <div role="alert" className="rounded-md bg-danger-soft p-3 text-sm text-danger">
          <p className="font-semibold">Not added:</p>
          <ul className="list-inside list-disc">
            {rejected.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </div>
      )}

      {files.length > 0 && (
        <ul className="divide-y divide-border rounded-md border border-border">
          {files.map(({ key, file, progress, error }) => (
            <li key={key} className="flex flex-wrap items-center gap-3 p-3">
              <FileText aria-hidden className="size-5 shrink-0 text-muted-foreground" />
              <span className="min-w-0 flex-1 break-all">{file.name}</span>
              <span className="text-sm text-muted-foreground">{formatSize(file.size)}</span>
              {progress !== undefined && !error && (
                <progress
                  className="h-2 w-24 accent-accent"
                  max={1}
                  value={progress}
                  aria-label={`Uploading ${file.name}`}
                />
              )}
              {error && <span className="w-full text-sm text-danger">{error}</span>}
              {onRemove && progress === undefined && (
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={`Remove ${file.name}`}
                  onClick={() => onRemove(key)}
                >
                  <X aria-hidden className="size-4" />
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </fieldset>
  )
}
