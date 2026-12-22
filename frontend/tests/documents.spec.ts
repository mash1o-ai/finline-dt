import {expect, test} from '@playwright/test'

test('private document review updates an open dashboard and linked loan', async ({page,context})=>{
  await page.setViewportSize({width:375,height:850})
  await page.goto('/')
  await page.getByLabel('Username').fill('document-demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  const click = (name:string)=>page.getByRole('button',{name,exact:true}).click()
  await click('Sign in')
  await expect(page.getByText('Today’s balances')).toBeVisible()
  const me = await (await page.request.get('/api/v1/me')).json()
  const loan = await (await page.request.post('/api/v1/instruments',{
    headers:{'X-CSRF-Token':me.csrf_token},data:{category:'liability',kind:'Home loan',label:'Hill house'}
  })).json()
  const home = await context.newPage()
  await home.goto('/')
  await expect(home.getByText('Today’s balances')).toBeVisible()
  await click('Documents')
  await expect(page.getByText('Supported files')).toBeVisible()
  await expect(page.getByLabel('Choose file')).toHaveAccessibleDescription(
    /Searchable PDF.*Plain text.*UTF-8.*2 MB and 30 pages.*Password-protected PDFs.*image-only scans/)

  await expect(page.getByRole('button',{name:'Upload and review'})).toBeDisabled()
  await page.getByLabel('Linked record').selectOption(loan.id)
  await page.getByLabel('Choose file').setInputFiles({name:'missing.txt',mimeType:'text/plain',
    buffer:Buffer.from('EMI: 2500\nBalance: unknown')})
  await click('Upload and review')
  await expect(page.getByText(/Balance unclear/)).toBeVisible()
  await expect(page.getByLabel('Balance in INR')).toHaveValue('')
  await click('Dismiss suggestion')
  await expect(page.getByText(/suggested balance dismissed/i)).toBeVisible()
  await page.getByLabel('Choose file').setInputFiles({name:'loan.txt',mimeType:'text/plain',
    buffer:Buffer.from('EMI: 2500\nOutstanding balance: 50,000\nStatement date: '+new Date().toISOString().slice(0,10))})
  await click('Upload and review')
  await expect(page.getByText('EMI · page 1')).toBeVisible()
  await expect(page.getByLabel('Balance in INR')).toHaveValue('50,000')
  await page.getByLabel('Balance in INR').fill('49,500')
  await click('Confirm balance')
  await expect(page.getByText(/Current balance ₹49,500/)).toBeVisible()
  await expect(home.getByText('-₹49,500.00',{exact:true}).first()).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  await click('Review EMI schedule')
  await expect(page.getByLabel('Outstanding principal in INR')).toHaveValue('49500.00')
  await click('Loan documents')
  await expect(page.getByText('loan.txt',{exact:true})).toBeVisible()
})
