// Every change to a complaint, oldest first: who, when, what changed.
import { useEffect, useState } from 'react'
import { ErrorMessage, Loading } from '@/components/states'
import { Card } from '@/components/ui/card'
import { api, messageOf, type HistoryEntry } from '@/lib/api'
import { fieldLabel, formatDate, historyValue } from '@/lib/complaints'

function describe(entry: HistoryEntry) {
  const { field, old_value: before, new_value: after } = entry
  if (field === 'status' && before === null) return 'Complaint raised'
  if (field === 'remark') return after === null ? 'Remark removed' : 'Remark updated'
  if (field === 'action_by' && after === null) return 'Action by cleared'
  if (before === null) return `${fieldLabel(field)} set to ${historyValue(field, after)}`
  return `${fieldLabel(field)}: ${historyValue(field, before)} → ${historyValue(field, after)}`
}

// `version` changes after every save, so the list is fetched again.
export function HistoryList({ complaintId, version }: { complaintId: number; version: string }) {
  const [entries, setEntries] = useState<{ version: string; list: HistoryEntry[] }>()
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let current = true
    api<HistoryEntry[]>(`/complaints/${complaintId}/history`).then(
      (list) => current && setEntries({ version, list }),
      (error) => current && setProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [complaintId, version])

  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-semibold">History</h2>
      {problem ? (
        <ErrorMessage message={problem} />
      ) : !entries ? (
        <Loading label="Loading history…" />
      ) : (
        <ol className="space-y-3 border-l-2 border-border pl-4" aria-label="History">
          {entries.list.map((entry) => (
            <li key={entry.id}>
              <p className="font-semibold">{describe(entry)}</p>
              <p className="text-sm text-muted-foreground">
                {entry.actor?.full_name ?? 'System'} · {formatDate(entry.at)}
              </p>
              {entry.note && entry.note !== describe(entry) && (
                <p className="text-sm">“{entry.note}”</p>
              )}
            </li>
          ))}
        </ol>
      )}
    </Card>
  )
}
