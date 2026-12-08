// The approved answer to a complaint, as the employee receives it (Day 8), with the
// documents of the solutions it came from.
import { Download, FileText, MessageSquareReply } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ErrorMessage } from '@/components/states'
import { Card } from '@/components/ui/card'
import { answerFileUrl, api, messageOf, type Answer } from '@/lib/api'
import { formatDate, formatSize } from '@/lib/complaints'

export function AnswerCard({ complaintId, version }: { complaintId: number; version: number }) {
  const [answer, setAnswer] = useState<Answer | null>()
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let current = true
    api<Answer | null>(`/complaints/${complaintId}/solution`).then(
      (result) => current && setAnswer(result),
      (error) => current && setProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [complaintId, version])

  if (problem) return <ErrorMessage message={problem} />
  if (!answer) return null
  return (
    <Card className="space-y-3 border-l-4 border-l-accent">
      <div className="flex items-center gap-2">
        <MessageSquareReply aria-hidden className="size-5 text-accent" />
        <h2 className="text-lg font-semibold">Answer from the support team</h2>
      </div>
      <p className="whitespace-pre-wrap break-words">{answer.text}</p>
      <p className="text-sm text-muted-foreground">
        Approved by {answer.approved_by.full_name} on {formatDate(answer.approved_at)}
        {answer.titles.length > 0 && ` · from: ${answer.titles.join(', ')}`}
      </p>
      {answer.files.length > 0 && (
        <ul aria-label="Documents" className="divide-y divide-border rounded-md border border-border">
          {answer.files.map((file) => (
            <li key={file.id} className="flex flex-wrap items-center gap-3 p-3">
              <FileText aria-hidden className="size-5 shrink-0 text-muted-foreground" />
              <span className="min-w-0 flex-1 break-all">{file.name}</span>
              <span className="text-sm text-muted-foreground">{formatSize(file.size)}</span>
              <a
                href={answerFileUrl(complaintId, file.id)}
                download={file.name}
                className="inline-flex items-center gap-1 font-semibold underline"
                aria-label={`Download ${file.name}`}
              >
                <Download aria-hidden className="size-4" />
                Download
              </a>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
