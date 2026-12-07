// Day 7: solutions and knowledge, approval by someone else, retire, contacts, About, Docs.
import { expect, test, type Browser, type Page } from '@playwright/test'

const PASSWORD = 'E2e-password-123' // matches backend/scripts/e2e_server.py
const HEADER = { 'X-Requested-With': 'smartdesk' }

let counter = 0
// One word nobody else uses, so a search finds only this test's solution.
const token = () => `zq${Date.now().toString(36)}${++counter}`
const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })

async function signIn(page: Page, username: string) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

async function otherUser(browser: Browser, username: string) {
  const context = await browser.newContext()
  const page = await context.newPage()
  await signIn(page, username)
  return { page, close: () => context.close() }
}

async function writeSolution(page: Page, title: string, body: string) {
  await page.goto('/solutions/new')
  await page.getByLabel('Title', { exact: true }).fill(title)
  await page.getByLabel('Solution steps').fill(body)
  await button(page, 'Save as draft').click()
  await expect(page).toHaveURL(/\/solutions\/\d+$/)
  return Number(page.url().split('/').pop())
}

test('a solution is written, approved by someone else, found by search, then retired', async ({
  page,
  browser,
}) => {
  const word = token()
  await signIn(page, 'hwadmin')
  const id = await writeSolution(page, `Printer jam ${word}`, `Open tray 2 and remove the sheet ${word}`)
  await expect(page.getByRole('heading', { name: 'Version 1' })).toBeVisible()

  // A document is attached to the draft.
  await page
    .locator('input[type=file]')
    .setInputFiles({ name: 'steps.txt', mimeType: 'text/plain', buffer: Buffer.from('step list') })
  await expect(page.getByRole('link', { name: 'steps.txt' })).toBeVisible()

  // Sending it for approval freezes it. The author cannot approve.
  await button(page, 'Send for approval').click()
  await expect(page.getByText('Sent for approval.')).toBeVisible()
  await expect(page.getByText('Waiting for an approver.')).toBeVisible()
  await expect(button(page, 'Save draft')).toHaveCount(0)
  await expect(button(page, 'Approve…')).toHaveCount(0)

  // Nothing is searchable yet.
  await page.goto('/solutions')
  await page.getByLabel('Words to find').fill(word)
  await button(page, 'Search').click()
  await expect(page.getByText('No approved solution matches')).toBeVisible()

  // The approver finds it in Approvals, and a wrong password does not approve it.
  const approver = await otherUser(browser, 'approver')
  await approver.page.getByRole('link', { name: 'Approvals' }).click()
  await approver.page.getByRole('link', { name: `Printer jam ${word}` }).click()
  await expect(approver.page).toHaveURL(new RegExp(`/solutions/${id}$`))
  await button(approver.page, 'Approve…').click()
  await approver.page.getByLabel('Type your password to approve').fill('Wrong-password-9')
  await button(approver.page, 'Approve this version').click()
  await expect(approver.page.getByText('That password is not correct.')).toBeVisible()
  await expect(approver.page.getByLabel('Type your password to approve')).toHaveValue('')
  await approver.page.getByLabel('Type your password to approve').fill(PASSWORD)
  await button(approver.page, 'Approve this version').click()
  await expect(approver.page.getByText('Approved. This version is now live and searchable.')).toBeVisible()
  await expect(approver.page.getByText('Approved (live)')).toBeVisible()
  await approver.close()

  // Now it is found, with the document, by the author's team.
  await page.getByLabel('Words to find').fill(`tray ${word}`)
  await button(page, 'Search').click()
  await expect(page.getByRole('link', { name: `Printer jam ${word}` })).toBeVisible()
  await page.goto(`/solutions/${id}`)
  await expect(page.getByRole('link', { name: 'Download steps.txt' })).toBeVisible()

  // Retiring asks for a reason and the password; afterwards it is no longer found.
  await button(page, 'Retire this solution…').click()
  await expect(button(page, 'Retire')).toBeDisabled()
  await page.getByLabel('Why is it being retired?').fill('Printers were replaced')
  await page.getByLabel('Type your password to retire').fill(PASSWORD)
  await button(page, 'Retire').click()
  await expect(page.getByText('Retired. It no longer appears in search.')).toBeVisible()
  await expect(page.getByText('Retired (not searchable)')).toBeVisible()
  await page.goto('/solutions')
  await page.getByLabel('Words to find').fill(word)
  await button(page, 'Search').click()
  await expect(page.getByText('No approved solution matches')).toBeVisible()

  // Restoring starts a new draft that must be approved again.
  await page.goto(`/solutions/${id}`)
  await button(page, 'Restore with a new version').click()
  await expect(page.getByRole('heading', { name: 'Version 2' })).toBeVisible()
  await expect(page.getByText('Retired (not searchable)')).toBeVisible()
})

