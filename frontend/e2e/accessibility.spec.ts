// Accessibility checks written for this project: labels, names, headings, language,
// text contrast (light and dark) and keyboard use, plus (Day 9) the axe checker.
// They do NOT replace a test with a real screen reader (Narrator or NVDA on Windows).
import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

const PASSWORD = 'E2e-password-123'

async function signIn(page: Page, username: string) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

interface Problem {
  rule: string
  where: string
}

// Our own checks plus the axe checker (Day 9, WCAG 2.1 A and AA rules).
async function audit(page: Page): Promise<Problem[]> {
  const ours = await ownChecks(page)
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze()
  const axe = result.violations.flatMap((v) =>
    v.nodes.map((n) => ({ rule: `axe ${v.id}: ${v.help}`, where: n.target.join(' ') })),
  )
  return [...ours, ...axe]
}

// Runs inside the page and lists every problem found.
async function ownChecks(page: Page): Promise<Problem[]> {
  return page.evaluate(() => {
    const problems: { rule: string; where: string }[] = []
    const describe = (el: Element) =>
      `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''} "${(el.textContent ?? '').trim().slice(0, 40)}"`
    const visible = (el: Element) => {
      const style = getComputedStyle(el)
      const box = (el as HTMLElement).getBoundingClientRect()
      return style.visibility !== 'hidden' && style.display !== 'none' && box.width > 0 && box.height > 0
    }

    if (!document.documentElement.lang) problems.push({ rule: 'page language', where: 'html' })
    if (!document.title.trim()) problems.push({ rule: 'page title', where: 'title' })
    const h1 = [...document.querySelectorAll('h1')].filter(visible)
    if (h1.length !== 1) problems.push({ rule: `one h1 (found ${h1.length})`, where: location.pathname })

    // Headings must not skip a level (h1 -> h3).
    let last = 0
    for (const h of [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(visible)) {
      const level = Number(h.tagName[1])
      if (last && level > last + 1) problems.push({ rule: 'heading level skipped', where: describe(h) })
      last = level
    }

    const nameOf = (el: Element) => {
      const labelledBy = el.getAttribute('aria-labelledby')
      if (labelledBy) return labelledBy.split(' ').map((id) => document.getElementById(id)?.textContent ?? '').join(' ').trim()
      return (
        el.getAttribute('aria-label') ??
        (el.id ? document.querySelector(`label[for="${el.id}"]`)?.textContent : null) ??
        el.closest('label')?.textContent ??
        el.getAttribute('title') ??
        ''
      ).trim()
    }
    for (const field of document.querySelectorAll('input:not([type=hidden]), select, textarea')) {
      if (!nameOf(field)) problems.push({ rule: 'form field without label', where: describe(field) })
    }
    for (const control of document.querySelectorAll('button, a[href]')) {
      if (!visible(control)) continue
      const text = (control.textContent ?? '').trim() || control.getAttribute('aria-label') || control.getAttribute('title')
      if (!text) problems.push({ rule: 'button/link without name', where: describe(control) })
    }
    for (const img of document.querySelectorAll('img')) {
      if (!img.hasAttribute('alt')) problems.push({ rule: 'image without alt', where: img.src })
    }

    // Contrast (WCAG 2.1 AA): 4.5:1 for normal text, 3:1 for large text.
    const parse = (c: string) => {
      const m = c.match(/rgba?\(([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+)(?:[ ,/]+([\d.]+))?/)
      return m ? [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])] : null
    }
    const luminance = ([r, g, b]: number[]) => {
      const f = (v: number) => {
        v /= 255
        return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4
      }
      return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
    }
    const background = (el: Element | null): number[] => {
      for (let node = el; node; node = node.parentElement) {
        const c = parse(getComputedStyle(node).backgroundColor)
        if (c && c[3] > 0.5) return c
      }
      return [255, 255, 255, 1]
    }
    const seen = new Set<string>()
    for (const el of document.querySelectorAll('body *')) {
      const ownText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim())
      if (!ownText || !visible(el)) continue
      if ((el as HTMLButtonElement).disabled || el.closest('[disabled], [aria-disabled=true]')) continue
      const style = getComputedStyle(el)
      const fg = parse(style.color)
      if (!fg) continue
      const bg = background(el)
      const [a, b] = [luminance(fg), luminance(bg)].sort((x, y) => y - x)
      const ratio = (a + 0.05) / (b + 0.05)
      const size = parseFloat(style.fontSize)
      const large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700)
      const needed = large ? 3 : 4.5
      const key = `${style.color}|${bg.join(',')}`
      if (ratio < needed && !seen.has(key)) {
        seen.add(key)
        problems.push({ rule: `contrast ${ratio.toFixed(2)} < ${needed}`, where: describe(el) })
      }
    }
    return problems
  })
}

