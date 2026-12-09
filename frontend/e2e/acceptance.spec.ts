// Day 10: the final acceptance tests from docs/PLAN.md, run in order as one story. Unlike
// the daily tests, the people are NOT the seeded users: the super admin creates them on
// screen first (test 1), and they do the rest. Test 11 here is the automatic part (no
// request ever leaves this computer); the unplugged-cable test is in docs/UAT_CHECKLIST.md.
// Test 12 (backup restores) is deploy\restore.ps1, see docs/daily/DAY-10.md.
import { readFileSync } from 'node:fs'
import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test'

const SEEDED_PASSWORD = 'E2e-password-123' // matches backend/scripts/e2e_server.py
const PASSWORD = 'Uat-password-1234' // given by the super admin to the new users
const HEADER = { 'X-Requested-With': 'smartdesk' }
const run = Date.now().toString(36)
const user = {
  employee: `uat.emp${run}`,
  employee2: `uat.emp2${run}`,
  hardware: `uat.hw${run}`,
  approver: `uat.appr${run}`,
}
const PNG = Buffer.from('89504e470d0a1a0a' + '00'.repeat(40), 'hex')
const PDF = Buffer.from('%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n')
const STEPS = 'Keyboard checklist: unplug, wait ten seconds, plug in again.'
const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
const bell = (page: Page) => page.getByRole('button', { name: /^Notifications, \d+ unread$/ })

// Test 11 (automatic part): every request of every browser window in this story must stay
// on this computer's address: no CDN, fonts, telemetry or other outside service.
const outside: string[] = []
const local = new Set(['127.0.0.1', 'localhost', process.env.E2E_HOST])
function watch(context: BrowserContext) {
  context.on('request', (request) => {
    const url = new URL(request.url())
    if (!['data:', 'blob:'].includes(url.protocol) && !local.has(url.hostname)) outside.push(url.href)
  })
  context.on('page', (page) =>
    page.on('websocket', (socket) => {
      if (!local.has(new URL(socket.url()).hostname)) outside.push(socket.url())
    }),
  )
}

async function signIn(page: Page, username: string, password = PASSWORD) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

async function open(browser: Browser, username: string, password = PASSWORD) {
  const context = await browser.newContext()
  watch(context)
  const page = await context.newPage()
  await signIn(page, username, password)
  return page
}

async function raise(page: Page, description: string, files: Parameters<Page['setInputFiles']>[1] = []) {
  await page.goto('/new')
  await page.getByLabel('Issue type').selectOption({ label: 'Hardware' })
  await page.getByLabel('Describe the problem').fill(description)
  if (Array.isArray(files) && files.length) await page.getByLabel('Attach files').setInputFiles(files)
  await button(page, 'Submit complaint').click()
  await expect(page).toHaveURL(/\/complaints\/\d+$/)
  return Number(page.url().split('/').pop())
}

