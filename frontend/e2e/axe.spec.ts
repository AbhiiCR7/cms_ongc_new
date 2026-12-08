// Day 9: the axe accessibility checker (WCAG 2.1 A and AA rules) on every main screen,
// in light and dark mode. It adds about 90 rules to our own checks in accessibility.spec.ts
// (ARIA use, landmarks, list structure, duplicate ids, focusable hidden items, ...).
// It runs from node_modules, so it works offline. It cannot judge everything: a real
// screen reader test is still in docs/MANUAL_TESTS.md.
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

const PASSWORD = 'E2e-password-123'
const RULES = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']

async function signIn(page: Page, username: string) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

async function axe(page: Page, where: string): Promise<string[]> {
  const result = await new AxeBuilder({ page }).withTags(RULES).analyze()
  return result.violations.flatMap((v) =>
    v.nodes.map((n) => `${where}: ${v.id} (${v.impact}) ${n.target.join(' ')} - ${v.help}`),
  )
}

const PAGES: [string, string[]][] = [
  ['spicuser', ['/home', '/new', '/profile', '/contact', '/about', '/docs', '/assistant']],
  ['swadmin', ['/queue', '/report', '/solutions', '/solutions/new', '/assistant']],
  ['superadmin', ['/users', '/queue', '/contact']],
  ['approver', ['/approvals', '/solutions']],
]

for (const theme of ['light', 'dark'] as const) {
  test(`axe finds no WCAG 2.1 AA problems on the main screens (${theme} mode)`, async ({ page }) => {
    test.setTimeout(120_000)
    await page.emulateMedia({ colorScheme: theme })
    await page.addInitScript((t) => localStorage.setItem('theme', t), theme)
    await page.goto('/login')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    const found = await axe(page, '/login')
    for (const [user, paths] of PAGES) {
      await signIn(page, user)
      for (const path of paths) {
        await page.goto(path)
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await page.waitForLoadState('networkidle')
        found.push(...(await axe(page, `${user} ${path}`)))
      }
      if (user === 'spicuser' || user === 'swadmin') {
        await page.goto(user === 'spicuser' ? '/home' : '/queue')
        const first = page.getByRole('link', { name: /^Open complaint/ }).first()
        if (await first.count()) {
          await first.click()
          await expect(page.getByRole('heading', { name: 'History' })).toBeVisible()
          await page.waitForLoadState('networkidle')
          found.push(...(await axe(page, `${user} complaint`)))
        }
      }
      await page.getByRole('button', { name: 'Sign out' }).click()
      await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible()
    }
    expect(found, found.join('\n')).toEqual([])
  })
}

test('axe really reports problems (self-test)', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await page.evaluate(() => {
    const box = document.createElement('div')
    box.innerHTML = `<img src="data:image/gif;base64,R0lGODlhAQABAAAAACw="><div id="twin"></div><div id="twin"></div>
      <button></button><p style="color:#cccccc;background:#ffffff">Pale text</p>`
    document.body.appendChild(box)
  })
  const ids = (await axe(page, 'self-test')).join('\n')
  expect(ids).toContain('image-alt')
  expect(ids).toContain('button-name')
  expect(ids).toContain('color-contrast')
})
