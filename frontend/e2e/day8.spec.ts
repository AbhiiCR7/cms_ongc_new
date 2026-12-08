// Day 8: the AI. The browser-test server uses a predictable fake AI (backend/tests/fake_ai.py),
// so these tests check the screens and the rules, not the model. The real models are
// checked by backend/tests/test_ai_real.py.
import { expect, test, type Browser, type Page } from '@playwright/test'

const PASSWORD = 'E2e-password-123' // matches backend/scripts/e2e_server.py
const HEADER = { 'X-Requested-With': 'smartdesk' }
const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })

async function signIn(page: Page, username: string) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

async function asUser(browser: Browser, username: string) {
  const context = await browser.newContext()
  const page = await context.newPage()
  await signIn(page, username)
  return { page, close: () => context.close() }
}

// Writes, submits and approves a solution through the API (fast), with an optional document.
async function publish(
  browser: Browser,
  author: string,
  team: 'hardware' | 'software',
  title: string,
  body: string,
  document?: { name: string; text: string },
) {
  const writer = await asUser(browser, author)
  const made = await writer.page.request.post('/api/v1/solutions', {
    headers: HEADER,
    data: { title, team, body },
  })
  expect(made.status()).toBe(201)
  const solution = await made.json()
  const version = solution.versions[0].id
  if (document) {
    const added = await writer.page.request.post(`/api/v1/versions/${version}/files`, {
      headers: HEADER,
      multipart: {
        file: { name: document.name, mimeType: 'text/plain', buffer: Buffer.from(document.text) },
      },
    })
    expect(added.status()).toBe(201)
  }
  await writer.page.request.post(`/api/v1/versions/${version}/submit`, { headers: HEADER })
  await writer.close()
  const approver = await asUser(browser, 'approver')
  const approved = await approver.page.request.post(`/api/v1/versions/${version}/approve`, {
    headers: HEADER,
    data: { password: PASSWORD },
  })
  expect(approved.status()).toBe(200)
  await approver.close()
  return solution.id as number
}

async function raise(page: Page, type: string, description: string) {
  await page.goto('/new')
  await page.getByLabel('Issue type').selectOption({ label: type })
  await page.getByLabel('Describe the problem').fill(description)
  await button(page, 'Submit complaint').click()
  await expect(page).toHaveURL(/\/complaints\/\d+$/)
  return Number(page.url().split('/').pop())
}

test('a known problem gets an AI draft; the admin edits and sends it; the employee reads it, downloads the document and reopens', async ({
  page,
  browser,
}) => {
  await publish(browser, 'hwadmin', 'hardware', 'Monitor shows no picture',
    '1. Check the monitor cable.\n2. Press the power button on the monitor.',
    { name: 'monitor-steps.txt', text: 'Monitor checklist' })

  await signIn(page, 'spicuser')
  const id = await raise(page, 'Hardware', 'My screen stays black after I switch on the PC')
  // Rule 6: the employee sees nothing yet, and "no answer yet" is not an error.
  await page.reload()
  await expect(page.getByRole('heading', { name: 'History' })).toBeVisible()
  await expect(page.getByText('Answer from the support team')).toHaveCount(0)
  await expect(page.getByRole('alert')).toHaveCount(0)

  const admin = await asUser(browser, 'hwadmin')
  await admin.page.goto(`/complaints/${id}`)
  const panel = admin.page.getByRole('region', { name: 'AI draft reply' })
  const reply = panel.getByLabel('Reply to the employee')
  await expect(reply).toBeVisible({ timeout: 15_000 })
  await expect(panel.getByText('The employee sees nothing until you approve.')).toBeVisible()
  await expect(panel.getByRole('link', { name: 'Monitor shows no picture' })).toBeVisible()
  await expect(panel.getByText('Used in the reply')).toBeVisible()
  await reply.fill('Hello. 1. Check the monitor cable [1]. 2. Press the power button [1].')
  await button(admin.page, 'Approve and send').click()
  await expect(admin.page.getByText('The reply was sent to the employee')).toBeVisible()
  await expect(admin.page.getByText('Resolved', { exact: true }).first()).toBeVisible()
  await admin.close()

  await page.reload()
  const answer = page.getByText('Answer from the support team')
  await expect(answer).toBeVisible()
  await expect(page.getByText('1. Check the monitor cable [1]. 2. Press the power button [1].')).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Download monitor-steps.txt' }).click()
  expect((await download).suggestedFilename()).toBe('monitor-steps.txt')

  // Acceptance 8: "No" reopens the complaint.
  await button(page, 'No, it is not fixed').click()
  await page.getByLabel('What is still wrong?').fill('Still black after both steps')
  await button(page, 'Reopen the complaint').click()
  await expect(page.getByText('The complaint has been reopened.')).toBeVisible()
})

