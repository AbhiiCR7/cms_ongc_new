import { expect, test, type Page } from '@playwright/test'

const PASSWORD = 'E2e-password-123' // matches backend/scripts/e2e_server.py

async function signIn(page: Page, username: string, password = PASSWORD) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

async function signOut(page: Page) {
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible()
}

const roles = [
  ['superadmin', '/users', 'Users'],
  ['hwadmin', '/queue', 'Complaint queue'],
  ['swadmin', '/queue', 'Complaint queue'],
  ['approver', '/approvals', 'Approvals'],
  ['spicuser', '/home', 'Hello, Test SPIC User'],
  ['gguser', '/home', 'Hello, Test G&G User'],
] as const

for (const [username, path, heading] of roles) {
  test(`${username} lands on the right home page`, async ({ page }) => {
    await signIn(page, username)
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
    await expect(page).toHaveURL(new RegExp(`${path}$`))
    await signOut(page)
  })
}

test('signed-out visitors are sent to the login page', async ({ page }) => {
  for (const path of ['/', '/users', '/queue', '/profile']) {
    await page.goto(path)
    await expect(page).toHaveURL(/\/login$/)
  }
})

test('wrong password shows a message and stays on login', async ({ page }) => {
  await signIn(page, 'nobody', 'wrong-password')
  await expect(page.getByRole('alert')).toHaveText('Wrong username or password.')
  await expect(page.getByLabel('Password')).toHaveValue('')
})

test('login works with the keyboard only', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByLabel('Username')).toBeFocused()
  await page.keyboard.type('spicuser')
  await page.keyboard.press('Tab')
  await page.keyboard.type(PASSWORD)
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/home$/)
})

test('an employee gets no access to user management', async ({ page }) => {
  await signIn(page, 'spicuser')
  await expect(page).toHaveURL(/\/home$/)
  await expect(page.getByRole('link', { name: 'Users' })).toHaveCount(0)
  await page.goto('/users')
  await expect(page.getByRole('heading', { name: 'No access' })).toBeVisible()
  // The server refuses too, which is what actually protects the data.
  expect((await page.request.get('/api/v1/users')).status()).toBe(403)
})

test('sign-in survives a reload and ends after sign out', async ({ page }) => {
  await signIn(page, 'approver')
  await expect(page).toHaveURL(/\/approvals$/)
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Approvals' })).toBeVisible()
  await signOut(page)
  await page.goto('/approvals')
  await expect(page).toHaveURL(/\/login$/)
})

test('an expired session returns the user to login', async ({ page, context }) => {
  await signIn(page, 'superadmin')
  await expect(page.getByRole('cell', { name: 'superadmin', exact: true })).toBeVisible()
  await context.clearCookies()
  await page.getByRole('button', { name: 'Add user' }).click()
  await page.getByLabel('Username').fill('aa.expired')
  await page.getByLabel('Full name').fill('Expired Session')
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page).toHaveURL(/\/login$/)
})

test('super admin creates, edits and deactivates a user', async ({ page }) => {
  await signIn(page, 'superadmin')
  await page.getByRole('button', { name: 'Add user' }).click()
  await page.getByLabel('Username').fill('aa.newperson')
  await page.getByLabel('Full name').fill('New Person')
  await page.getByLabel('Department').fill('SPIC')
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('status')).toHaveText('Created user aa.newperson.')

  // The same username again is refused with a clear message.
  await page.getByRole('button', { name: 'Add user' }).click()
  await page.getByLabel('Username').fill('aa.newperson')
  await page.getByLabel('Full name').fill('Someone Else')
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('alert')).toHaveText('That username already exists.')
  await page.getByRole('button', { name: 'Cancel' }).click()

  await page.getByRole('button', { name: 'Edit aa.newperson' }).click()
  await page.getByLabel('Full name').fill('Renamed Person')
  await page.getByLabel('Account is active').uncheck()
  await page.getByRole('button', { name: 'Save' }).click()
  const row = page.getByRole('row').filter({ hasText: 'aa.newperson' })
  await expect(row).toContainText('Renamed Person')
  await expect(row).toContainText('Inactive')

  await signOut(page)
  await signIn(page, 'aa.newperson')
  await expect(page.getByRole('alert')).toHaveText('Wrong username or password.')
})

