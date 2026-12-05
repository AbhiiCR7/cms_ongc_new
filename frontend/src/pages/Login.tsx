import { useState, type FormEvent } from 'react'
import { Navigate } from 'react-router'
import { useAuth } from '@/auth/context'
import { ErrorMessage } from '@/components/states'
import { ThemeToggle } from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { TextField } from '@/components/ui/field'
import { messageOf } from '@/lib/api'

export function Login() {
  const { user, signIn } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')

  if (user) return <Navigate to="/" replace />

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    try {
      await signIn(username, password)
    } catch (error) {
      setProblem(messageOf(error))
      setPassword('')
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <div className="flex justify-end p-3">
        <ThemeToggle />
      </div>
      <main className="mx-auto w-full max-w-sm flex-1 px-4 pt-8">
        <h1 className="text-3xl font-bold">SmartDesk AI</h1>
        <p className="mb-6 text-muted-foreground">Complaint management system</p>
        <Card>
          <form onSubmit={submit} className="space-y-4">
            {problem && <ErrorMessage message={problem} />}
            <TextField
              label="Username"
              autoComplete="username"
              autoFocus
              required
              maxLength={50}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
            <TextField
              label="Password"
              type="password"
              autoComplete="current-password"
              required
              maxLength={128}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <Button type="submit" className="w-full" disabled={busy}>
              {busy ? 'Signing in…' : 'Sign in'}
            </Button>
          </form>
        </Card>
      </main>
    </div>
  )
}
