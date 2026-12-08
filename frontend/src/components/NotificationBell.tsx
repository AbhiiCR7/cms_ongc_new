// The bell in the top bar: unread count, list, and live updates.
// The list in the database is the truth. The WebSocket only says "something new
// arrived", and then the list is fetched again. After a lost connection the list
// is also fetched again, so nothing is missed.
import { Bell } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { Button } from '@/components/ui/button'
import { api, LIVE_EVENT, type Notice, type NoticeList } from '@/lib/api'
import { formatDate } from '@/lib/complaints'
import { cn } from '@/lib/utils'

const POLL_MS = 60_000 // safety net if the live connection is blocked
const STOP_CODES = [4401, 4403] // signed out or refused: do not reconnect

export function NotificationBell() {
  const [data, setData] = useState<NoticeList>({ items: [], unread: 0 })
  const [open, setOpen] = useState(false)
  const [toast, setToast] = useState('')
  const box = useRef<HTMLDivElement>(null)

  const refresh = useCallback(() => {
    api<NoticeList>('/notifications?limit=20').then(setData, () => {
      // Keep the last list. A real sign-out is handled by the api() helper.
    })
  }, [])

  useEffect(() => {
    let stopped = false
    let socket: WebSocket | undefined
    let retry: number | undefined
    let tries = 0
    let hide: number | undefined

    function connect() {
      const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
      socket = new WebSocket(`${scheme}://${window.location.host}/api/v1/ws`)
      socket.onopen = () => {
        tries = 0
        refresh() // catches up on anything missed while disconnected
      }
      socket.onmessage = (event) => {
        refresh()
        try {
          const live = JSON.parse(event.data)
          window.dispatchEvent(new CustomEvent(LIVE_EVENT, { detail: live }))
          setToast(String(live.message ?? ''))
          window.clearTimeout(hide)
          hide = window.setTimeout(() => setToast(''), 6000)
        } catch {
          // an unreadable event still refreshed the list
        }
      }
      socket.onclose = (event) => {
        if (stopped || STOP_CODES.includes(event.code)) return
        retry = window.setTimeout(connect, Math.min(30_000, 1000 * 2 ** tries++))
      }
    }

    refresh()
    connect()
    const poll = window.setInterval(refresh, POLL_MS)
    return () => {
      stopped = true
      window.clearInterval(poll)
      window.clearTimeout(retry)
      window.clearTimeout(hide)
      socket?.close()
    }
  }, [refresh])

  useEffect(() => {
    if (!open) return
    const outside = (event: MouseEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false)
    }
    const escape = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', outside)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('mousedown', outside)
      document.removeEventListener('keydown', escape)
    }
  }, [open])

  function opened(notice: Notice) {
    setOpen(false)
    if (!notice.read_at) api(`/notifications/${notice.id}/read`, 'POST').then(refresh, refresh)
  }

  function readAll() {
    api('/notifications/read-all', 'POST').then(refresh, refresh)
  }

  return (
    <div ref={box} className="relative">
      <Button
        variant="outline"
        size="sm"
        aria-label={`Notifications, ${data.unread} unread`}
        aria-expanded={open}
        aria-controls="notice-list"
        onClick={() => setOpen(!open)}
      >
        <Bell aria-hidden className="size-4" />
        {data.unread > 0 && (
          <span className="rounded-full bg-primary px-1.5 text-xs font-bold text-primary-foreground">
            {data.unread > 99 ? '99+' : data.unread}
          </span>
        )}
      </Button>

      {open && (
        <div
          id="notice-list"
          className="absolute right-0 z-20 mt-2 w-[min(22rem,90vw)] rounded-md border border-border bg-card p-2 shadow-lg"
        >
          <div className="flex items-center justify-between px-2 pb-2">
            <p className="font-semibold">Notifications</p>
            <Button variant="ghost" size="sm" disabled={data.unread === 0} onClick={readAll}>
              Mark all read
            </Button>
          </div>
          {data.items.length === 0 ? (
            <p className="p-4 text-center text-muted-foreground">No notifications yet.</p>
          ) : (
            <ul className="max-h-96 divide-y divide-border overflow-y-auto">
              {data.items.map((notice) => (
                <li key={notice.id}>
                  <Link
                    to={
                      notice.complaint_id
                        ? `/complaints/${notice.complaint_id}`
                        : notice.solution_id
                          ? `/solutions/${notice.solution_id}`
                          : '/'
                    }
                    onClick={() => opened(notice)}
                    className={cn('block rounded-md p-2 hover:bg-muted', !notice.read_at && 'font-semibold')}
                  >
                    {!notice.read_at && <span className="sr-only">Unread: </span>}
                    {notice.message}
                    <span className="block text-sm font-normal text-muted-foreground">
                      {formatDate(notice.created_at)}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Read out by screen readers (aria-live) and shown for a few seconds. It has no
          role="status" on purpose: that role belongs to the page's own success messages. */}
      <div
        aria-live="polite"
        data-testid="live-toast"
        className={
          toast
            ? 'fixed bottom-4 right-4 z-30 max-w-sm rounded-md border border-border bg-card p-3 shadow-lg'
            : 'sr-only'
        }
      >
        {toast}
      </div>
    </div>
  )
}
