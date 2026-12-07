// Day 3: raising complaints, attaching files, viewing and downloading them.
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { expect, test, type Page } from '@playwright/test'

const PASSWORD = 'E2e-password-123' // matches backend/scripts/e2e_server.py

interface Payload {
  name: string
  mimeType: string
  buffer: Buffer
}

const file = (name: string, buffer: Buffer, mimeType = 'application/octet-stream'): Payload => ({
  name,
  mimeType,
  buffer,
})
const PNG = Buffer.from('89504e470d0a1a0a' + '00'.repeat(40), 'hex')
const PDF = Buffer.from('%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n')
const TXT = Buffer.from('Error 0x80070005 when opening Omega\n')
// A tiny synthetic PowerPoint package (test data only).
const PPTX = readFileSync(fileURLToPath(new URL('./fixtures/sample.pptx', import.meta.url)))

let counter = 0
const unique = (text: string) => `${text} (test ${Date.now()}-${++counter})`

async function signIn(page: Page, username: string) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

async function signOut(page: Page) {
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible()
}

async function fillForm(page: Page, type: string, description: string, files: Payload[] = []) {
  await page.goto('/new')
  await page.getByLabel('Issue type').selectOption({ label: type })
  await page.getByLabel('Describe the problem').fill(description)
  if (files.length) await page.getByLabel('Attach files').setInputFiles(files)
}

async function raise(page: Page, type: string, description: string, files: Payload[] = []) {
  await fillForm(page, type, description, files)
  await page.getByRole('button', { name: 'Submit complaint' }).click()
  await expect(page).toHaveURL(/\/complaints\/\d+$/)
  return Number(page.url().split('/').pop())
}

test('employee raises a complaint from the home page', async ({ page }) => {
  await signIn(page, 'spicuser')
  await page.getByRole('link', { name: 'Raise an issue' }).first().click()
  await expect(page.getByRole('heading', { name: 'Raise an issue' })).toBeVisible()
  const description = unique('Paradigm closes when I open a project')
  await page.getByLabel('Issue type').selectOption({ label: 'Paradigm' })
  await page.getByLabel('Describe the problem').fill(description)
  await page.getByRole('button', { name: 'Submit complaint' }).click()

  await expect(page.getByText(/has been raised\. The software team will look at it\./)).toBeVisible()
  const id = Number(page.url().split('/').pop())
  await expect(page.getByRole('heading', { name: `Complaint #${id}` })).toBeVisible()
  await expect(page.getByText('New', { exact: true })).toBeVisible()
  await expect(page.getByText(description)).toBeVisible()

  await page.getByRole('link', { name: 'Home' }).click()
  const row = page.getByRole('row').filter({ hasText: description })
  await expect(row).toContainText('Paradigm')
  await expect(row).toContainText('New')
  await row.getByRole('link', { name: `Open complaint ${id}` }).click()
  await expect(page).toHaveURL(new RegExp(`/complaints/${id}$`))
})

test('files are attached and download unchanged', async ({ page }) => {
  await signIn(page, 'spicuser')
  await raise(page, 'Omega', unique('Omega licence error'), [
    file('screen.png', PNG, 'image/png'),
    file('manual.pdf', PDF, 'application/pdf'),
    file('slides.pptx', PPTX),
    file('notes.txt', TXT, 'text/plain'),
  ])
  for (const name of ['screen.png', 'manual.pdf', 'slides.pptx', 'notes.txt']) {
    await expect(page.getByRole('link', { name: `Download ${name}` })).toBeVisible()
  }
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: 'Download notes.txt' }).click(),
  ])
  expect(download.suggestedFilename()).toBe('notes.txt')
  expect(readFileSync(await download.path())).toEqual(TXT)
})

test('unsupported, empty and oversized files are refused before upload', async ({ page }) => {
  await signIn(page, 'spicuser')
  await page.goto('/new')
  await page.getByLabel('Attach files').setInputFiles([
    file('virus.exe', Buffer.from('MZ')),
    file('empty.txt', Buffer.alloc(0)),
    file('huge.pdf', Buffer.alloc(21 * 1024 * 1024, 'a')),
    file('fine.txt', TXT),
  ])
  const alert = page.getByRole('alert')
  await expect(alert).toContainText('virus.exe: Use JPG, PNG, PDF, PPTX or TXT.')
  await expect(alert).toContainText('empty.txt: The file is empty.')
  await expect(alert).toContainText('huge.pdf: Larger than 20 MB.')
  await expect(page.getByRole('button', { name: /^Remove / })).toHaveCount(1)
})

test('at most five files, and files can be removed before sending', async ({ page }) => {
  await signIn(page, 'spicuser')
  await page.goto('/new')
  const six = Array.from({ length: 6 }, (_, n) => file(`note${n}.txt`, Buffer.from(`note ${n}`)))
  await page.getByLabel('Attach files').setInputFiles(six)
  await expect(page.getByRole('alert')).toContainText('note5.txt: a complaint can have at most 5 files.')
  await expect(page.getByRole('button', { name: /^Remove / })).toHaveCount(5)
  await page.getByRole('button', { name: 'Remove note0.txt' }).click()
  await expect(page.getByRole('button', { name: /^Remove / })).toHaveCount(4)
})

