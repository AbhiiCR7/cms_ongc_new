// Day 6: live notifications, "Is it fixed?", and the Word and Excel reports.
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

async function raise(page: Page, type: string, description: string) {
  await page.goto('/new')
  await page.getByLabel('Issue type').selectOption({ label: type })
  await page.getByLabel('Describe the problem').fill(description)
  await page.getByRole('button', { name: 'Submit complaint' }).click()
  await expect(page).toHaveURL(/\/complaints\/\d+$/)
  return Number(page.url().split('/').pop())
}

// Support staff steps through the API: fast, and the screens are tested elsewhere.
async function staffMove(page: Page, id: number, status: string, remark?: string) {
  const url = `/api/v1/complaints/${id}`
  let version = (await (await page.request.get(url)).json()).version
  if (remark) {
    const saved = await page.request.patch(url, { headers: HEADER, data: { version, remark } })
    expect(saved.status()).toBe(200)
    version = (await saved.json()).version
  }
  const moved = await page.request.post(`${url}/status`, { headers: HEADER, data: { version, status } })
  expect(moved.status(), await moved.text()).toBe(200)
}

async function resolve(page: Page, id: number) {
  await staffMove(page, id, 'ASSIGNED')
  await staffMove(page, id, 'IN_PROGRESS')
  await staffMove(page, id, 'RESOLVED', 'Reinstalled the licence')
}

const bell = (page: Page) => page.getByRole('button', { name: /^Notifications, \d+ unread$/ })

test('a new complaint reaches the support team live, and opening it marks it read', async ({
  page,
  browser,
}) => {
  await signIn(page, 'swadmin')
  await page.goto('/queue')
  await expect(bell(page)).toBeVisible()
  // The server's own count, not the bell's (which may not have loaded yet).
  const before = (await (await page.request.get('/api/v1/notifications')).json()).unread
  await expect(bell(page)).toHaveAccessibleName(`Notifications, ${before} unread`)

  // The employee, in another browser, raises a complaint. The admin does not reload.
  const other = await browser.newContext()
  const employee = await other.newPage()
  await signIn(employee, 'spicuser')
  // CSSW: no approved solution fits, so no AI-draft notification comes as well (Day 8).
  const id = await raise(employee, 'CSSW', unique('CSSW live'))
  await other.close()

  await expect(bell(page)).toHaveAccessibleName(`Notifications, ${before + 1} unread`)
  await expect(page.getByTestId('live-toast').filter({ hasText: `complaint #${id}` })).toBeVisible()

  await bell(page).click()
  await page.getByRole('link', { name: new RegExp(`Unread: .*#${id}`) }).click()
  await expect(page).toHaveURL(new RegExp(`/complaints/${id}$`))
  await expect(bell(page)).toHaveAccessibleName(`Notifications, ${before} unread`)
})

test('the employee is told it is resolved, reopens it with a reason, then confirms it is fixed', async ({
  page,
  browser,
}) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Paradigm', unique('Paradigm confirm'))
  await expect(page.getByText('Did this solve your problem?')).toHaveCount(0) // not resolved yet

  const other = await browser.newContext()
  const staff = await other.newPage()
  await signIn(staff, 'swadmin')
  await resolve(staff, id)

  // Live: no reload on the employee's screen.
  await expect(page.getByTestId('live-toast').filter({ hasText: `complaint #${id} has been resolved` })).toBeVisible()
  await page.goto(`/complaints/${id}`)
  await expect(page.getByText('Did this solve your problem?')).toBeVisible()

  // "No" needs a reason of at least five characters.
  await button(page, 'No, it is not fixed').click()
  await expect(button(page, 'Reopen the complaint')).toBeDisabled()
  await page.getByLabel('What is still wrong?').fill('Still crashes')
  await button(page, 'Reopen the complaint').click()
  await expect(page.getByText('The complaint has been reopened.')).toBeVisible()
  await expect(page.getByText('Reopened', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('Did this solve your problem?')).toHaveCount(0)
  await expect(page.getByText('Not fixed: Still crashes')).toBeVisible()

  // The support team resolves it again; this time it is fixed.
  await staffMove(staff, id, 'IN_PROGRESS')
  await staffMove(staff, id, 'RESOLVED', 'Replaced the config file')
  await other.close()
  await page.reload()
  await button(page, 'Yes, it is fixed').click()
  await expect(page.getByText('Thank you. The complaint is closed.')).toBeVisible()
  await expect(page.getByText('Closed', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('Did this solve your problem?')).toHaveCount(0)
})

test('only the owner is asked "Is it fixed?"', async ({ page, browser }) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Omega', unique('Omega not yours'))
  await page.request.get('/api/v1/auth/me')
  const other = await browser.newContext()
  const staff = await other.newPage()
  await signIn(staff, 'swadmin')
  await resolve(staff, id)
  await staff.goto(`/complaints/${id}`)
  await expect(staff.getByRole('heading', { name: `Complaint #${id}` })).toBeVisible()
  await expect(staff.getByText('Did this solve your problem?')).toHaveCount(0)
  await other.close()
})

