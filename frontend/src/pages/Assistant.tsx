// "Search" in the menu (Day 8).
// Employees: find an approved solution, shown word for word. No AI writing reaches
//            them (rule 6), so a self-help search instead of a chat.
// Staff:     ask the assistant. It answers only from approved solutions and names them.
import { Bot, Search, Send, UserRound } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/context'
import { SelfHelpResults } from '@/components/ai/SelfHelpResults'
import { SourceList } from '@/components/ai/SourceList'
import { Empty, ErrorMessage, Loading } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { TextAreaField, TextField } from '@/components/ui/field'
import { api, messageOf, type ChatReply, type ChatTurn, type SelfHelpPage } from '@/lib/api'
import { KNOWLEDGE_VIEWERS } from '@/lib/roles'

export function Assistant() {
  const { user } = useAuth()
  return user && KNOWLEDGE_VIEWERS.includes(user.role) ? <StaffChat /> : <SelfHelp />
}

function SelfHelp() {
  const [text, setText] = useState('')
  const [asked, setAsked] = useState('')
  const [page, setPage] = useState<SelfHelpPage>()
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')

  async function search(event: FormEvent) {
    event.preventDefault()
    const q = text.trim()
    setBusy(true)
    setProblem('')
    try {
      setPage(await api<SelfHelpPage>(`/self-help?q=${encodeURIComponent(q)}`))
      setAsked(q)
    } catch (error) {
      setProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <h1 className="text-2xl font-bold">Search for a solution</h1>
      <Card className="space-y-4">
        <form onSubmit={search} className="flex flex-wrap items-end gap-3">
          <div className="min-w-60 flex-1">
            <TextField
              label="Describe your problem"
              hint="In your own words, in English or Hindi. Only solutions approved by the support team are shown."
              value={text}
              maxLength={300}
              onChange={(e) => setText(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={busy || text.trim().length < 3}>
            <Search aria-hidden className="size-4" />
            {busy ? 'Searching…' : 'Search'}
          </Button>
        </form>
        {problem && <ErrorMessage message={problem} />}
        {busy && <Loading label="Searching the approved solutions…" />}
        {page && !busy && (
          <div className="space-y-3" role="region" aria-label="Results">
            {page.mode === 'keyword' && (
              <p className="text-sm text-muted-foreground">
                Searching by meaning is not available right now, so only exact words were matched.
              </p>
            )}
            {page.items.length === 0 ? (
              <Empty title="No approved solution matches your problem">
                <p>The support team can help you.</p>
              </Empty>
            ) : (
              <SelfHelpResults items={page.items} label="Approved solutions" />
            )}
            <div className="flex flex-wrap items-center gap-3 border-t border-border pt-3">
              <p>{page.items.length ? 'Still not fixed?' : 'Tell the support team about it.'}</p>
              <Link
                to="/new"
                state={{ description: asked }}
                className="inline-flex h-11 items-center rounded-md bg-accent px-4 font-semibold text-accent-foreground"
              >
                Raise an issue
              </Link>
            </div>
          </div>
        )}
      </Card>
    </>
  )
}

interface Turn extends ChatTurn {
  reply?: ChatReply
}

function StaffChat() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const end = useRef<HTMLDivElement>(null)

  // Braces matter: scrollIntoView returns a Promise in new browsers, and an effect
  // must not return anything but a clean-up function.
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'nearest' })
  }, [turns, busy])

  async function ask(question: string, history: Turn[]) {
    setBusy(true)
    setProblem('')
    const asked: Turn[] = [...history, { role: 'user', content: question }]
    setTurns(asked)
    try {
      const reply = await api<ChatReply>('/chat', 'POST', {
        messages: asked.slice(-12).map(({ role, content }) => ({ role, content })),
      })
      setTurns([...asked, { role: 'assistant', content: reply.answer, reply }])
      setText('')
    } catch (error) {
      setProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  function send(event: FormEvent) {
    event.preventDefault()
    if (text.trim()) ask(text.trim(), turns)
  }

  const last = turns.at(-1)
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Ask the assistant</h1>
        {turns.length > 0 && (
          <Button variant="outline" size="sm" disabled={busy} onClick={() => setTurns([])}>
            Start again
          </Button>
        )}
      </div>
      <p className="text-muted-foreground">
        The assistant answers only from approved solutions of your teams and names them. If none
        fits, it says so instead of guessing. Answers here are for staff; employees never see them.
      </p>
      <Card className="space-y-4">
        <div role="log" aria-label="Conversation" aria-live="polite" className="space-y-4">
          {turns.length === 0 && !busy && <Empty title="Ask about a problem, for example “Outlook does not send mail”" />}
          {turns.map((turn, index) => (
            <div key={index} className="flex gap-3">
              {turn.role === 'user' ? (
                <UserRound aria-hidden className="mt-1 size-5 shrink-0 text-muted-foreground" />
              ) : (
                <Bot aria-hidden className="mt-1 size-5 shrink-0 text-accent" />
              )}
              <div className="min-w-0 flex-1 space-y-3">
                <p className="sr-only">{turn.role === 'user' ? 'You asked:' : 'Assistant:'}</p>
                <p
                  className={
                    turn.reply && !turn.reply.found
                      ? 'whitespace-pre-wrap rounded-md bg-warning-soft p-3 text-warning'
                      : 'whitespace-pre-wrap break-words'
                  }
                >
                  {turn.content}
                </p>
                {turn.reply && turn.reply.sources.length > 0 && (
                  <SourceList
                    sources={turn.reply.sources}
                    label={`Sources for answer ${Math.floor(index / 2) + 1}`}
                    heading={false}
                  />
                )}
              </div>
            </div>
          ))}
          {busy && <Loading label="Looking in the approved solutions and writing an answer. This can take up to a minute…" />}
          <div ref={end} />
        </div>
        {problem && (
          <ErrorMessage
            message={problem}
            onRetry={last?.role === 'user' ? () => ask(last.content, turns.slice(0, -1)) : undefined}
          />
        )}
        <form onSubmit={send} className="space-y-3">
          <TextAreaField
            label="Your question"
            className="min-h-20"
            maxLength={2000}
            value={text}
            disabled={busy}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) send(e)
            }}
          />
          <Button type="submit" variant="accent" disabled={busy || !text.trim()}>
            <Send aria-hidden className="size-4" />
            Ask
          </Button>
        </form>
      </Card>
    </>
  )
}