test('a file whose content does not match is reported, the complaint is still saved', async ({ page }) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'HRS', unique('HRS leave page error'), [
    file('fake.png', Buffer.from('this is text, not a picture'), 'image/png'),
  ])
  await expect(page.getByRole('heading', { name: `Complaint #${id}` })).toBeVisible()
  const alert = page.getByRole('alert')
  await expect(alert).toContainText('These files could not be attached')
  await expect(alert).toContainText('fake.png: The content of this file does not match a .png file.')
  await expect(page.getByText('No files attached')).toBeVisible()
})

test('drag and drop adds a file', async ({ page }) => {
  await signIn(page, 'spicuser')
  await page.goto('/new')
  const dataTransfer = await page.evaluateHandle(() => {
    const data = new DataTransfer()
    data.items.add(new File(['dropped text'], 'dropped.txt', { type: 'text/plain' }))
    return data
  })
  const zone = page.getByText('Drag photos, screenshots or documents here').locator('..')
  await zone.dispatchEvent('dragover', { dataTransfer })
  await zone.dispatchEvent('drop', { dataTransfer })
  await expect(page.getByRole('button', { name: 'Remove dropped.txt' })).toBeVisible()
})

test('upload progress is shown while files are sent', async ({ page }) => {
  await page.route('**/api/v1/complaints/*/files', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500))
    await route.continue()
  })
  await signIn(page, 'spicuser')
  await fillForm(page, 'CSSW', unique('CSSW report does not open'), [file('slow.txt', TXT)])
  await page.getByRole('button', { name: 'Submit complaint' }).click()
  await expect(page.getByRole('button', { name: 'Uploading…' })).toBeDisabled()
  await expect(page.getByRole('progressbar', { name: 'Uploading slow.txt' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Download slow.txt' })).toBeVisible()
})

test('an empty description is explained next to the field', async ({ page }) => {
  await signIn(page, 'spicuser')
  await fillForm(page, 'Omega', '    ')
  await page.getByRole('button', { name: 'Submit complaint' }).click()
  const field = page.getByLabel('Describe the problem')
  await expect(field).toHaveAttribute('aria-invalid', 'true')
  await expect(page.getByText('Please describe the problem.')).toBeVisible()
  await expect(page).toHaveURL(/\/new$/)
})

test('"Other" with hardware words goes to the hardware team', async ({ page }) => {
  await signIn(page, 'spicuser')
  await raise(page, 'Other', unique('The monitor shows no display'))
  await expect(page.getByText('Hardware team', { exact: true })).toBeVisible()
})

test('employees cannot open each other’s complaints or files', async ({ page }) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Geotomo', unique('Geotomo map not loading'), [file('private.txt', TXT)])
  const href = await page.getByRole('link', { name: 'Download private.txt' }).getAttribute('href')
  await signOut(page)

  await signIn(page, 'gguser')
  await page.goto(`/complaints/${id}`)
  await expect(page.getByRole('heading', { name: 'Complaint not found' })).toBeVisible()
  expect((await page.request.get(href!)).status()).toBe(404)
  expect((await page.request.get(`/api/v1/complaints/${id}`)).status()).toBe(404)
})

test('hardware admin can open a hardware complaint, software admin cannot', async ({ page }) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Hardware', unique('Keyboard keys not working'))
  await signOut(page)

  await signIn(page, 'hwadmin')
  await page.goto(`/complaints/${id}`)
  await expect(page.getByRole('heading', { name: `Complaint #${id}` })).toBeVisible()
  await signOut(page)

  await signIn(page, 'swadmin')
  await page.goto(`/complaints/${id}`)
  await expect(page.getByRole('heading', { name: 'Complaint not found' })).toBeVisible()
})

test('more files can be added on the complaint page', async ({ page }) => {
  await signIn(page, 'spicuser')
  await raise(page, 'Omega', unique('Omega export fails'))
  await expect(page.getByText('No files attached')).toBeVisible()
  await page.getByLabel('Attach files').setInputFiles([file('later.txt', TXT)])
  await expect(page.getByText('1 file attached.')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Download later.txt' })).toBeVisible()
})

test('"Choose files" works from the keyboard', async ({ page }) => {
  await signIn(page, 'spicuser')
  await page.goto('/new')
  await page.getByRole('button', { name: 'Choose files' }).focus()
  const [chooser] = await Promise.all([page.waitForEvent('filechooser'), page.keyboard.press('Enter')])
  expect(chooser.isMultiple()).toBe(true)
})

test('complaint pages fit a small screen', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 })
  await signIn(page, 'spicuser')
  for (const path of ['/home', '/new']) {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    expect(overflow, path).toBeLessThanOrEqual(0)
  }
})
