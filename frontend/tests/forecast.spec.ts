import { expect, test } from '@playwright/test'

test('personal forecast identifies a cash gap and switches horizon offline', async ({ page }) => {
  const origin = 'http://127.0.0.1:8765'
  const external: string[] = []
  await page.route('**/*', route => {
    if (new URL(route.request().url()).origin === origin) return route.continue()
    external.push(route.request().url())
    return route.abort()
  })
  await page.goto(origin)
  await page.getByLabel('Username', { exact: true }).fill('forecast-demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Signed in as forecast-demo' })).toBeVisible()
  const session = await page.request.get(origin + '/api/v1/me')
  const headers = { 'X-CSRF-Token': (await session.json()).csrf_token as string }
  const post = async (path: string, data: object) => {
    const response = await page.request.post(origin + '/api/v1' + path, { headers, data })
    expect(response.status(), await response.text()).toBe(201)
    return response.json()
  }
  const day = (offset: number) => new Date(Date.now() + 86400000 * offset).toISOString().slice(0, 10)
  const account = await post('/instruments', { category: 'account', label: 'Opening cash', kind: 'Bank' })
  await post(`/instruments/${account.id}/valuations`, { observed_on: day(0), amount_paise: 800_000 })
  const bill = await post('/instruments', { category: 'bill', label: 'Bills', kind: 'Monthly' })
  await post(`/instruments/${bill.id}/events`, { label: 'Rent', kind: 'bill', due_on: day(7), gross_paise: 1_000_000 })
  await post(`/instruments/${bill.id}/events`, { label: 'Annual renewal', kind: 'bill', due_on: day(60), gross_paise: 50_000 })

  await page.getByRole('button', { name: 'Home', exact: true }).click()
  const dashboard = page.getByRole('region', { name: 'Individual dashboard' })
  await expect(dashboard.getByText('₹2,000.00 short on ' + new Date(day(7)).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }), { exact: true })).toBeVisible()
  for (const width of [1366, 375]) {
    await page.setViewportSize({ width, height: 900 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    if (process.env.UI_SHOTS) await page.screenshot({ path: '/tmp/fin'+width+'.png' })
  }
  await page.getByRole('button', {name: 'Hide amounts'}).click()
  await expect(dashboard).toBeHidden()
  await page.getByRole('button', {name: 'Show amounts'}).click()
  await dashboard.getByRole('button', {name: '90 days'}).click()
  await expect(dashboard.getByText('Annual renewal', { exact: true })).toBeVisible()
  await dashboard.getByText('Why this amount?', { exact: true }).click()
  await expect(dashboard.getByRole('link', { name: 'Rent', exact: true })).toBeVisible()
  await dashboard.getByText('View projected daily available cash data', { exact: true }).click()
  await expect(dashboard.getByRole('table', { name: 'Projected daily available cash in INR' })).toBeVisible()
  await dashboard.getByRole('button', { name: 'Investments', exact: true }).click()
  await expect(dashboard.getByRole('heading', { name: 'Investments', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Forecast', exact: true }).click()
  const forecast = page.getByRole('region', { name: 'Personal cash forecast' })
  await expect(forecast.getByText('₹2,000.00 on ' + day(7), { exact: true })).toBeVisible()
  await expect(forecast.getByText('Annual renewal', { exact: false })).toBeVisible()
  await forecast.getByLabel('Forecast window').selectOption('30')
  await expect(forecast.getByText('Rent ·', { exact: false })).toBeVisible()
  await expect(forecast.getByText('Annual renewal', { exact: false })).toHaveCount(0)
  await expect(forecast.getByText('₹2,000.00 on ' + day(7), { exact: true })).toBeVisible()
  await page.getByRole('button', {name: 'Reports'}).click()
  await expect(page.getByRole('combobox', {name:'Period'})).toBeVisible()
  await page.getByRole('button', {name:'Calendar', exact:true}).click()
  await expect(page.getByRole('heading', {name:'Cash calendar'})).toBeInViewport()
  expect(external).toEqual([])
})
