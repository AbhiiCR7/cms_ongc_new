// Approved solutions shown word for word (no AI writing), for employees (Day 8).
import { Download, FileText } from 'lucide-react'
import { selfHelpFileUrl, type SelfHelpHit } from '@/lib/api'
import { formatSize } from '@/lib/complaints'

export function SelfHelpResults({ items, label }: { items: SelfHelpHit[]; label: string }) {
  return (
    <ul aria-label={label} className="space-y-3">
      {items.map((hit) => (
        <li key={hit.solution_id} className="rounded-md border border-border">
          <details className="group p-3">
            <summary className="cursor-pointer font-semibold">{hit.title}</summary>
            <p className="mt-3 whitespace-pre-wrap break-words">{hit.body}</p>
            {hit.files.length > 0 && (
              <ul aria-label={`Documents of ${hit.title}`} className="mt-3 space-y-2">
                {hit.files.map((file) => (
                  <li key={file.id} className="flex flex-wrap items-center gap-2">
                    <FileText aria-hidden className="size-4 text-muted-foreground" />
                    <a
                      href={selfHelpFileUrl(file.id)}
                      download={file.name}
                      className="inline-flex items-center gap-1 font-semibold underline"
                    >
                      <Download aria-hidden className="size-4" />
                      {file.name}
                    </a>
                    <span className="text-sm text-muted-foreground">{formatSize(file.size)}</span>
                  </li>
                ))}
              </ul>
            )}
          </details>
        </li>
      ))}
    </ul>
  )
}
