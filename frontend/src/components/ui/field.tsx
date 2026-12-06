import { useId, type ComponentProps, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

const control =
  'h-11 w-full rounded-md border border-input bg-card px-3 text-foreground disabled:opacity-50'

interface Labelled {
  label: string
  error?: string
  hint?: string
}

function Wrapper({
  id,
  label,
  error,
  hint,
  children,
}: Labelled & { id: string; children: ReactNode }) {
  const note = error ?? hint
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-semibold">
        {label}
      </label>
      {children}
      {note && (
        <p id={`${id}-note`} className={cn('text-sm', error ? 'text-danger' : 'text-muted-foreground')}>
          {note}
        </p>
      )}
    </div>
  )
}

export function TextField({
  label,
  error,
  hint,
  className,
  ...props
}: Labelled & ComponentProps<'input'>) {
  const id = useId()
  return (
    <Wrapper id={id} label={label} error={error} hint={hint}>
      <input
        id={id}
        className={cn(control, error && 'border-danger', className)}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? `${id}-note` : undefined}
        {...props}
      />
    </Wrapper>
  )
}

export function TextAreaField({
  label,
  error,
  hint,
  className,
  ...props
}: Labelled & ComponentProps<'textarea'>) {
  const id = useId()
  return (
    <Wrapper id={id} label={label} error={error} hint={hint}>
      <textarea
        id={id}
        className={cn(
          'min-h-36 w-full rounded-md border border-input bg-card p-3 text-foreground',
          error && 'border-danger',
          className,
        )}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? `${id}-note` : undefined}
        {...props}
      />
    </Wrapper>
  )
}

export function SelectField({
  label,
  error,
  hint,
  children,
  ...props
}: Labelled & ComponentProps<'select'>) {
  const id = useId()
  return (
    <Wrapper id={id} label={label} error={error} hint={hint}>
      <select
        id={id}
        className={cn(control, error && 'border-danger')}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || hint ? `${id}-note` : undefined}
        {...props}
      >
        {children}
      </select>
    </Wrapper>
  )
}
