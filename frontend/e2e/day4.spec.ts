// Day 4: the support queue, working on a complaint, messages, internal notes, history.
import { expect, test, type Page } from '@playwright/test'

const PASSWORD = 'E2e-password-123' // matches backend/scripts/e2e_server.py
const HEADER = { 'X-Requested-With': 'smartdesk' }

let counter = 0
const unique = (text: string) => `${text} (test ${Date.now()}-${++counter})`
// "Today" in the office time zone (India), as the backend counts days.
const today = () => new Date(Date.now() + 5.5 * 3600_000).toISOString().slice(0, 10)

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

async function searchQueue(page: Page, text: string) {
  await page.getByRole('textbox', { name: 'Search' }).fill(text)
  await page.getByRole('button', { name: 'Search', exact: true }).click()
}

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })

test('the queue shows the team’s complaints and filters them', async ({ page }) => {
  const tag = unique('Queue check')
  await signIn(page, 'spicuser')
  const omega = await raise(page, 'Omega', `${tag} Omega will not start`)
  const printer = await raise(page, 'Hardware', `${tag} printer jammed`)
  await signOut(page)

  await signIn(page, 'swadmin')
  await expect(page).toHaveURL(/\/queue$/)
  await expect(page.getByRole('heading', { name: 'Complaint queue' })).toBeVisible()
  await searchQueue(page, tag)
  await expect(page.getByRole('heading', { name: '1 complaint', exact: true })).toBeVisible()
  const row = page.getByRole('row').filter({ hasText: tag })
  await expect(row).toContainText('Test SPIC User')
  await expect(row).toContainText('Omega')
  await expect(row).toContainText('Medium')
  await expect(page.getByRole('link', { name: `Open complaint ${printer}` })).toHaveCount(0)

  // Filters are in the address and survive a reload.
  await page.getByLabel('Status').selectOption('ASSIGNED')
  await expect(page.getByText('No complaints match these filters')).toBeVisible()
  await page.reload()
  await expect(page.getByLabel('Status')).toHaveValue('ASSIGNED')
  await expect(page.getByRole('textbox', { name: 'Search' })).toHaveValue(tag)
  await page.getByLabel('Status').selectOption('NEW')
  await expect(page.getByRole('link', { name: `Open complaint ${omega}` })).toBeVisible()

  // Search by Issue ID.
  await page.getByRole('button', { name: 'Clear filters' }).first().click()
  await searchQueue(page, `#${omega}`)
  await expect(page.getByRole('heading', { name: '1 complaint', exact: true })).toBeVisible()
  await signOut(page)

  // The super admin sees both, and can narrow by team.
  await signIn(page, 'superadmin')
  await page.getByRole('link', { name: 'Queue' }).click()
  await searchQueue(page, tag)
  await expect(page.getByRole('heading', { name: '2 complaints' })).toBeVisible()
  await page.getByLabel('Team').selectOption('hardware')
  await expect(page.getByRole('link', { name: `Open complaint ${printer}` })).toBeVisible()
  await expect(page.getByRole('link', { name: `Open complaint ${omega}` })).toHaveCount(0)
})

test('date filters: wrong order is explained, today finds today’s complaints', async ({ page }) => {
  const tag = unique('Date check')
  await signIn(page, 'spicuser')
  const id = await raise(page, 'HRS', `${tag} payslip missing`)
  await signOut(page)

  await signIn(page, 'swadmin')
  await searchQueue(page, tag)
  await page.getByLabel('From date').fill('2026-03-05')
  await page.getByLabel('To date').fill('2026-03-01')
  await expect(page.getByText('Must be on or before the "To" date.')).toBeVisible()
  await expect(page.getByText('Fix the dates to see complaints.')).toBeVisible()
  await page.getByLabel('From date').fill(today())
  await page.getByLabel('To date').fill(today())
  await expect(page.getByRole('link', { name: `Open complaint ${id}` })).toBeVisible()
  await page.getByLabel('From date').fill('2020-01-01')
  await page.getByLabel('To date').fill('2020-01-31')
  await expect(page.getByText('No complaints match these filters')).toBeVisible()
})