const PAGES: [string, string[]][] = [
  ['spicuser', ['/home', '/new', '/profile', '/contact', '/about', '/docs', '/assistant']],
  ['swadmin', ['/queue', '/report', '/solutions', '/solutions/new', '/docs', '/assistant']],
  ['superadmin', ['/users', '/queue', '/contact']],
  ['approver', ['/approvals', '/solutions', '/docs']],
]

for (const theme of ['light', 'dark'] as const) {
  test(`every main screen passes the checks (${theme} mode)`, async ({ page }) => {
    test.setTimeout(120_000) // about 20 screens, each checked twice
    await page.emulateMedia({ colorScheme: theme })
    await page.addInitScript((t) => localStorage.setItem('theme', t), theme) // same key as src/lib/theme.ts
    await page.goto('/login')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    const found: Problem[] = (await audit(page)).map((p) => ({ ...p, where: `/login: ${p.where}` }))
    for (const [user, paths] of PAGES) {
      await signIn(page, user)
      for (const path of paths) {
        await page.goto(path)
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await page.waitForLoadState('networkidle')
        found.push(...(await audit(page)).map((p) => ({ ...p, where: `${path}: ${p.where}` })))
      }
      // A complaint page, with the staff panel for admins.
      if (user === 'spicuser' || user === 'swadmin') {
        await page.goto(user === 'spicuser' ? '/home' : '/queue')
        const first = page.getByRole('link', { name: /^Open complaint/ }).first()
        if (await first.count()) {
          await first.click()
          await expect(page.getByRole('heading', { name: 'History' })).toBeVisible()
          await page.waitForLoadState('networkidle')
          found.push(...(await audit(page)).map((p) => ({ ...p, where: `complaint: ${p.where}` })))
        }
      }
      await page.getByRole('button', { name: 'Sign out' }).click()
      await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible()
    }
    expect(found, JSON.stringify(found, null, 1)).toEqual([])
  })
}

