// About and Docs. Plain pages: they describe what SmartDesk does today and invent no policy.
import { useState } from 'react'
import { useAuth } from '@/auth/context'
import { Empty } from '@/components/states'
import { Card } from '@/components/ui/card'
import { TextField } from '@/components/ui/field'
import type { Role } from '@/lib/api'

export function About() {
  return (
    <>
      <h1 className="text-2xl font-bold">About SmartDesk AI</h1>
      <Card className="space-y-3">
        <p>
          SmartDesk AI is the complaint management system for SPIC. Employees raise an issue with a
          description and files, the right support team picks it up, and everyone follows it until it
          is fixed.
        </p>
        <h2 className="text-lg font-semibold">What it does</h2>
        <ul className="list-inside list-disc space-y-1">
          <li>Sends a complaint to the hardware or software team and tells them at once.</li>
          <li>Keeps every change, message and file with the complaint, with who did it and when.</li>
          <li>Lets the support team write solutions that a second person approves before they count.</li>
          <li>Produces Excel and Word reports for a chosen period.</li>
        </ul>
        <h2 className="text-lg font-semibold">How it is run</h2>
        <ul className="list-inside list-disc space-y-1">
          <li>It runs on the office network only. Nothing is sent to the internet.</li>
          <li>You see only your own complaints and files. Support staff see their own team’s.</li>
          <li>Nobody approves their own solution.</li>
          <li>
            Text written by an AI assistant, when that arrives, reaches an employee only after a
            support person has approved it.
          </li>
        </ul>
        <p className="text-sm text-muted-foreground">
          This is a pilot. For questions, see the Contact us page.
        </p>
      </Card>
    </>
  )
}

interface Topic {
  id: string
  title: string
  roles?: Role[] // missing: everyone
  steps: string[]
}

const STAFF: Role[] = ['hardware_admin', 'software_admin', 'super_admin']

const TOPICS: Topic[] = [
  {
    id: 'raise',
    title: 'Raise a complaint',
    roles: ['employee'],
    steps: [
      'Open New Issue and choose the issue type.',
      'Describe the problem. Add photos, screenshots or documents if they help (up to 5 files).',
      'Press Submit complaint. You get a complaint number and the team is told at once.',
    ],
  },
  {
    id: 'follow',
    title: 'Follow a complaint and confirm it is fixed',
    roles: ['employee'],
    steps: [
      'Your complaints are on the Home page. Open one to see its status, messages and history.',
      'Write a message under Messages if the support team asks for more information.',
      'When the status is Resolved you are asked “Did this solve your problem?”. Yes closes it. No reopens it and you tell the team what is still wrong.',
    ],
  },
  {
    id: 'bell',
    title: 'Notifications',
    steps: [
      'The bell at the top shows how many notifications you have not read.',
      'New ones appear without reloading the page. Open one to go to the complaint or solution.',
      'Mark all read clears the count. Your notifications are only visible to you.',
    ],
  },
  {
    id: 'queue',
    title: 'Work on complaints',
    roles: STAFF,
    steps: [
      'Open Queue to see the complaints of your team. Use the filters to narrow the list.',
      'Open a complaint, press Assign to take it, then move it through the next-step buttons.',
      'Write the Remark (action taken) before you mark it Resolved.',
      'Use internal notes for staff only. The employee never sees them.',
    ],
  },
  {
    id: 'reports',
    title: 'Download a report',
    roles: STAFF,
    steps: [
      'Open Report and choose the start and end date. Both days are included.',
      'Excel has a summary sheet and one sheet for each issue type. Word lists the complaints and the action taken.',
      'Reports cover complaints raised by SPIC users in your teams.',
    ],
  },
  {
    id: 'write',
    title: 'Write a solution',
    roles: STAFF,
    steps: [
      'Open Solutions and press New solution. Give it a title and the steps.',
      'Attach PDF, DOCX, PPTX or TXT documents if needed (up to 5).',
      'Press Send for approval. The version is then frozen. To change it, start a new version.',
      'A draft is private to you until you send it.',
    ],
  },
  {
    id: 'approve',
    title: 'Approve or send back a solution',
    roles: ['approver'],
    steps: [
      'Open Approvals and choose a solution that is waiting.',
      'Read the exact version. Approve needs your password again. Send back needs a reason.',
      'You can never approve your own solution. Approved versions are searchable at once.',
    ],
  },
  {
    id: 'retire',
    title: 'Retire and restore a solution',
    roles: STAFF,
    steps: [
      'Retire takes a solution out of search. It needs a reason and your password again.',
      'To bring it back, press Restore with a new version and have the new version approved.',
      'Nothing is deleted: every version stays in the history.',
    ],
  },
  {
    id: 'search',
    title: 'Search solutions',
    roles: [...STAFF, 'approver'],
    steps: [
      'On Solutions, type words or describe the problem in your own words (English or Hindi).',
      'Results with the same words or the same meaning are shown, with how close each one is.',
      'Only approved, current solutions are found. Drafts, waiting, sent-back and retired ones never are.',
    ],
  },
  {
    id: 'ai-draft',
    title: 'Check an AI draft reply',
    roles: STAFF,
    steps: [
      'When a complaint arrives, the AI looks for approved solutions that fit and writes a draft reply. It appears in the AI draft reply box of the complaint.',
      'Read it and the sources it names. Edit it if needed, then press Approve and send. The employee gets it and the complaint becomes Resolved.',
      'The employee sees nothing until you approve. Reject a wrong draft with a reason, or press Write a new draft.',
      'If no approved solution fits, the AI writes nothing and tells you so. Handle the complaint yourself.',
    ],
  },
  {
    id: 'assistant',
    title: 'Ask the assistant',
    roles: [...STAFF, 'approver'],
    steps: [
      'Open Search and type a question. The assistant answers only from approved solutions of your teams and names them.',
      'If no approved solution fits, it says so instead of guessing.',
      'On a computer without a graphics card an answer can take up to a minute.',
    ],
  },
  {
    id: 'self-help',
    title: 'Find a solution yourself',
    roles: ['employee'],
    steps: [
      'Open Search and describe the problem in your own words. Solutions approved by the support team are shown exactly as written.',
      'While you describe a new issue, solutions that may already fix it can appear under the description.',
      'Nothing fits? Press Raise an issue. When the team answers, the answer and any documents appear on your complaint.',
    ],
  },
]

export function Docs() {
  const { user } = useAuth()
  const [text, setText] = useState('')
  const mine = TOPICS.filter((t) => !t.roles || (user && t.roles.includes(user.role)))
  const words = text.toLowerCase().split(/\s+/).filter(Boolean)
  const shown = mine.filter((t) => {
    const haystack = `${t.title} ${t.steps.join(' ')}`.toLowerCase()
    return words.every((w) => haystack.includes(w))
  })

  return (
    <>
      <h1 className="text-2xl font-bold">Docs</h1>
      <Card className="space-y-4">
        <TextField
          label="Search the help pages"
          hint="Only the topics for your role are shown."
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        {shown.length === 0 && <Empty title="No help page matches" />}
        {shown.map((topic) => (
          <section key={topic.id} aria-labelledby={`topic-${topic.id}`} className="space-y-2">
            <h2 id={`topic-${topic.id}`} className="text-lg font-semibold">
              {topic.title}
            </h2>
            <ol className="list-inside list-decimal space-y-1">
              {topic.steps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          </section>
        ))}
      </Card>
    </>
  )
}