test('the approver is told live, and sends a version back with a reason', async ({
  page,
  browser,
}) => {
  const word = token()
  await signIn(page, 'approver')
  await page.goto('/approvals')
  await expect(page.getByRole('heading', { name: 'Approvals' })).toBeVisible()

  const writer = await otherUser(browser, 'swadmin')
  const id = await writeSolution(writer.page, `Outlook licence ${word}`, `Reinstall the licence file ${word}`)
  await button(writer.page, 'Send for approval').click()
  await expect(writer.page.getByText('Waiting for an approver.')).toBeVisible()

  await expect(page.getByTestId('live-toast').filter({ hasText: `Outlook licence ${word}` })).toBeVisible()
  await page.goto(`/solutions/${id}`)
  await button(page, 'Send back…').click()
  await expect(button(page, 'Send back')).toBeDisabled() // a reason is needed
  await page.getByLabel('What must the author change?').fill('Step 2 is missing')
  await button(page, 'Send back').click()
  await expect(page.getByText('Sent back to the author with your reason.')).toBeVisible()

  // The author reads the reason and can start again from the same words.
  await writer.page.goto(`/solutions/${id}`)
  // The reason is on the page (and may also be in the live pop-up, so be exact).
  await expect(writer.page.getByText('Reason: Step 2 is missing')).toBeVisible()
  await button(writer.page, 'Start a new version').click()
  await expect(writer.page.getByRole('heading', { name: 'Version 2' })).toBeVisible()
  await writer.close()
})

test('drafts are private, teams are separate, employees and approvers cannot write', async ({
  page,
  browser,
}) => {
  const word = token()
  await signIn(page, 'hwadmin')
  const id = await writeSolution(page, `Private draft ${word}`, `Only mine ${word}`)

  const software = await otherUser(browser, 'swadmin')
  expect((await software.page.request.get(`/api/v1/solutions/${id}`)).status()).toBe(404)
  await software.page.goto(`/solutions/${id}`)
  await expect(software.page.getByRole('heading', { name: 'Solution not found' })).toBeVisible()
  await software.close()

  const approver = await otherUser(browser, 'approver')
  expect((await approver.page.request.get(`/api/v1/solutions/${id}`)).status()).toBe(404)
  await approver.page.goto('/solutions')
  await expect(approver.page.getByRole('link', { name: 'New solution' })).toHaveCount(0)
  await approver.page.goto('/solutions/new')
  await expect(approver.page.getByRole('heading', { name: 'No access' })).toBeVisible()
  const attempt = await approver.page.request.post('/api/v1/solutions', {
    headers: HEADER,
    data: { title: 'x', team: 'hardware', body: 'y' },
  })
  expect(attempt.status()).toBe(403)
  await approver.close()

  const employee = await otherUser(browser, 'spicuser')
  await employee.page.goto('/solutions')
  await expect(employee.page.getByRole('heading', { name: 'No access' })).toBeVisible()
  await expect(employee.page.getByRole('link', { name: 'Solutions' })).toHaveCount(0)
  expect((await employee.page.request.get('/api/v1/search?q=printer')).status()).toBe(403)
  await employee.close()

  // The super admin may look at the draft.
  const boss = await otherUser(browser, 'superadmin')
  expect((await boss.page.request.get(`/api/v1/solutions/${id}`)).status()).toBe(200)
  await boss.close()
})

