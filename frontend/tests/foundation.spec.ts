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
