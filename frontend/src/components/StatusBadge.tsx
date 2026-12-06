import type { Status } from '@/lib/api'
import { STATUS_LABELS, STATUS_STYLES } from '@/lib/complaints'
import { cn } from '@/lib/utils'

// The word always shows, so the status never depends on colour alone.
export function StatusBadge({ status }: { status: Status }) {
  return (
    <span
      className={cn(
        'inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-sm font-semibold',
        STATUS_STYLES[status],
      )}
    >
      {STATUS_LABELS[status]}
    </span>
  )
}