test('a document of the wrong kind is refused with a clear message', async ({ page }) => {
  await signIn(page, 'hwadmin')
  await writeSolution(page, `Docs check ${token()}`, 'Some steps')
  await page
    .locator('input[type=file]')
    .setInputFiles({ name: 'photo.png', mimeType: 'image/png', buffer: Buffer.from('x') })
  await expect(page.getByText('Use PDF, DOCX, PPTX or TXT.')).toBeVisible()
})

test('the super admin edits Contact Us; everyone else only reads it', async ({ page, browser }) => {
  const name = `Test Person ${token()}`
  await signIn(page, 'superadmin')
  await page.getByRole('link', { name: 'Contact Us' }).click()
  await expect(page.getByRole('heading', { name: 'Contact us' })).toBeVisible()
  await expect(page.getByText('Test Hardware Admin')).toBeVisible() // from the demo data

  await page.getByLabel('Name', { exact: true }).fill(name)
  await page.getByLabel('Position').fill('Network support')
  await page.getByLabel('Email').fill('person@example.invalid')
  await button(page, 'Add contact').click()
  await expect(page.getByText('Contact added.')).toBeVisible()
  await expect(page.getByText(name)).toBeVisible()

  await page.getByRole('button', { name: `Edit ${name}` }).click()
  // The edit form is inside the list; the add form below it has the same labels.
  await page.getByRole('list').getByLabel('Position').fill('Network lead')
  await button(page, 'Save contact').click()
  await expect(page.getByText('Contact saved.')).toBeVisible()
  await expect(page.getByText('Network lead')).toBeVisible()

  const employee = await otherUser(browser, 'spicuser')
  await employee.page.goto('/contact')
  await expect(employee.page.getByText(name)).toBeVisible()
  await expect(employee.page.getByRole('heading', { name: 'Add a contact' })).toHaveCount(0)
  await expect(employee.page.getByRole('button', { name: `Remove ${name}` })).toHaveCount(0)
  const refused = await employee.page.request.delete('/api/v1/contacts/1', { headers: HEADER })
  expect(refused.status()).toBe(403)
  await employee.close()

  // Removing needs a second press.
  await page.getByRole('button', { name: `Remove ${name}` }).click()
  await page.getByRole('button', { name: `Confirm removing ${name}` }).click()
  await expect(page.getByText('Contact removed.')).toBeVisible()
  await expect(page.getByText(name)).toHaveCount(0)
})

test('About and Docs show only what fits the role', async ({ page, browser }) => {
  await signIn(page, 'spicuser')
  await page.getByRole('link', { name: 'About' }).click()
  await expect(page.getByRole('heading', { name: 'About SmartDesk AI' })).toBeVisible()
  await page.getByRole('link', { name: 'Docs' }).click()
  await expect(page.getByRole('heading', { name: 'Raise a complaint' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Write a solution' })).toHaveCount(0)
  await page.getByLabel('Search the help pages').fill('reopen')
  await expect(page.getByRole('heading', { name: 'Follow a complaint and confirm it is fixed' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Raise a complaint' })).toHaveCount(0)
  await page.getByLabel('Search the help pages').fill('zzzz-nothing')
  await expect(page.getByText('No help page matches')).toBeVisible()

  const staff = await otherUser(browser, 'hwadmin')
  await staff.page.goto('/docs')
  await expect(staff.page.getByRole('heading', { name: 'Write a solution' })).toBeVisible()
  await expect(staff.page.getByRole('heading', { name: 'Raise a complaint' })).toHaveCount(0)
  await staff.close()
})
