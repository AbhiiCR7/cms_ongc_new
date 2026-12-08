// Which optional features the server has switched on (rule 13). Asked once per page load.
import { useEffect, useState } from 'react'
import { api, type Features } from './api'

let cached: Promise<Features> | undefined
const OFF: Features = { ai: false, suggestions: false, image_ocr: false }

export function useFeatures(): Features {
  const [features, setFeatures] = useState<Features>(OFF)
  useEffect(() => {
    let current = true
    cached ??= api<Features>('/features').catch(() => {
      cached = undefined // try again next time
      return OFF
    })
    cached.then((f) => current && setFeatures(f))
    return () => {
      current = false
    }
  }, [])
  return features
}

// A meaning match as people read it: 0.66 -> "66%".
export function percent(similarity: number | null | undefined) {
  return similarity == null ? '' : `${Math.round(similarity * 100)}%`
}
