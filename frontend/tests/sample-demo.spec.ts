import { expect, test } from '@playwright/test'

test('synthetic walkthrough opens without sign-in or a live API', async ({ page }) => {
  const forbidden: string[] = []
  const origin = 'http://127.0.0.1:4174'
  await page.route('**/*', route => {
    const url = new URL(route.request().url())
    if (url.origin === origin && !url.pathname.startsWith('/api/')) return route.continue()
    forbidden.push(url.href)
    return route.abort()
  })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Explore a sample household' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Sign in' })).toHaveCount(0)
  await expect(page.getByText('₹4,000.00 on 2027-01-20', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Investments', exact: true }).click()
  await expect(page.getByText(/Index mutual fund · Mutual fund/)).toBeVisible()
  await page.getByRole('button', { name: 'Liabilities', exact: true }).click()
  await expect(page.getByText(/Home loan · Home loan/)).toBeVisible()
  await page.getByRole('button', { name: 'Overview', exact: true }).click()
  await page.getByRole('combobox', { name: 'Projection window', exact: true }).selectOption('90')
  await page.getByText('Upcoming commitments', { exact: true }).click()
  await expect(page.getByText(/Home loan EMI/).last()).toBeVisible()
  await page.getByRole('combobox', { name: 'Dashboard scope' }).selectOption({ label: 'Family · Sample household' })
  await expect(page.getByRole('heading', { name: 'Family dashboard · Sample household' })).toBeVisible()
  await expect(page.getByText('First projected gap ₹10,000.00 on 2027-01-21')).toBeVisible()
  expect(forbidden).toEqual([])
})
