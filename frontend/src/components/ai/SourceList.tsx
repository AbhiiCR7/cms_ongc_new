// The approved solutions an AI reply was built from, with how close each one is.
import { BookOpen } from 'lucide-react'
import { Link } from 'react-router'
import { percent } from '@/lib/features'

export interface SourceItem {
  number: number
  solution_id: number
  title: string
  source: string
  similarity: number
  cited: boolean
  can_open?: boolean
}

interface Props {
  sources: SourceItem[]
  label?: string
  // A heading inside a card (h3), or plain text where there is no h2 above it.
  heading?: boolean
}

export function SourceList({ sources, label = 'Sources', heading = true }: Props) {
  if (sources.length === 0) return null
  const Title = heading ? 'h3' : 'p'
  return (
    <div className="space-y-2">
      <Title className="text-sm font-semibold">{label}</Title>
      <ul aria-label={label} className="grid gap-2 sm:grid-cols-2">
        {sources.map((s) => (
          <li key={s.number} className="flex gap-3 rounded-md border border-border p-3">
            <BookOpen aria-hidden className="mt-0.5 size-5 shrink-0 text-muted-foreground" />
            <div className="min-w-0 space-y-1">
              <p className="font-semibold break-words">
                [{s.number}]{' '}
                {s.can_open === false ? (
                  s.title
                ) : (
                  <Link to={`/solutions/${s.solution_id}`} className="underline">
                    {s.title}
                  </Link>
                )}
              </p>
              <p className="text-sm text-muted-foreground">
                {s.source} · match {percent(s.similarity)}
                {s.cited && <span className="ml-2 font-semibold text-success">Used in the reply</span>}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
