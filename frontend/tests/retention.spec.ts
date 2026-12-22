import { expect, test } from '@playwright/test'

test('local account deletion requires explicit confirmation and ends sign-in', async ({ page }) => {
  const username = 'retention-demo'
  const password = 'synthetic browser passphrase'
  async function signIn() {
    await page.getByLabel('Username', { exact: true }).fill(username)
    await page.getByLabel('Passphrase', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  }
  await page.goto('/')
  await signIn()
  await page.getByRole('button', { name: 'Account and data', exact: true }).click()
  const controls = page.getByRole('region', { name: 'Account and data controls' })
  await controls.getByText('Delete my account', {exact:true}).click()
  await controls.getByLabel('Confirm passphrase for deletion request').fill(password)
  await controls.getByRole('button', { name: 'Request account deletion' }).click()
  await controls.getByLabel('Confirm passphrase to delete account').fill(password)
  page.once('dialog', async dialog => { await dialog.accept() })
  await controls.getByRole('button', { name: 'Delete local account' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in', exact: true })).toBeVisible()
  await signIn()
  await expect(page.getByRole('alert')).toContainText('Authentication required')
})
