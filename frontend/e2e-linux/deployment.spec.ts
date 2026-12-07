// Checks that only make sense on the real deployment (Nginx, HTTPS, offline).
import { expect, test } from '@playwright/test'

const PASSWORD = 'E2e-password-123'
const base = new URL(process.env.E2E_BASE_URL ?? 'https://localhost:8443')
const httpURL = `http://${base.hostname}:${process.env.E2E_HTTP_PORT ?? '8080'}`

test('plain HTTP is redirected to HTTPS', async ({ request }) => {
  const response = await request.get(`${httpURL}/login`, { maxRedirects: 0 })
  expect(response.status()).toBe(301)
  // Exactly the HTTPS address, including a non-standard port such as 8443.
  const port = base.port || '443'
  expect(response.headers()['location']).toBe(`https://${base.hostname}:${port}/login`)
})

test('pages and API answers carry the security headers', async ({ request }) => {
  for (const path of ['/', '/login', '/api/v1/health']) {
    const headers = (await request.get(path)).headers()
    expect(headers['strict-transport-security'], path).toContain('max-age=')
    expect(headers['x-content-type-options'], path).toBe('nosniff')
    expect(headers['x-frame-options'], path).toBe('DENY')
    expect(headers['server'], path).toBe('nginx') // no version number
  }
  const page = (await request.get('/login')).headers()
  expect(page['content-security-policy']).toContain("default-src 'self'")
  expect(page['content-security-policy']).toContain("frame-ancestors 'none'")
})

test('the session cookie is Secure, HttpOnly and SameSite=Strict over HTTPS', async ({
  page,
  context,
}) => {
  await page.goto('/login')
  await page.getByLabel('Username').fill('spicuser')
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
  const cookie = (await context.cookies()).find((c) => c.name === 'smartdesk_session')
  expect(cookie?.secure).toBe(true)
  expect(cookie?.httpOnly).toBe(true)
  expect(cookie?.sameSite).toBe('Strict')
})

test('nothing is loaded from outside the server (works offline)', async ({ page }) => {
  const outside: string[] = []
  page.on('request', (r) => {
    const url = new URL(r.url())
    if (url.host !== base.host && !url.protocol.startsWith('data') && !url.protocol.startsWith('blob')) {
      outside.push(r.url())
    }
  })
  await page.goto('/login')
  await page.getByLabel('Username').fill('hwadmin')
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Complaint queue' })).toBeVisible()
  await page.getByRole('button', { name: /dark|light|theme/i }).first().click()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Complaint queue' })).toBeVisible()
  expect(outside).toEqual([])
})

test('a deep link to a screen works after a reload (served by Nginx)', async ({ page }) => {
  await page.goto('/queue')
  await expect(page).toHaveURL(/\/login/)
  const missing = await page.request.get('/assets/does-not-exist.js')
  expect(missing.status()).toBe(404)
})