// Support staff moves a complaint through the API (the screens are tested in day4/day6).
async function move(page: Page, id: number, status: string, remark?: string) {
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

test.describe.serial('final acceptance tests (docs/PLAN.md)', () => {
  let employee: Page
  let employee2: Page
  let hardware: Page
  let approver: Page
  let first: number // the employee's complaint with a photo and a PDF
  let fileUrl: string // one of its files
  let solutionId: number

  test.afterAll(async () => {
    for (const page of [employee, employee2, hardware, approver]) await page?.context().close()
  })

  test('1. super admin creates the employees, the hardware admin and the approver', async ({ browser }) => {
    const boss = await open(browser, 'superadmin', SEEDED_PASSWORD)
    await boss.goto('/users')
    const people: [string, string, string][] = [
      [user.employee, 'Employee', 'SPIC'],
      [user.employee2, 'Employee', 'G&G'],
      [user.hardware, 'Hardware admin', 'IT'],
      [user.approver, 'Approver', 'IT'],
    ]
    for (const [username, role, department] of people) {
      await button(boss, 'Add user').click()
      await boss.getByLabel('Username').fill(username)
      await boss.getByLabel('Full name').fill(`Test ${role} ${run}`)
      await boss.getByLabel('Department').fill(department)
      await boss.getByLabel('Role').selectOption({ label: role })
      await boss.getByLabel('Password').fill(PASSWORD)
      await button(boss, 'Save').click()
      await expect(boss.getByRole('status')).toHaveText(`Created user ${username}.`)
    }
    await boss.context().close()
    // Each new person can sign in with what the super admin gave them.
    employee = await open(browser, user.employee)
    employee2 = await open(browser, user.employee2)
    hardware = await open(browser, user.hardware)
    approver = await open(browser, user.approver)
  })

  test('2. employee raises a hardware issue with a photo and a PDF', async () => {
    await hardware.goto('/queue')
    await expect(bell(hardware)).toBeVisible()
    first = await raise(employee, `The chair at my desk ${run} has a broken wheel`, [
      { name: 'chair.png', mimeType: 'image/png', buffer: PNG },
      { name: 'receipt.pdf', mimeType: 'application/pdf', buffer: PDF },
    ])
    await expect(employee.getByText(/has been raised\. The hardware team will look at it\./)).toBeVisible()
    await expect(employee.getByRole('link', { name: 'Download chair.png' })).toBeVisible()
    await expect(employee.getByRole('link', { name: 'Download receipt.pdf' })).toBeVisible()
  })

  test('3. hardware admin is told live and opens the files', async () => {
    // No reload: the notification arrives over the live connection.
    await expect(hardware.getByTestId('live-toast').filter({ hasText: `complaint #${first}` })).toBeVisible()
    await bell(hardware).click()
    await hardware.getByRole('link', { name: new RegExp(`Unread: .*#${first}`) }).click()
    await expect(hardware).toHaveURL(new RegExp(`/complaints/${first}$`))
    for (const [name, bytes] of [['chair.png', PNG], ['receipt.pdf', PDF]] as const) {
      const download = hardware.waitForEvent('download')
      await hardware.getByRole('link', { name: `Download ${name}` }).click()
      expect(readFileSync(await (await download).path())).toEqual(bytes)
    }
    fileUrl = (await hardware.getByRole('link', { name: 'Download receipt.pdf' }).getAttribute('href'))!
    expect(fileUrl).toMatch(/^\/api\/v1\/files\/\d+/)
  })

  test('9. an unknown issue gets no invented answer (the chair is in no solution)', async () => {
    const panel = hardware.getByRole('region', { name: 'AI draft reply' })
    await expect(panel.getByText('No approved solution is close enough')).toBeVisible({ timeout: 15_000 })
    await expect(panel.getByText('nothing was invented')).toBeVisible()
    await expect(button(hardware, 'Approve and send')).toHaveCount(0)
  })

  test('4. admin resolves it; the employee gets "issue resolved"', async () => {
    await move(hardware, first, 'ASSIGNED')
    await move(hardware, first, 'IN_PROGRESS')
    await move(hardware, first, 'RESOLVED', 'New chair delivered')
    await expect(
      employee.getByTestId('live-toast').filter({ hasText: `complaint #${first} has been resolved` }),
    ).toBeVisible()
    await employee.goto(`/complaints/${first}`)
    await expect(employee.getByText('Did this solve your problem?')).toBeVisible()
    await button(employee, 'Yes, it is fixed').click()
    await expect(employee.getByText('Thank you. The complaint is closed.')).toBeVisible()
  })

  test('5. the author cannot approve their own solution; the approver can', async () => {
    await hardware.goto('/solutions/new')
    await hardware.getByLabel('Title', { exact: true }).fill(`Keyboard types wrong letters ${run}`)
    await hardware.getByLabel('Solution steps').fill('1. Unplug the keyboard.\n2. Wait ten seconds.\n3. Plug it in again.')
    await button(hardware, 'Save as draft').click()
    await expect(hardware).toHaveURL(/\/solutions\/\d+$/)
    solutionId = Number(hardware.url().split('/').pop())
    await hardware
      .locator('input[type=file]')
      .setInputFiles({ name: 'keyboard-steps.txt', mimeType: 'text/plain', buffer: Buffer.from(STEPS) })
    await expect(hardware.getByRole('link', { name: 'keyboard-steps.txt' })).toBeVisible()
    await button(hardware, 'Send for approval').click()
    await expect(hardware.getByText('Waiting for an approver.')).toBeVisible()
    // No button for the author, and the server refuses too (rule 4).
    await expect(button(hardware, 'Approve…')).toHaveCount(0)
    const solution = await (await hardware.request.get(`/api/v1/solutions/${solutionId}`)).json()
    const version = solution.versions[0].id
    const self = await hardware.request.post(`/api/v1/versions/${version}/approve`, {
      headers: HEADER,
      data: { password: PASSWORD },
    })
    expect(self.status()).toBe(403)

    await approver.getByRole('link', { name: 'Approvals' }).click()
    await approver.getByRole('link', { name: `Keyboard types wrong letters ${run}` }).click()
    await button(approver, 'Approve…').click()
    await approver.getByLabel('Type your password to approve').fill(PASSWORD)
    await button(approver, 'Approve this version').click()
    await expect(approver.getByText('Approved. This version is now live and searchable.')).toBeVisible()
  })

  let second: number
  test('6. a second employee describes it in other words; an AI draft appears', async () => {
    second = await raise(employee2, `Some keys print the wrong characters (${run})`)
    await hardware.goto(`/complaints/${second}`)
    const panel = hardware.getByRole('region', { name: 'AI draft reply' })
    await expect(panel.getByLabel('Reply to the employee')).toBeVisible({ timeout: 15_000 })
    await expect(panel.getByText('The employee sees nothing until you approve.')).toBeVisible()
    await expect(panel.getByRole('link', { name: `Keyboard types wrong letters ${run}` })).toBeVisible()
    // Rule 6: nothing reaches the employee before the admin approves.
    await employee2.reload()
    await expect(employee2.getByRole('heading', { name: 'History' })).toBeVisible()
    await expect(employee2.getByText('Answer from the support team')).toHaveCount(0)
  })

  test('7. admin approves; the employee reads it and downloads the document', async () => {
    const panel = hardware.getByRole('region', { name: 'AI draft reply' })
    const reply = panel.getByLabel('Reply to the employee')
    await reply.fill('1. Unplug the keyboard [1]. 2. Plug it in again [1].')
    // A late live event about the same draft reloads the panel; the admin's edit must stay.
    // (Found on Day 10: the reload used to put the AI's text back.)
    const reloaded = hardware.waitForResponse((r) => r.url().endsWith(`/complaints/${second}/draft`))
    await hardware.evaluate((id) => {
      const detail = { type: 'draft.ready', complaint_id: id, solution_id: null, message: '' }
      window.dispatchEvent(new CustomEvent('smartdesk:live', { detail }))
    }, second)
    await reloaded
    await expect(reply).toHaveValue('1. Unplug the keyboard [1]. 2. Plug it in again [1].')
    await button(hardware, 'Approve and send').click()
    await expect(hardware.getByText('The reply was sent to the employee')).toBeVisible()
    await employee2.reload()
    await expect(employee2.getByText('Answer from the support team')).toBeVisible()
    await expect(employee2.getByText('1. Unplug the keyboard [1]. 2. Plug it in again [1].')).toBeVisible()
    const download = employee2.waitForEvent('download')
    await employee2.getByRole('link', { name: 'Download keyboard-steps.txt' }).click()
    expect(readFileSync(await (await download).path()).toString()).toBe(STEPS)
  })

  test('8. "No" on "Did this solve it?" reopens the ticket', async () => {
    await button(employee2, 'No, it is not fixed').click()
    await employee2.getByLabel('What is still wrong?').fill('The same keys are still wrong')
    await button(employee2, 'Reopen the complaint').click()
    await expect(employee2.getByText('The complaint has been reopened.')).toBeVisible()
    await expect(employee2.getByText('Reopened', { exact: true }).first()).toBeVisible()
  })

  test("10. employees cannot reach others' tickets or files", async () => {
    // The second employee tries the first employee's complaint and file directly.
    expect((await employee2.request.get(`/api/v1/complaints/${first}`)).status()).toBe(404)
    expect((await employee2.request.get(fileUrl)).status()).toBe(404)
    await employee2.goto(`/complaints/${first}`)
    await expect(employee2.getByText(`The chair at my desk ${run}`)).toHaveCount(0)
    // And the reverse; the owner still can.
    expect((await employee.request.get(`/api/v1/complaints/${second}`)).status()).toBe(404)
    expect((await employee.request.get(fileUrl)).status()).toBe(200)
    // The employee's list holds only their own complaints.
    const list = await (await employee2.request.get('/api/v1/complaints')).json()
    const ids = (list.items ?? list).map((c: { id: number }) => c.id)
    expect(ids).toContain(second)
    expect(ids).not.toContain(first)
  })

  test('11. nothing was loaded from outside this computer (automatic part)', async () => {
    expect(outside).toEqual([])
  })
})
