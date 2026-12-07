// Reports for support staff: pick the dates, download Excel or Word.
// Excel: a summary sheet and one sheet for each category. Word: complaints and action taken.
import { FileSpreadsheet, FileText } from 'lucide-react'
import { useState } from 'react'
import { ErrorMessage, Success } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { TextField } from '@/components/ui/field'
import { downloadReport, messageOf } from '@/lib/api'

const MAX_DAYS = 366

// Today as YYYY-MM-DD in the office time zone (not the PC's), to match the server.
function today(offsetDays = 0) {
  const day = new Date(Date.now() + offsetDays * 86_400_000)
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(day)
}

function dayCount(start: string, end: string) {
  return Math.round((Date.parse(end) - Date.parse(start)) / 86_400_000) + 1
}

export function Report() {
  const [start, setStart] = useState(today(-30))
  const [end, setEnd] = useState(today())
  const [busy, setBusy] = useState<'xlsx' | 'docx' | null>(null)
  const [problem, setProblem] = useState('')
  const [done, setDone] = useState('')

  let dateError = ''
  if (!start || !end) dateError = 'Choose both dates.'
  else if (start > end) dateError = 'The start date must be on or before the end date.'
  else if (dayCount(start, end) > MAX_DAYS) dateError = `Choose a period of at most ${MAX_DAYS} days.`

  async function download(kind: 'xlsx' | 'docx') {
    setBusy(kind)
    setProblem('')
    setDone('')
    try {
      await downloadReport(kind, start, end)
      setDone(`The ${kind === 'xlsx' ? 'Excel' : 'Word'} report has been downloaded.`)
    } catch (error) {
      setProblem(messageOf(error))
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <h1 className="text-2xl font-bold">Report</h1>
      <Card className="space-y-4">
        <p>
          Complaints raised by SPIC users in your teams, by the date they were reported. Both days are
          included.
        </p>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Start date" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
          <TextField
            label="End date"
            type="date"
            value={end}
            error={dateError || undefined}
            onChange={(e) => setEnd(e.target.value)}
          />
        </div>
        {problem && <ErrorMessage message={problem} />}
        {done && <Success message={done} />}
        <div className="flex flex-wrap gap-3">
          <Button disabled={Boolean(dateError) || busy !== null} onClick={() => download('xlsx')}>
            <FileSpreadsheet aria-hidden className="size-5" />
            {busy === 'xlsx' ? 'Preparing…' : 'Download Excel'}
          </Button>
          <Button
            variant="outline"
            disabled={Boolean(dateError) || busy !== null}
            onClick={() => download('docx')}
          >
            <FileText aria-hidden className="size-5" />
            {busy === 'docx' ? 'Preparing…' : 'Download Word'}
          </Button>
        </div>
      </Card>
    </>
  )
}
