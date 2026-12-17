import { expect, test, type Page } from '@playwright/test'

const origin = 'http://127.0.0.1:8765'

async function signIn(page: Page, username: string) {
  await page.goto(origin)
  await page.getByLabel('Username', { exact: true }).fill(username)
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Signed in as ' + username })).toBeVisible()
}

test('local inventory shows dated events and only explicitly shared items reach family', async ({ browser }) => {
  const ownerContext = await browser.newContext()
  const adminContext = await browser.newContext()
  const external: string[] = []
  for (const context of [ownerContext, adminContext]) {
    await context.route('**/*', route => {
      if (new URL(route.request().url()).origin === origin) return route.continue()
      external.push(route.request().url())
      return route.abort()
    })
  }
  try {
    const owner = await ownerContext.newPage()
    const admin = await adminContext.newPage()
    await signIn(owner, 'demo')
    await signIn(admin, 'family-member')
    await admin.getByLabel('Family name').fill('Inventory family')
    await admin.getByRole('button', { name: 'Create family' }).click()
    await admin.getByRole('button', { name: 'Inventory family', exact: true }).click()
    await admin.getByLabel('Local username').fill('demo')
    await admin.getByRole('button', { name: 'Send invitation' }).click()
    await expect(admin.getByRole('button', { name: 'Revoke invitation for demo' })).toBeVisible()
    await owner.getByRole('button', { name: 'Refresh families' }).click()
    await owner.getByRole('button', { name: 'Accept invitation to Inventory family' }).click()
    await expect(owner.getByText('Your role is member.')).toBeVisible()

    await owner.getByRole('button', { name: 'My money' }).click()
    await owner.getByText('Add an item', { exact: true }).click()
    const newItem = owner.getByRole('form', { name: 'New inventory item' })
    await newItem.getByLabel('Item label').fill('Private vehicle')
    await newItem.getByRole('combobox', { name: 'Category', exact: true }).selectOption('asset')
    await newItem.getByRole('button', { name: 'Add private item' }).click()
    await expect(owner.getByText('Incomplete values: 1 assets and 0 liabilities.')).toBeVisible()

    await newItem.getByLabel('Item label').fill('Community membership')
    await newItem.getByRole('combobox', { name: 'Category', exact: true }).selectOption('custom')
    await newItem.getByLabel('Private notes').fill('Synthetic private note')
    await newItem.getByRole('button', { name: 'Add private item' }).click()
    const selected = owner.getByRole('region', { name: 'Selected inventory item' })
    await expect(selected.getByRole('heading', { name: 'Community membership' })).toBeVisible()
    await selected.getByText('Add cash activity', { exact: true }).click()
    const cashEvent = selected.getByRole('form', { name: 'New cash event' })
    await cashEvent.getByLabel('Event label').fill('Membership renewal')
    await cashEvent.getByLabel('Expected date').fill('2026-12-12')
    await cashEvent.getByLabel('Expected amount in INR').fill('420.25')
    await cashEvent.getByRole('button', { name: 'Add cash event' }).click()
    await expect(owner.getByRole('region', { name: 'Dated cash calendar' })).toContainText('2026-12-12 · Membership renewal')

    await owner.getByRole('combobox', { name: 'Family for sharing' }).selectOption({ label: 'Inventory family' })
    await owner.getByRole('button', { name: 'Preview sharing selected item' }).click()
    const preview = owner.getByRole('region', { name: 'Sharing preview' })
    await expect(preview).toContainText('Community membership')
    await expect(preview).not.toContainText('Synthetic private note')
    await preview.getByLabel('Also share dated balance history').check()
    await owner.getByRole('button', { name: 'Confirm sharing' }).click()
    await expect(owner.getByRole('region', { name: 'Family shared items' })).toContainText('Community membership')

    await admin.getByRole('button', { name: 'My money' }).click()
    await admin.getByRole('combobox', { name: 'Family for sharing' }).selectOption({ label: 'Inventory family' })
    const shared = admin.getByRole('region', { name: 'Family shared items' })
    await expect(shared).toContainText('Community membership')
    await expect(shared).not.toContainText(/Private vehicle|Synthetic private note|Membership renewal/)
    await admin.getByRole('button', { name: 'Dashboard', exact: true }).click()
    await admin.getByLabel('Dashboard scope').selectOption({ label: 'Family · Inventory family' })
    const familyDashboard = admin.getByRole('region', { name: 'Family dashboard' })
    await expect(familyDashboard.getByRole('heading', { name: 'Family dashboard · Inventory family' })).toBeVisible()
    await familyDashboard.getByText('Included shared balances', { exact: true }).click()
    await expect(familyDashboard.getByText(/Community membership · shared balance/)).toBeVisible()
    await expect(familyDashboard).not.toContainText(/Private vehicle|Synthetic private note|Membership renewal/)
    owner.once('dialog', dialog => dialog.accept())
    await owner.getByRole('button', { name: 'Stop sharing selected item' }).click()
    await expect(owner.getByRole('region', { name: 'Family shared items' })).toContainText('No shared items yet.')
    await familyDashboard.getByRole('button', { name: 'Refresh family dashboard' }).click()
    await expect(familyDashboard.getByRole('heading', { name: 'Family dashboard · Inventory family' })).toBeVisible()
    await expect(familyDashboard).not.toContainText('Community membership')
    await admin.getByLabel('Dashboard scope').selectOption({ label: 'Individual' })
    await expect(admin.getByRole('heading', { name: 'Individual dashboard', exact: true })).toBeVisible()
    await admin.getByRole('button', { name: 'My money' }).click()
    await admin.getByRole('combobox', { name: 'Family for sharing' }).selectOption({ label: 'Inventory family' })
    await admin.getByRole('button', { name: 'Refresh inventory' }).click()
    await expect(shared).toContainText('No shared items yet.')
    expect(external).toEqual([])
  } finally {
    await ownerContext.close()
    await adminContext.close()
  }
})