test('full flow: take it, ask the employee, resolve with a remark, close', async ({ page }) => {
  const description = unique('Geotomo crashes on export')
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Geotomo', description)
  // The employee sees no staff controls on their own complaint.
  await expect(page.getByRole('heading', { name: 'Next step' })).toHaveCount(0)
  await expect(page.getByLabel('Internal note (only support staff can see it)')).toHaveCount(0)
  await signOut(page)

  await signIn(page, 'swadmin')
  await page.goto(`/complaints/${id}`)
  await button(page, 'Take it').click()
  await expect(page.getByText('Status changed to "Assigned".')).toBeVisible()
  await expect(page.getByText('Test Software Admin').first()).toBeVisible()
  await button(page, 'Start work').click()
  await expect(page.getByText('Status changed to "In progress".')).toBeVisible()

  await page.getByLabel('Write a message').fill('Which file were you exporting?')
  await button(page, 'Send message').click()
  await expect(page.getByRole('list', { name: 'Messages' })).toContainText('Which file')
  await page.getByLabel('Internal note (only support staff can see it)').check()
  await page.getByLabel('Internal note', { exact: true }).fill('Probably the old plugin')
  await button(page, 'Save note').click()
  await expect(page.getByText('Probably the old plugin')).toBeVisible()
  await page.getByLabel('Note for the history (optional)').fill('Asked for the file name')
  await button(page, 'Wait for employee').click()
  await expect(page.getByText('Status changed to "Waiting for employee".')).toBeVisible()
  await signOut(page)

  // The employee is asked to reply and never sees the internal note.
  await signIn(page, 'spicuser')
  await page.goto(`/complaints/${id}`)
  await expect(page.getByText('The support team needs more information from you.')).toBeVisible()
  await expect(page.getByText('Which file were you exporting?')).toBeVisible()
  await expect(page.getByText('Probably the old plugin')).toHaveCount(0)
  await expect(page.getByText('Internal note')).toHaveCount(0)
  await page.getByLabel('Write a message').fill('survey_2026.xyz')
  await button(page, 'Send message').click()
  await expect(page.getByText('survey_2026.xyz')).toBeVisible()
  await signOut(page)

  await signIn(page, 'swadmin')
  await page.goto(`/complaints/${id}`)
  await expect(page.getByText('survey_2026.xyz')).toBeVisible()
  await button(page, 'Start work').click()
  await expect(button(page, 'Mark resolved')).toBeDisabled()
  await expect(page.getByText('first save the remark')).toBeVisible()
  await page.getByLabel('Remark (action taken)').fill('Plugin updated to version 5.2')
  await page.getByLabel('Priority').selectOption('high')
  await button(page, 'Save changes').click()
  await expect(page.getByText('Changes saved.')).toBeVisible()
  await button(page, 'Mark resolved').click()
  await expect(page.getByText('Status changed to "Resolved".')).toBeVisible()
  await button(page, 'Close').click()
  await expect(page.getByText('Status changed to "Closed".')).toBeVisible()
  await expect(button(page, 'Reopen')).toBeVisible()
  await expect(button(page, 'Save changes')).toHaveCount(0)

  const history = page.getByRole('list', { name: 'History' })
  await expect(history).toContainText('Complaint raised')
  await expect(history).toContainText('Status: New → Assigned')
  await expect(history).toContainText('“Asked for the file name”')
  await expect(history).toContainText('Priority: Medium → High')
  await expect(history).toContainText('Remark updated')
  await expect(history).toContainText('Status: Resolved → Closed')
  await signOut(page)

  await signIn(page, 'spicuser')
  await page.goto(`/complaints/${id}`)
  await expect(page.getByText('Closed', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('Plugin updated to version 5.2')).toBeVisible()
  await expect(page.getByText('This complaint is closed.')).toBeVisible()
  await expect(page.getByLabel('Write a message')).toHaveCount(0)
  await page.getByRole('link', { name: 'Home' }).click()
  const row = page.getByRole('row').filter({ hasText: description })
  await expect(row).toContainText('Plugin updated to version 5.2')
  await expect(row).toContainText('Test Software Admin')
})

test('changing the issue type hands the complaint to the other team', async ({ page }) => {
  const description = unique('Monitor flickers, filed as Omega by mistake')
  await signIn(page, 'gguser')
  const id = await raise(page, 'Omega', description)
  await signOut(page)

  await signIn(page, 'swadmin')
  await page.goto(`/complaints/${id}`)
  await expect(page.getByLabel('Team')).toBeDisabled()
  await page.getByLabel('Issue type').selectOption({ label: 'Hardware' })
  await expect(page.getByLabel('Team')).toHaveValue('hardware')
  await button(page, 'Save changes').click()
  await expect(page.getByText('has left your queue')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Next step' })).toHaveCount(0)
  await signOut(page)

  await signIn(page, 'hwadmin')
  await searchQueue(page, description)
  await page.getByRole('link', { name: `Open complaint ${id}` }).click()
  // Wait for the complaint page first: the queue also has a checkbox whose label contains
  // "Action by", and an exact label keeps the two apart.
  await expect(page.getByRole('heading', { name: `Complaint #${id}` })).toBeVisible()
  await page.getByLabel('Action by', { exact: true }).selectOption({ label: 'Test Hardware Admin' })
  await button(page, 'Save changes').click()
  await expect(page.getByText('Changes saved.')).toBeVisible()
  await expect(page.getByText('Assigned', { exact: true }).first()).toBeVisible()
  await expect(page.getByRole('list', { name: 'History' })).toContainText(
    'Team: Software team → Hardware team',
  )
})

test('the backend refuses what the screen does not offer', async ({ page }) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'CSSW', unique('CSSW report empty'))
  const api = page.request
  // An employee cannot change status or details, even on their own complaint.
  let response = await api.post(`/api/v1/complaints/${id}/status`, {
    headers: HEADER,
    data: { status: 'CLOSED', version: 1 },
  })
  expect(response.status()).toBe(403)
  response = await api.patch(`/api/v1/complaints/${id}`, { headers: HEADER, data: { priority: 'high', version: 1 } })
  expect(response.status()).toBe(403)
  response = await api.post(`/api/v1/complaints/${id}/comments`, {
    headers: HEADER,
    data: { text: 'sneaky', internal: true },
  })
  expect(response.status()).toBe(403)
  // Without the app header the request is refused before anything else.
  response = await api.post(`/api/v1/complaints/${id}/comments`, { data: { text: 'hi' } })
  expect(response.status()).toBe(403)
  await signOut(page)

  // A status jump that skips the rules is refused.
  await signIn(page, 'swadmin')
  response = await page.request.post(`/api/v1/complaints/${id}/status`, {
    headers: HEADER,
    data: { status: 'CLOSED', version: 1 },
  })
  expect(response.status()).toBe(409)
  expect((await response.json()).error.code).toBe('invalid_status_move')
  await signOut(page)

  // The hardware admin cannot even see a software complaint.
  await signIn(page, 'hwadmin')
  response = await page.request.patch(`/api/v1/complaints/${id}`, {
    headers: HEADER,
    data: { priority: 'high', version: 1 },
  })
  expect(response.status()).toBe(404)
})

test('employees and approvers have no queue', async ({ page }) => {
  for (const username of ['spicuser', 'approver']) {
    await signIn(page, username)
    await expect(page.getByRole('link', { name: 'Queue' })).toHaveCount(0)
    await page.goto('/queue')
    await expect(page.getByRole('heading', { name: 'No access' })).toBeVisible()
    await signOut(page)
  }
})

test('queue and staff panel fit a small screen', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 })
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Paradigm', unique('Small screen check'))
  await signOut(page)
  await signIn(page, 'swadmin')
  for (const path of ['/queue', `/complaints/${id}`]) {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    )
    expect(overflow, path).toBeLessThanOrEqual(0)
  }
})
