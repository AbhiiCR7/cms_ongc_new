import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { ErrorMessage, Loading } from '@/components/states'
import { api, ApiError, messageOf, SIGNED_OUT_EVENT, type User } from '@/lib/api'
import { AuthContext } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  // undefined = still checking, null = signed out
  const [user, setUser] = useState<User | null | undefined>(undefined)
  const [problem, setProblem] = useState('')

  const check = useCallback(() => {
    api<User>('/auth/me').then(setUser, (error) => {
      if (error instanceof ApiError && error.status === 401) setUser(null)
      else setProblem(messageOf(error))
    })
  }, [])

  useEffect(() => {
    check()
    const signedOut = () => setUser(null)
    window.addEventListener(SIGNED_OUT_EVENT, signedOut)
    return () => window.removeEventListener(SIGNED_OUT_EVENT, signedOut)
  }, [check])

  async function signIn(username: string, password: string) {
    setUser(await api<User>('/auth/login', 'POST', { username, password }))
  }

  async function signOut() {
    try {
      await api('/auth/logout', 'POST')
    } catch (error) {
      // 401 means the session is already gone. Anything else: stay signed in
      // and let the caller show the problem.
      if (!(error instanceof ApiError && error.status === 401)) throw error
    }
    setUser(null)
  }

  if (problem) {
    return (
      <main className="mx-auto max-w-lg p-8">
        <ErrorMessage
          message={problem}
          onRetry={() => {
            setProblem('')
            check()
          }}
        />
      </main>
    )
  }
  if (user === undefined) return <Loading label="Starting SmartDesk…" />
  return <AuthContext value={{ user, signIn, signOut }}>{children}</AuthContext>
}