test('staff download the Excel and Word reports', async ({ page }) => {
  await signIn(page, 'swadmin')
  await page.getByRole('link', { name: 'Report' }).click()
  await expect(page.getByRole('heading', { name: 'Report' })).toBeVisible()

  for (const [name, extension] of [
    ['Download Excel', 'xlsx'],
    ['Download Word', 'docx'],
  ]) {
    const download = page.waitForEvent('download')
    await button(page, name).click()
    const file = await download
    expect(file.suggestedFilename()).toMatch(
      new RegExp(`^smartdesk-report-SPIC-\\d{4}-\\d{2}-\\d{2}-to-\\d{4}-\\d{2}-\\d{2}\\.${extension}$`),
    )
    // Both formats are zip files, which start with "PK".
    const bytes = await (await import('node:fs/promises')).readFile((await file.path())!)
    expect(bytes.subarray(0, 2).toString()).toBe('PK')
    await expect(page.getByText(`has been downloaded.`)).toBeVisible()
  }
})

test('wrong report dates are explained and nothing is downloaded', async ({ page }) => {
  await signIn(page, 'hwadmin')
  await page.goto('/report')
  await page.getByLabel('Start date').fill('2026-12-10')
  await page.getByLabel('End date').fill('2026-12-01')
  await expect(page.getByText('The start date must be on or before the end date.')).toBeVisible()
  await expect(button(page, 'Download Excel')).toBeDisabled()
  await expect(button(page, 'Download Word')).toBeDisabled()

  await page.getByLabel('Start date').fill('2020-01-01')
  await page.getByLabel('End date').fill('2026-12-01')
  await expect(page.getByText('Choose a period of at most 366 days.')).toBeVisible()
})

test('employees have no Report page, and the server refuses them too', async ({ page }) => {
  await signIn(page, 'spicuser')
  await expect(page.getByRole('link', { name: 'Report' })).toHaveCount(0)
  await page.goto('/report')
  await expect(page.getByRole('heading', { name: 'No access' })).toBeVisible()
  const direct = await page.request.get(
    '/api/v1/reports/complaints.xlsx?start_date=2026-12-01&end_date=2026-12-02',
  )
  expect(direct.status()).toBe(403)
})

test('notifications are private: an employee sees none of the team notifications', async ({
  page,
}) => {
  await signIn(page, 'gguser')
  const list = await (await page.request.get('/api/v1/notifications')).json()
  expect(list.items.every((n: { message: string }) => !n.message.startsWith('New '))).toBe(true)
  const other = await page.request.post('/api/v1/notifications/1/read', { headers: HEADER })
  expect([204, 404]).toContain(other.status()) // 204 only if notification 1 is their own
  const mine = (list.items as { id: number }[]).some((n) => n.id === 1)
  expect(other.status()).toBe(mine ? 204 : 404)
})
