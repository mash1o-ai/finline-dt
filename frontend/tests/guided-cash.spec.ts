import { expect, test } from '@playwright/test'

test('guided card setup schedules the chosen statement amount and edits it in place offline', async ({ page }) => {
  const origin = 'http://127.0.0.1:8765'
  const external: string[] = []
  await page.route('**/*', route => {
    if (new URL(route.request().url()).origin === origin) return route.continue()
    external.push(route.request().url())
    return route.abort()
  })
  await page.goto('/')
  await page.getByLabel('Username', { exact: true }).fill('cashflow-demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByRole('button', { name: 'My money', exact: true }).click()
  await page.getByText('Add an item', { exact: true }).click()
  const item = page.getByRole('form', { name: 'New inventory item' })
  await item.getByLabel('Item label').fill('Cash-flow credit card')
  await item.getByRole('combobox', { name: 'Category', exact: true }).selectOption('liability')
  await item.getByText('Optional item details', { exact: true }).click()
  await item.getByLabel('Minimum due in INR').fill('2500')
  await item.getByRole('button', { name: 'Add private item' }).click()

  const selected = page.getByRole('region', { name: 'Selected inventory item' })
  await selected.getByText('Plan card payment', { exact: true }).click()
  const setup = selected.getByRole('form', { name: 'New cash event' })
  await expect(setup.getByText(/Recorded minimum ₹2,500.00/)).toBeVisible()
  await setup.getByRole('combobox', { name: 'Amount to schedule' }).selectOption('statement')
  await setup.getByLabel('Statement amount in INR').fill('10000')
  await setup.getByRole('combobox', { name: 'Schedule certainty' }).selectOption('confirmed')
  const day = (offset: number) => new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10)
  await setup.getByLabel('Expected date').fill(day(3))
  await setup.getByRole('button', { name: 'Save planned event' }).click()

  await selected.getByRole('link', { name: 'Edit Cash-flow credit card · ' + day(3) }).click()
  const calendar = page.getByRole('region', { name: 'Dated cash calendar' })
  await calendar.getByText('Edit event', { exact: true }).click()
  const edit = calendar.getByRole('form', { name: 'Edit cash event' })
  await expect(edit.getByLabel('Expected amount in INR')).toHaveValue('10000.00')
  await edit.getByLabel('Expected date').fill(day(5))
  await edit.getByRole('button', { name: 'Save event changes' }).click()
  await expect(calendar.getByText(day(5) + ' · Cash-flow credit card · ₹10,000.00', { exact: false })).toBeVisible()
  await expect(calendar.getByText(day(3) + ' · Cash-flow credit card · ₹10,000.00', { exact: false })).toHaveCount(0)
  expect(external).toEqual([])
})

test('deposit maturity, insurance premium and savings goal keep their entered amounts', async ({page})=>{
  await page.goto('/')
  await page.getByLabel('Username').fill('planning-demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await page.getByRole('button',{name:'Sign in'}).click()
  await page.getByRole('button',{name:'My money'}).click()
  await page.getByText('Add an item',{exact:true}).click()
  const form = page.getByRole('form',{name:'New inventory item'})
  const selected = page.getByRole('region',{name:'Selected inventory item'})
  const due = new Date(Date.now()+864000000).toISOString().slice(0,10)
  for (const [category,type,action] of [
    ['investment','Fixed deposit','Record expected maturity'],
    ['insurance','Health insurance','Schedule premium renewal'],
    ['goal','Personal goal',''],
  ]) {
    await form.getByLabel('Item label').fill(type)
    await form.getByRole('combobox',{name:'Category',exact:true}).selectOption(category)
    await form.getByRole('combobox',{name:'Type',exact:true}).selectOption(type)
    if (!action) await form.getByLabel('Goal target in INR').fill('₹1,25,000')
    await form.getByRole('button',{name:'Add private item'}).click()
    await expect(selected.getByRole('heading',{name:type})).toBeVisible()
    if (!action) continue
    await selected.getByText(action,{exact:true}).click()
    const event = selected.getByRole('form',{name:'New cash event'})
    await event.getByLabel('Expected date').fill(due)
    await event.getByLabel('Expected amount in INR').fill(category==='investment'?'₹1,00,000':'12,500.50')
    await event.getByRole('button',{name:'Save planned event'}).click()
    await expect(selected.getByRole('link',{name:'Edit '+type+' · '+due})).toBeVisible()
  }
  await page.getByText('Balances and income',{exact:true}).click()
  await expect(page.getByText(/contributed toward ₹1,25,000.00/)).toBeVisible()
  await page.getByRole('button',{name:'Forecast',exact:true}).click()
  const table = page.getByRole('table',{name:'Dated cash projection'})
  await expect(table).toContainText('₹1,00,000.00')
  await expect(table).toContainText('-₹12,500.50')
})
