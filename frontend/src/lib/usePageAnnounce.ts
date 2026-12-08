// A single-page app does not reload, so a screen reader does not notice that the page
// changed. This names the browser tab after the page heading and, after a menu click,
// moves focus to that heading so it is read out.
import { useEffect, useRef } from 'react'
import { useLocation } from 'react-router'

const APP = 'SmartDesk AI'

export function usePageAnnounce() {
  const { pathname } = useLocation()
  const previous = useRef(pathname)

  useEffect(() => {
    const main = document.getElementById('content')
    if (!main) return
    // Not on the automatic redirect from "/" after sign-in: the first Tab must still
    // reach "Skip to content".
    let focusWanted = previous.current !== pathname && previous.current !== '/'
    previous.current = pathname
    // The heading can arrive later (after loading), so watch for it.
    const update = () => {
      const heading = main.querySelector('h1')
      document.title = heading ? `${heading.textContent} – ${APP}` : APP
      if (!heading || !focusWanted) return
      focusWanted = false
      // Never pull the cursor out of a field the person is already using.
      if (!main.contains(document.activeElement)) {
        heading.tabIndex = -1
        heading.focus()
      }
    }
    update()
    const observer = new MutationObserver(update)
    observer.observe(main, { childList: true, subtree: true, characterData: true })
    return () => observer.disconnect()
  }, [pathname])
}
