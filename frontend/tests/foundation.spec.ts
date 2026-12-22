import { expect, test } from '@playwright/test'

test('same-origin foundation runs with external browser requests blocked', async ({ page }) => {
  const external: string[] = []
  await page.route('**/*', route => {
    if (new URL(route.request().url()).origin === 'http://127.0.0.1:8765') return route.continue()
    external.push(route.request().url())
    return route.abort()
  })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await page.getByLabel('Username').fill('demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByText('Technical tools', {exact:true}).click()
  await page.getByRole('button', { name: 'Open sample record' }).click()
  await expect(page.getByText('Protected synthetic record')).toBeVisible()
  await page.getByRole('button', { name: 'Diagnostics' }).click()
  await expect(page.getByRole('heading', { name: 'Recent activity' })).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  expect(external).toEqual([])
})

test('Swagger loads the foundation schema without external browser requests', async ({ page }) => {
  const external: string[] = []
  await page.route('**/*', route => {
    if (new URL(route.request().url()).origin === 'http://127.0.0.1:8765') return route.continue()
    external.push(route.request().url())
    return route.abort()
  })
  await page.goto('/api/docs')
  await expect(page.getByText('/api/v1/health', { exact: true })).toBeVisible()
  expect(external).toEqual([])
})

test('keyboard access and large text work across narrow personal and family screens', async ({page}) => {
  await page.setViewportSize({width:320,height:800})
  await page.goto('/')
  await page.addStyleTag({content: 'html {font-size: 200% !important}'})
  await page.getByLabel('Username').fill('access-demo')
  await page.keyboard.press('Tab')
  await page.keyboard.type('synthetic browser passphrase')
  await page.keyboard.press('Tab')
  await page.keyboard.press('Space')
  await expect(page.getByLabel('Passphrase')).toHaveAttribute('type','text')
  await page.keyboard.press('Space')
  await page.keyboard.press('Tab')
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading',{name:'Your month ahead'})).toBeVisible()
  await page.getByRole('button',{name:'Hide amounts'}).press('Enter')
  await expect(page.getByRole('navigation')).toBeHidden()
  await expect(page.getByRole('button',{name:'Sign out'})).toBeVisible()
  await page.getByRole('button',{name:'Show amounts'}).press('Enter')
  for (const [link,marker] of [['Home','Today’s balances'],['Calendar','Reminders'],['My money','Add an item'],
    ['Loans','Loan details'],['Reports','Create a report'],['Forecast','Forecast window'],['Family','My families'],
    ['＋ Entry','What are you recording?'],['Account and data','Download records']]) {
    const target = page.getByRole('button',{name:link,exact:true})
    expect((await target.boundingBox())!.height).toBeGreaterThanOrEqual(44)
    await target.press('Enter')
    await expect(page.getByText(marker).first()).toBeVisible()
    expect.soft(await page.evaluate(()=>document.documentElement.scrollWidth),link).toBeLessThanOrEqual(320)
  }
  await expect(page.getByRole('button',{name:'Request account deletion'})).toBeHidden()
  await page.getByLabel('Confirm passphrase',{exact:true}).fill('synthetic browser passphrase')
  await page.getByRole('button',{name:'Request export'}).press('Enter')
  await expect(page.getByRole('link',{name:'Download JSON export'})).toBeVisible()
})
