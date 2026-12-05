// Loading, empty, error and success states, shared by every screen.
import { CircleAlert, CircleCheck, Inbox, LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { Button } from '@/components/ui/button'

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 p-6 text-muted-foreground">
      <LoaderCircle aria-hidden className="size-5 animate-spin" />
      {label}
    </div>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 p-8 text-center text-muted-foreground">
      <Inbox aria-hidden className="size-8" />
      <p className="font-semibold text-foreground">{title}</p>
      {children}
    </div>
  )
}

export function ErrorMessage({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-3 rounded-md bg-danger-soft p-3 text-danger"
    >
      <CircleAlert aria-hidden className="size-5 shrink-0" />
      <span className="flex-1">{message}</span>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}

export function Success({ message }: { message: string }) {
  return (
    <div role="status" className="flex items-center gap-3 rounded-md bg-success-soft p-3 text-success">
      <CircleCheck aria-hidden className="size-5 shrink-0" />
      {message}
    </div>
  )
}