test('an unknown problem gets no invented answer, and the admin is told to handle it', async ({
  page,
  browser,
}) => {
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Hardware', 'The coffee machine on floor 3 is leaking')
  const admin = await asUser(browser, 'hwadmin')
  await admin.page.goto(`/complaints/${id}`)
  const panel = admin.page.getByRole('region', { name: 'AI draft reply' })
  await expect(panel.getByText('No approved solution is close enough')).toBeVisible({ timeout: 15_000 })
  await expect(panel.getByText('nothing was invented')).toBeVisible()
  await expect(button(admin.page, 'Approve and send')).toHaveCount(0)
  await admin.close()
  await page.reload()
  await expect(page.getByText('Answer from the support team')).toHaveCount(0)
})

test('a rejected draft never reaches the employee, and a new one can be asked for', async ({
  page,
  browser,
}) => {
  await publish(browser, 'swadmin', 'software', 'Account locked', 'Wait 15 minutes, then sign in with the right password.')
  await signIn(page, 'spicuser')
  const id = await raise(page, 'Paradigm', 'My login is locked')
  const admin = await asUser(browser, 'swadmin')
  await admin.page.goto(`/complaints/${id}`)
  await expect(admin.page.getByLabel('Reply to the employee')).toBeVisible({ timeout: 15_000 })
  await button(admin.page, 'Reject…').click()
  await admin.page.getByLabel('Why is this draft wrong?').fill('Wrong system, this is Paradigm')
  await button(admin.page, 'Reject the draft').click()
  await expect(admin.page.getByText('The draft was rejected. The employee did not see it.')).toBeVisible()
  await expect(admin.page.getByText('Wrong system, this is Paradigm')).toBeVisible()
  await button(admin.page, 'Write a new draft').click()
  await expect(admin.page.getByLabel('Reply to the employee')).toBeVisible({ timeout: 15_000 })
  await admin.close()
  await page.reload()
  await expect(page.getByText('Answer from the support team')).toHaveCount(0)
})

test('staff ask the assistant: it cites approved solutions and does not guess', async ({ page, browser }) => {
  const id = await publish(browser, 'swadmin', 'software', 'VPN does not connect', 'Restart the VPN client.')
  await signIn(page, 'swadmin')
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Search' }).click()
  await expect(page.getByRole('heading', { name: 'Ask the assistant' })).toBeVisible()
  await page.getByLabel('Your question').fill('my vpn will not connect from home')
  await button(page, 'Ask').click()
  const log = page.getByRole('log', { name: 'Conversation' })
  await expect(log.getByText('[1]').first()).toBeVisible({ timeout: 15_000 })
  await log.getByRole('link', { name: 'VPN does not connect' }).click()
  await expect(page).toHaveURL(new RegExp(`/solutions/${id}$`))

  await page.goBack()
  await page.getByLabel('Your question').fill('how do I book a meeting room?')
  await page.getByLabel('Your question').press('Enter')
  await expect(page.getByText('I found no approved solution for this, so I will not guess.')).toBeVisible()
})

test('employees find approved solutions themselves, word for word, and can still raise an issue', async ({
  page,
  browser,
}) => {
  await publish(browser, 'swadmin', 'software', 'Outlook does not send email',
    'Check the mailbox is not full. Then restart Outlook.', { name: 'outlook.txt', text: 'Outlook guide' })
  await signIn(page, 'spicuser')
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Search' }).click()
  await expect(page.getByRole('heading', { name: 'Search for a solution' })).toBeVisible()
  await page.getByLabel('Describe your problem').fill('my emails are not going out')
  await button(page, 'Search').click()
  const results = page.getByRole('list', { name: 'Approved solutions' })
  await results.getByText('Outlook does not send email').click()
  await expect(results.getByText('Check the mailbox is not full. Then restart Outlook.')).toBeVisible()
  await expect(results.getByRole('link', { name: 'outlook.txt' })).toBeVisible()

  // Not fixed: the issue form starts with the same words.
  await page.getByRole('link', { name: 'Raise an issue' }).click()
  await expect(page.getByLabel('Describe the problem')).toHaveValue('my emails are not going out')
  // Suggestions while typing (optional feature, on in the pilot).
  const hints = page.getByRole('region', { name: 'Suggested solutions' })
  await expect(hints.getByText('Outlook does not send email')).toBeVisible({ timeout: 10_000 })
  await page.getByLabel('Describe the problem').fill('the coffee machine is leaking again')
  await expect(hints).toHaveCount(0, { timeout: 10_000 })
})

test('solution search finds the same meaning in other words', async ({ page, browser }) => {
  await publish(browser, 'hwadmin', 'hardware', 'Toner is empty', 'Replace the printer toner cartridge.')
  await signIn(page, 'hwadmin')
  await page.goto('/solutions')
  await page.getByLabel('Words to find').fill('printing comes out faint')
  await button(page, 'Search').click()
  const results = page.getByRole('list', { name: 'Search results' })
  await expect(results.getByRole('link', { name: 'Toner is empty' })).toBeVisible()
  await expect(results.getByText('meaning match 100%').first()).toBeVisible()
})