test('invalid input is explained next to the field', async ({ page }) => {
  await signIn(page, 'superadmin')
  await page.getByRole('button', { name: 'Add user' }).click()
  await page.getByLabel('Username').fill('has space')
  await page.getByLabel('Full name').fill('Bad Name')
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByLabel('Username')).toHaveAttribute('aria-invalid', 'true')
})

test('super admin cannot change their own role or deactivate themselves', async ({ page }) => {
  await signIn(page, 'superadmin')
  await page.getByRole('button', { name: 'Edit superadmin' }).click()
  await expect(page.getByLabel('Role')).toBeDisabled()
  await expect(page.getByLabel('Account is active')).toBeDisabled()
  await page.getByLabel('Department').fill('IT Support')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('status')).toHaveText('Saved changes to superadmin.')
})

test('a server problem shows an error with a retry button', async ({ page }) => {
  let broken = true
  await page.route('**/api/v1/users?*', (route) =>
    broken ? route.fulfill({ status: 500, body: 'oops' }) : route.continue(),
  )
  await signIn(page, 'superadmin')
  await expect(page.getByRole('alert')).toContainText('not responding correctly')
  broken = false
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('cell', { name: 'hwadmin', exact: true })).toBeVisible()
})

test('dark mode is remembered', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto('/login')
  await page.getByRole('button', { name: 'Switch to dark mode' }).click()
  await expect(page.locator('html')).toHaveClass(/dark/)
  await page.reload()
  await expect(page.locator('html')).toHaveClass(/dark/)
})

test('menu works on a small screen', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 })
  await signIn(page, 'spicuser')
  const profile = page.getByRole('link', { name: 'Profile' })
  await expect(profile).toBeHidden()
  await page.getByRole('button', { name: 'Menu' }).click()
  await profile.click()
  await expect(page.getByRole('heading', { name: 'Profile' })).toBeVisible()
  await expect(profile).toBeHidden()
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  )
  expect(overflow).toBeLessThanOrEqual(0)
})

test('nothing is loaded from outside this computer', async ({ page }) => {
  const outside: string[] = []
  page.on('request', (request) => {
    const url = new URL(request.url())
    if (!['127.0.0.1', 'localhost', process.env.E2E_HOST].includes(url.hostname) && url.protocol !== 'data:') {
      outside.push(request.url())
    }
  })
  await signIn(page, 'superadmin')
  await expect(page.getByRole('cell', { name: 'hwadmin', exact: true })).toBeVisible()
  expect(outside).toEqual([])
})

test('the user list is split into pages', async ({ page }) => {
  await signIn(page, 'superadmin')
  await expect(page).toHaveURL(/\/users$/)
  for (let n = 0; n < 8; n++) {
    const response = await page.request.post('/api/v1/users', {
      headers: { 'X-Requested-With': 'smartdesk' },
      data: { username: `zz.page${n}`, full_name: 'Page Test', password: PASSWORD, role: 'employee' },
    })
    expect(response.status()).toBe(201)
  }
  await page.reload()
  await expect(page.getByText(/Page 1 of 2/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Previous' })).toBeDisabled()
  await page.getByRole('button', { name: 'Next' }).click()
  await expect(page.getByText(/Page 2 of 2/)).toBeVisible()
  await expect(page.getByRole('cell', { name: 'zz.page7', exact: true })).toBeVisible()
})

test('the loading screen already uses dark mode after a reload', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto('/login')
  await page.getByRole('button', { name: 'Switch to dark mode' }).click()
  // Hold back the "who am I" answer so the loading screen stays visible.
  await page.route('**/api/v1/auth/me', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1000))
    await route.continue()
  })
  await page.reload()
  await expect(page.getByText('Starting SmartDesk…')).toBeVisible()
  await expect(page.locator('html')).toHaveClass(/dark/)
})
