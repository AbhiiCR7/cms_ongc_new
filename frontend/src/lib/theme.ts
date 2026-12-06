import { useEffect, useState } from 'react'

export function savedDark() {
  const saved = localStorage.getItem('theme')
  if (saved) return saved === 'dark'
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

// Called once in main.tsx, so even the loading screen uses the chosen theme.
export function applySavedTheme() {
  document.documentElement.classList.toggle('dark', savedDark())
}

export function useDarkMode() {
  const [dark, setDark] = useState(savedDark)
  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
  }, [dark])
  function toggle() {
    localStorage.setItem('theme', dark ? 'light' : 'dark')
    setDark(!dark)
  }
  return { dark, toggle }
}
