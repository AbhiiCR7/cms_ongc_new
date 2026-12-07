import type { VersionStatus } from '@/lib/api'
import { VERSION_LABELS, VERSION_STYLES } from '@/lib/knowledge'
import { cn } from '@/lib/utils'

// The word always shows, so the state never depends on colour alone.
export function VersionBadge({ status }: { status: VersionStatus }) {
  return (
    <span
      className={cn(
        'inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-sm font-semibold',
        VERSION_STYLES[status],
      )}
    >
      {VERSION_LABELS[status]}
    </span>
  )
}
