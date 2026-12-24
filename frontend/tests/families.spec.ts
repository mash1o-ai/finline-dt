import { expect, test, type Page } from '@playwright/test'

async function signIn(page: Page, username: string) {
  await page.goto('/')
  await page.getByLabel('Username', { exact: true }).fill(username)
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Signed in as ' + username })).toBeVisible()
  await page.getByRole('button', { name: 'Family', exact: true }).click()
}

test('two local accounts can invite, accept, transfer and leave with external browser requests blocked', async ({ browser }) => {
  const ownerContext = await browser.newContext()
  const memberContext = await browser.newContext()
  const external: string[] = []
  const origin = 'http://127.0.0.1:8765'
  for (const context of [ownerContext, memberContext]) {
    await context.route('**/*', route => {
      if (new URL(route.request().url()).origin === origin) return route.continue()
      external.push(route.request().url())
      return route.abort()
    })
  }
  try {
    const owner = await ownerContext.newPage()
    const member = await memberContext.newPage()
    await signIn(owner, 'demo')
    await signIn(member, 'family-member')
    await owner.getByLabel('Family name').fill('River family')
    await owner.getByRole('button', { name: 'Create family' }).click()
    await owner.getByRole('button', { name: 'River family', exact: true }).click()
    await owner.getByLabel('Local username').fill('family-member')
    await owner.getByRole('button', { name: 'Send invitation' }).click()
    await expect(owner.getByRole('button', { name: 'Revoke invitation for family-member' })).toBeVisible()

    await member.getByRole('button', { name: 'Refresh families' }).click()
    await expect(member.getByRole('button', { name: 'River family', exact: true })).toHaveCount(0)
    await member.getByRole('button', { name: 'Accept invitation to River family' }).click()
    await expect(member.getByText('Your role is member.')).toBeVisible()

    await owner.getByRole('button', { name: 'Refresh families' }).click()
    owner.once('dialog', dialog => dialog.accept())
    await owner.getByRole('button', { name: 'Make family-member admin' }).click()
    await expect(owner.getByText('Your role is member.')).toBeVisible()
    await member.getByRole('button', { name: 'Refresh families' }).click()
    await expect(member.getByText('Your role is administrator.')).toBeVisible()
    owner.once('dialog', dialog => dialog.accept())
    await owner.getByRole('button', { name: 'Leave family' }).click()
    await expect(owner.getByRole('button', { name: 'River family', exact: true })).toHaveCount(0)
    await expect(owner.getByText('Technical tools', {exact:true})).toBeVisible()
    await owner.getByRole('button', { name: 'Open sample record' }).click()
    await expect(owner.getByText('Protected synthetic record')).toBeVisible()
    expect(external).toEqual([])
  } finally {
    await ownerContext.close()
    await memberContext.close()
  }
})
