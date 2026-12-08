// Optional feature "suggestions while typing" (FEATURE_SUGGESTIONS, rule 13): while an
// employee describes a problem, approved solutions that may already fix it are shown.
import { Lightbulb } from 'lucide-react'
import { useEffect, useState } from 'react'
import { SelfHelpResults } from '@/components/ai/SelfHelpResults'
import { api, type SelfHelpHit, type SelfHelpPage } from '@/lib/api'
import { useFeatures } from '@/lib/features'

const MIN_LENGTH = 15
const WAIT_MS = 900 // after the person stops typing

export function Suggestions({ text }: { text: string }) {
  const { suggestions } = useFeatures()
  const [items, setItems] = useState<SelfHelpHit[]>([])
  const words = text.trim()
  const asked = suggestions && words.length >= MIN_LENGTH

  useEffect(() => {
    if (!asked) return
    let current = true
    const timer = window.setTimeout(() => {
      api<SelfHelpPage>(`/self-help?q=${encodeURIComponent(words.slice(0, 300))}`).then(
        (page) => current && setItems(page.items),
        () => current && setItems([]), // a hint only: never block the form
      )
    }, WAIT_MS)
    return () => {
      current = false
      window.clearTimeout(timer)
    }
  }, [asked, words])

  if (!asked || items.length === 0) return null
  return (
    <section aria-label="Suggested solutions" className="space-y-3 rounded-md bg-muted p-4">
      <p className="flex items-center gap-2 font-semibold">
        <Lightbulb aria-hidden className="size-5" />
        These approved solutions might fix it already
      </p>
      <SelfHelpResults items={items} label="Suggestions" />
      <p className="text-sm text-muted-foreground">Not fixed? Carry on and submit your complaint.</p>
    </section>
  )
}
