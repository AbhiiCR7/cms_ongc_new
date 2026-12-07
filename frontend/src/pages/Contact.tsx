// Contact Us. Everyone reads it; only the super admin changes it.
import { Mail, Phone } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '@/auth/context'
import { Empty, ErrorMessage, Loading, Success } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { TextField } from '@/components/ui/field'
import { api, ApiError, messageOf, type Contact } from '@/lib/api'

const BLANK = { name: '', position: '', email: '', phone: '', sort_order: '0' }
type Form = typeof BLANK

// Adds a new contact. (Changing one is ContactEditor, below.)
function ContactForm({ onSaved }: { onSaved: (contact: Contact) => void }) {
  const [form, setForm] = useState(BLANK)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})
  const set = (name: keyof Form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [name]: e.target.value }))

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    setFields({})
    const body = {
      name: form.name.trim(),
      position: form.position.trim() || null,
      email: form.email.trim() || null,
      phone: form.phone.trim() || null,
      sort_order: Number(form.sort_order) || 0,
    }
    try {
      onSaved(await api<Contact>('/contacts', 'POST', body))
    } catch (error) {
      setProblem(messageOf(error))
      if (error instanceof ApiError) setFields(error.fields)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
      {problem && (
        <div className="sm:col-span-2">
          <ErrorMessage message={problem} />
        </div>
      )}
      <TextField label="Name" value={form.name} maxLength={100} error={fields.name} onChange={set('name')} />
      <TextField label="Position" value={form.position} maxLength={100} onChange={set('position')} />
      <TextField label="Email" value={form.email} maxLength={120} onChange={set('email')} />
      <TextField label="Phone" value={form.phone} maxLength={40} onChange={set('phone')} />
      <TextField label="Order in the list" inputMode="numeric" value={form.sort_order} onChange={set('sort_order')} />
      <div className="flex items-end gap-3 sm:col-span-2">
        <Button type="submit" disabled={busy || !form.name.trim()}>
          {busy ? 'Saving…' : 'Add contact'}
        </Button>
      </div>
    </form>
  )
}

export function ContactUs() {
  const { user } = useAuth()
  const [contacts, setContacts] = useState<Contact[]>()
  const [problem, setProblem] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState<number | null>(null)
  const [confirming, setConfirming] = useState<number | null>(null)
  const [reload, setReload] = useState(0)
  const canEdit = user?.role === 'super_admin'

  useEffect(() => {
    let current = true
    api<Contact[]>('/contacts').then(
      (list) => current && setContacts(list),
      (error) => current && setProblem(messageOf(error)),
    )
    return () => {
      current = false
    }
  }, [reload])

  const refresh = (message: string) => {
    setNotice(message)
    setEditing(null)
    setReload((n) => n + 1)
  }

  async function remove(id: number) {
    try {
      await api(`/contacts/${id}`, 'DELETE')
      setConfirming(null)
      refresh('Contact removed.')
    } catch (error) {
      setProblem(messageOf(error))
    }
  }

  return (
    <>
      <h1 className="text-2xl font-bold">Contact us</h1>
      {notice && <Success message={notice} />}
      {problem && <ErrorMessage message={problem} />}
      <Card className="space-y-3">
        <p>Who to reach for help with SmartDesk or with a problem you cannot raise as a complaint.</p>
        {!contacts ? (
          !problem && <Loading label="Loading contacts…" />
        ) : contacts.length === 0 ? (
          <Empty title="No contacts have been added yet" />
        ) : (
          <ul className="divide-y divide-border rounded-md border border-border">
            {contacts.map((c) => (
              <li key={c.id} className="space-y-2 p-3">
                {editing === c.id ? (
                  <ContactEditor contact={c} onSaved={() => refresh('Contact saved.')} onCancel={() => setEditing(null)} />
                ) : (
                  <div className="flex flex-wrap items-center gap-x-6 gap-y-1">
                    <div className="min-w-0 flex-1">
                      <p className="font-semibold">{c.name}</p>
                      {c.position && <p className="text-muted-foreground">{c.position}</p>}
                    </div>
                    {c.email && (
                      <a href={`mailto:${c.email}`} className="inline-flex items-center gap-1 underline">
                        <Mail aria-hidden className="size-4" />
                        {c.email}
                      </a>
                    )}
                    {c.phone && (
                      <span className="inline-flex items-center gap-1">
                        <Phone aria-hidden className="size-4" />
                        {c.phone}
                      </span>
                    )}
                    {canEdit && (
                      <span className="flex gap-2">
                        <Button variant="outline" size="sm" aria-label={`Edit ${c.name}`} onClick={() => setEditing(c.id)}>
                          Edit
                        </Button>
                        {confirming === c.id ? (
                          <Button size="sm" aria-label={`Confirm removing ${c.name}`} onClick={() => remove(c.id)}>
                            Confirm remove
                          </Button>
                        ) : (
                          <Button variant="outline" size="sm" aria-label={`Remove ${c.name}`} onClick={() => setConfirming(c.id)}>
                            Remove
                          </Button>
                        )}
                      </span>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      {canEdit && (
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold">Add a contact</h2>
          <ContactForm key={reload} onSaved={() => refresh('Contact added.')} />
        </Card>
      )}
    </>
  )
}

// Editing sends PATCH to the contact's own address.
function ContactEditor({
  contact,
  onSaved,
  onCancel,
}: {
  contact: Contact
  onSaved: () => void
  onCancel: () => void
}) {
  const [form, setForm] = useState<Form>({
    name: contact.name,
    position: contact.position ?? '',
    email: contact.email ?? '',
    phone: contact.phone ?? '',
    sort_order: String(contact.sort_order),
  })
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const set = (name: keyof Form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [name]: e.target.value }))

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setProblem('')
    try {
      await api<Contact>(`/contacts/${contact.id}`, 'PATCH', {
        name: form.name.trim(),
        position: form.position.trim() || null,
        email: form.email.trim() || null,
        phone: form.phone.trim() || null,
        sort_order: Number(form.sort_order) || 0,
      })
      onSaved()
    } catch (error) {
      setProblem(messageOf(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
      {problem && (
        <div className="sm:col-span-2">
          <ErrorMessage message={problem} />
        </div>
      )}
      <TextField label="Name" value={form.name} maxLength={100} onChange={set('name')} />
      <TextField label="Position" value={form.position} maxLength={100} onChange={set('position')} />
      <TextField label="Email" value={form.email} maxLength={120} onChange={set('email')} />
      <TextField label="Phone" value={form.phone} maxLength={40} onChange={set('phone')} />
      <TextField label="Order in the list" inputMode="numeric" value={form.sort_order} onChange={set('sort_order')} />
      <div className="flex items-end gap-3 sm:col-span-2">
        <Button type="submit" disabled={busy || !form.name.trim()}>
          {busy ? 'Saving…' : 'Save contact'}
        </Button>
        <Button variant="outline" disabled={busy} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