test('the whole sign-in and raise-an-issue flow works with the keyboard only', async ({ page }) => {
  await page.goto('/login')
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Username')).toBeFocused()
  await page.keyboard.type('spicuser')
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Password')).toBeFocused()
  await page.keyboard.type(PASSWORD)
  await page.keyboard.press('Enter')
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()

  // The first Tab reaches "Skip to content", which jumps over the menu.
  await page.keyboard.press('Tab')
  const skip = page.getByRole('link', { name: 'Skip to content' })
  await expect(skip).toBeFocused()
  const outline = await skip.evaluate((el) => {
    const s = getComputedStyle(el)
    return s.outlineStyle !== 'none' || s.boxShadow !== 'none'
  })
  expect(outline, 'focused element must show a visible focus ring').toBe(true)

  await page.goto('/new')
  await page.getByLabel('Issue type').focus()
  await page.keyboard.press('ArrowDown') // choose the first real type
  await page.keyboard.press('Tab')
  await expect(page.getByLabel('Describe the problem')).toBeFocused()
  await page.keyboard.type('Keyboard only: monitor flickers')
  // Tab on to the submit button and press Enter.
  for (let i = 0; i < 6; i++) {
    const name = await page.evaluate(() => document.activeElement?.textContent?.trim())
    if (name === 'Submit complaint') break
    await page.keyboard.press('Tab')
  }
  await expect(page.getByRole('button', { name: 'Submit complaint' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/complaints\/\d+$/)
})

test('the checks really catch problems (self-test)', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await page.evaluate(() => {
    const box = document.createElement('div')
    box.innerHTML = `
      <p style="color:#bbbbbb;background:#ffffff">Pale grey text</p>
      <input type="text" id="nolabel">
      <button style="width:24px;height:24px"></button>
      <img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=">
      <h4>Skipped heading levels</h4>`
    document.body.appendChild(box)
  })
  const rules = (await audit(page)).map((p) => p.rule)
  expect(rules.some((r) => r.startsWith('contrast'))).toBe(true)
  expect(rules).toContain('form field without label')
  expect(rules).toContain('button/link without name')
  expect(rules).toContain('image without alt')
  expect(rules).toContain('heading level skipped')
})

// The pieces that appear only after something happens: the open bell, the
// "Did this solve your problem?" panel (also with its reason box open).
for (const theme of ['light', 'dark'] as const) {
  test(`the open bell and the "Is it fixed?" panel pass the checks (${theme} mode)`, async ({
    page,
    browser,
  }) => {
    await page.emulateMedia({ colorScheme: theme })
    await page.addInitScript((t) => localStorage.setItem('theme', t), theme)
    await signIn(page, 'spicuser')
    await page.goto('/new')
    await page.getByLabel('Issue type').selectOption({ label: 'Omega' })
    await page.getByLabel('Describe the problem').fill(`Omega accessibility check ${theme}`)
    await page.getByRole('button', { name: 'Submit complaint' }).click()
    await expect(page).toHaveURL(/\/complaints\/\d+$/)
    const id = Number(page.url().split('/').pop())

    const other = await browser.newContext()
    const staff = await other.newPage()
    await signIn(staff, 'swadmin')
    const headers = { 'X-Requested-With': 'smartdesk' }
    const url = `/api/v1/complaints/${id}`
    for (const [status, remark] of [['ASSIGNED'], ['IN_PROGRESS'], ['RESOLVED', 'Fixed it']]) {
      let version = (await (await staff.request.get(url)).json()).version
      if (remark) {
        const saved = await staff.request.patch(url, { headers, data: { version, remark } })
        version = (await saved.json()).version
      }
      const moved = await staff.request.post(`${url}/status`, { headers, data: { version, status } })
      expect(moved.status()).toBe(200)
    }
    await other.close()

    const found: Problem[] = []
    await page.reload()
    await expect(page.getByText('Did this solve your problem?')).toBeVisible()
    await page.waitForLoadState('networkidle')
    found.push(...(await audit(page)).map((p) => ({ ...p, where: `feedback: ${p.where}` })))
    await page.getByRole('button', { name: 'No, it is not fixed' }).click()
    await expect(page.getByLabel('What is still wrong?')).toBeVisible()
    found.push(...(await audit(page)).map((p) => ({ ...p, where: `reason box: ${p.where}` })))

    await page.getByRole('button', { name: /^Notifications, \d+ unread$/ }).click()
    await expect(page.getByText('Mark all read')).toBeVisible()
    found.push(...(await audit(page)).map((p) => ({ ...p, where: `open bell: ${p.where}` })))
    expect(found, JSON.stringify(found, null, 1)).toEqual([])
  })
}

// Solution pages after something happens: the draft editor, the approver's two forms
// and the retire form.
for (const theme of ['light', 'dark'] as const) {
  test(`the solution editor, review and retire forms pass the checks (${theme} mode)`, async ({
    page,
    browser,
  }) => {
    await page.emulateMedia({ colorScheme: theme })
    await page.addInitScript((t) => localStorage.setItem('theme', t), theme)
    const headers = { 'X-Requested-With': 'smartdesk' }
    const tag = `${theme}${Date.now().toString(36)}`

    // The software admin writes three solutions through the API (fast).
    const other = await browser.newContext()
    await other.addInitScript((t) => localStorage.setItem('theme', t), theme)
    const writer = await other.newPage()
    await writer.emulateMedia({ colorScheme: theme })
    await signIn(writer, 'swadmin')
    async function create(title: string) {
      const made = await writer.request.post('/api/v1/solutions', {
        headers,
        data: { title: `${title} ${tag}`, team: 'software', body: 'Step one. Step two.' },
      })
      expect(made.status()).toBe(201)
      const body = await made.json()
      return { id: body.id as number, version: body.versions[0].id as number }
    }
    const draft = await create('Draft')
    const pending = await create('Pending')
    await writer.request.post(`/api/v1/versions/${pending.version}/submit`, { headers })
    const live = await create('Live')
    await writer.request.post(`/api/v1/versions/${live.version}/submit`, { headers })

    await signIn(page, 'approver')
    const approved = await page.request.post(`/api/v1/versions/${live.version}/approve`, {
      headers,
      data: { password: PASSWORD },
    })
    expect(approved.status()).toBe(200)

    const found: Problem[] = []
    const check = async (where: string) =>
      found.push(...(await audit(page)).map((p) => ({ ...p, where: `${where}: ${p.where}` })))

    // The approver's side.
    await page.goto(`/solutions/${pending.id}`)
    await expect(page.getByRole('heading', { name: 'Version 1' })).toBeVisible()
    await page.waitForLoadState('networkidle')
    await check('pending solution')
    await page.getByRole('button', { name: 'Approve…' }).click()
    await expect(page.getByLabel('Type your password to approve')).toBeVisible()
    await check('approve form')
    await page.getByRole('button', { name: 'Cancel' }).click()
    await page.getByRole('button', { name: 'Send back…' }).click()
    await expect(page.getByLabel('What must the author change?')).toBeVisible()
    await check('send-back form')

    // The writer's side.
    await writer.goto(`/solutions/${draft.id}`)
    await expect(writer.getByLabel('Solution steps')).toBeVisible()
    await writer.waitForLoadState('networkidle')
    found.push(...(await audit(writer)).map((p) => ({ ...p, where: `draft editor: ${p.where}` })))
    await writer.goto(`/solutions/${live.id}`)
    await writer.getByRole('button', { name: 'Retire this solution…' }).click()
    await expect(writer.getByLabel('Type your password to retire')).toBeVisible()
    found.push(...(await audit(writer)).map((p) => ({ ...p, where: `retire form: ${p.where}` })))
    await other.close()
    expect(found, JSON.stringify(found, null, 1)).toEqual([])
  })
}

test('a screen reader is told when the page changes', async ({ page }) => {
  await signIn(page, 'superadmin')
  const menu = page.getByRole('navigation', { name: 'Main' })
  const titles = new Set<string>()
  for (const name of ['Contact Us', 'About', 'Docs', 'Solutions']) {
    await menu.getByRole('link', { name }).click()
    const heading = page.getByRole('heading', { level: 1 })
    await expect(heading).toBeFocused()
    await expect(page).toHaveTitle(`${await heading.textContent()} – SmartDesk AI`)
    titles.add(await page.title())
  }
  expect(titles.size).toBe(4)

  // The first Tab on a freshly loaded page offers to jump past the menu.
  await page.reload()
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
})

// The AI screens with content (Day 8): a draft waiting for review, the employee's
// answer, the assistant's reply and self-help results.
for (const theme of ['light', 'dark'] as const) {
  test(`the AI draft, answer, assistant and self-help pass the checks (${theme} mode)`, async ({
    page,
    browser,
  }) => {
    await page.emulateMedia({ colorScheme: theme })
    await page.addInitScript((t) => localStorage.setItem('theme', t), theme)
    const headers = { 'X-Requested-With': 'smartdesk' }

    // A live software solution about Omega (a topic the fake AI understands).
    const other = await browser.newContext()
    const staff = await other.newPage()
    await staff.emulateMedia({ colorScheme: theme })
    await staff.addInitScript((t) => localStorage.setItem('theme', t), theme)
    await signIn(staff, 'swadmin')
    const made = await staff.request.post('/api/v1/solutions', {
      headers,
      data: { title: `Omega licence ${theme}`, team: 'software', body: 'Restart the licence service.' },
    })
    const version = (await made.json()).versions[0].id
    await staff.request.post(`/api/v1/versions/${version}/submit`, { headers })
    const approver = await browser.newContext()
    const reviewer = await approver.newPage()
    await signIn(reviewer, 'approver')
    await reviewer.request.post(`/api/v1/versions/${version}/approve`, { headers, data: { password: PASSWORD } })
    await approver.close()

    const found: Problem[] = []
    const check = async (where: string, on: Page) =>
      found.push(...(await audit(on)).map((p) => ({ ...p, where: `${where}: ${p.where}` })))

    await signIn(page, 'spicuser')
    await page.goto('/assistant')
    await page.getByLabel('Describe your problem').fill('omega licence error')
    await page.getByRole('button', { name: 'Search', exact: true }).click()
    await page.getByRole('list', { name: 'Approved solutions' }).locator('summary').first().click()
    await check('self-help', page)
    await page.goto('/new')
    await page.getByLabel('Issue type').selectOption({ label: 'Omega' })
    await page.getByLabel('Describe the problem').fill('Omega shows a licence error at start')
    await expect(page.getByRole('region', { name: 'Suggested solutions' })).toBeVisible({ timeout: 10_000 })
    await check('suggestions', page)
    await page.getByRole('button', { name: 'Submit complaint' }).click()
    await expect(page).toHaveURL(/\/complaints\/\d+$/)
    const id = page.url().split('/').pop()

    await staff.goto(`/complaints/${id}`)
    await expect(staff.getByLabel('Reply to the employee')).toBeVisible({ timeout: 15_000 })
    await check('draft panel', staff)
    await staff.getByRole('button', { name: 'Approve and send' }).click()
    await expect(staff.getByText('The reply was sent to the employee')).toBeVisible()
    await check('approved draft', staff)
    await staff.goto('/assistant')
    await staff.getByLabel('Your question').fill('omega licence problem')
    await staff.getByRole('button', { name: 'Ask', exact: true }).click()
    await expect(staff.getByRole('list', { name: 'Sources for answer 1' })).toBeVisible({ timeout: 15_000 })
    await check('assistant', staff)
    await other.close()

    await page.reload()
    await expect(page.getByText('Answer from the support team')).toBeVisible()
    await check('answer', page)
    expect(found, JSON.stringify(found, null, 1)).toEqual([])
  })
}
