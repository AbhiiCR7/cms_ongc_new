// Day 5 foundation: two people editing at once, new statuses, request ids.
import { expect, test, type Page } from '@playwright/test'

const PASSWORD = 'E2e-password-123' // matches backend/scripts/e2e_server.py
const HEADER = { 'X-Requested-With': 'smartdesk' }

let counter = 0
const unique = (text: string) => `${text} (test ${Date.now()}-${++counter})`
const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })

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

async function raise(page: Page, type: string, description: string) {
  await page.goto('/new')
  await page.getByLabel('Issue type').selectOption({ label: type })
  await page.getByLabel('Describe the problem').fill(description)
  await page.getByRole('button', { name: 'Submit complaint' }).click()
  await expect(page).toHaveURL(/\/complaints\/\d+$/)
  return Number(page.url().split('/').pop())
}

test('when two admins edit at once, the later one is warned, nothing is overwritten', async ({
  page,
  browser,
}) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Omega', unique('Omega two editors'))
  await signOut(page)

  // The software admin opens the complaint...
  await signIn(page, 'swadmin')
  await page.goto(`/complaints/${id}`)
  await expect(page.getByRole('heading', { name: 'Details' })).toBeVisible()

  // ...while the super admin, in another browser, saves a remark first.
  const other = await browser.newContext()
  const boss = await other.newPage()
  await signIn(boss, 'superadmin')
  const current = await (await boss.request.get(`/api/v1/complaints/${id}`)).json()
  const saved = await boss.request.patch(`/api/v1/complaints/${id}`, {
    headers: HEADER,
    data: { version: current.version, remark: 'Super admin got there first' },
  })
  expect(saved.status()).toBe(200)
  await other.close()

  // The software admin now saves from the old screen.
  await page.getByLabel('Priority').selectOption('high')
  await button(page, 'Save changes').click()
  await expect(page.getByText('Someone else changed this complaint a moment ago.')).toBeVisible()
  await expect(page.getByLabel('Remark (action taken)')).toHaveValue('Super admin got there first')
  await expect(page.getByLabel('Priority')).toHaveValue('medium')

  // Saving again on the fresh screen works.
  await page.getByLabel('Priority').selectOption('high')
  await button(page, 'Save changes').click()
  await expect(page.getByText('Changes saved.')).toBeVisible()
})

test('a complaint can be escalated and taken back', async ({ page }) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Paradigm', unique('Paradigm escalation'))
  await signOut(page)

  await signIn(page, 'swadmin')
  await page.goto(`/complaints/${id}`)
  await expect(button(page, 'Escalate')).toBeVisible()
  await button(page, 'Take it').click()
  await expect(page.getByText('Status changed to "Assigned".')).toBeVisible()
  await button(page, 'Escalate').click()
  await expect(page.getByText('Status changed to "Escalated".')).toBeVisible()
  await expect(page.getByText('Escalated', { exact: true }).first()).toBeVisible()
  // "Send for approval" is never a button: it happens only through the approval steps.
  await button(page, 'Start work').click()
  await expect(page.getByText('Status changed to "In progress".')).toBeVisible()
  await expect(button(page, 'Send for approval')).toHaveCount(0)
  await expect(page.getByRole('list', { name: 'History' })).toContainText(
    'Status: Assigned → Escalated',
  )

  // The queue can filter on the new status.
  await page.goto('/queue?status=ESCALATED')
  await expect(page.getByLabel('Status')).toHaveValue('ESCALATED')
})

test('errors carry a request id, and the old /api paths are gone', async ({ page }) => {
  await signIn(page, 'spicuser')
  const response = await page.request.get('/api/v1/complaints/999999')
  expect(response.status()).toBe(404)
  const body = await response.json()
  expect(body.error.request_id).toMatch(/^[0-9a-f]{16}$/)
  expect(response.headers()['x-request-id']).toBe(body.error.request_id)
  expect((await page.request.get('/api/complaints/1')).status()).toBe(404)
})

test('Geotomo is spelled as in the brief', async ({ page }) => {
  await signIn(page, 'spicuser')
  await page.goto('/new')
  await expect(page.getByLabel('Issue type').locator('option', { hasText: 'Geotomo' })).toHaveCount(1)
  await expect(page.getByLabel('Issue type').locator('option', { hasText: 'Geotoma' })).toHaveCount(0)
})
