import {expect,test} from '@playwright/test'

test('M1 screen review at desktop and mobile widths', async ({page}, info)=>{
  test.setTimeout(60000)
  const errors:string[] = []
  page.on('pageerror',error=>errors.push(error.message))
  async function review(name:string) {
    await expect(page.getByRole('alert')).toHaveCount(0)
    for (const width of [1366,375]) {
      await page.setViewportSize({width,height:900})
      await page.evaluate(()=>window.scrollTo(0,0))
      expect.soft(await page.evaluate(()=>document.documentElement.scrollWidth),name).toBeLessThanOrEqual(width)
      if (process.env.UI_SHOTS) await page.screenshot({path:info.outputPath(name+'-'+width+'.png')})
    }
  }
  const click = (name:string) => page.getByRole('button',{name,exact:true}).click()
  await page.goto('/')
  await expect(page.getByLabel('Username')).toBeVisible()
  await review('login')
  await page.getByLabel('Username').fill('screen-demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await click('Sign in')
  await expect(page.getByText('Plan for your next bill')).toBeVisible()
  await review('first-use')
  const headers = {'X-CSRF-Token':(await (await page.request.get('/api/v1/me')).json()).csrf_token}
  const post = async (path:string,data:object)=>{
    const response = await page.request.post('/api/v1'+path,{headers,data})
    expect(response.ok()).toBeTruthy()
    return response.json()
  }
  const date = (n:number)=>new Date(Date.now()+n*86400000).toISOString().slice(0,10)
  for (const [category,kind,label,value] of [
    ['account','Savings account','Household savings',800000],
    ['investment','Fixed deposit','Emergency fund',2000000],
    ['liability','Home loan','Home loan',9500000],
  ] as const) {
    const {id} = await post('/instruments',{category,kind,label})
    await post('/instruments/'+id+'/valuations',{observed_on:date(0),amount_paise:value})
    if (category==='account') {
      await post('/instruments/'+id+'/events',{kind:'bill',label:'Electricity',gross_paise:120000,due_on:date(3)})
      const event = await post('/instruments/'+id+'/events',{kind:'bill',label:'Groceries',gross_paise:65000,due_on:date(0)})
      const paid = await page.request.post('/api/v1/inventory/events/'+event.id+'/settlements',{
        headers:{...headers,'Idempotency-Key':'groceries'},data:{revision:event.revision,settled_on:date(0),amount_paise:65000}})
      expect(paid.ok()).toBeTruthy()
    }
  }
  await post('/families',{name:'Our household'})
  await click('Home')
  await expect(page.getByText(/₹6,800.00 lowest on/)).toBeVisible()
  const slider = page.getByRole('slider',{name:'Explore projected cash by date'})
  await slider.press('Home')
  await expect(slider).toHaveAttribute('aria-valuetext',/₹8,000.00/)
  await slider.press('End')
  await expect(slider).toHaveAttribute('aria-valuetext',/₹6,800.00/)
  await review('home')
  for (const title of ['Investments','Liabilities']) {
    await click(title)
    await expect(page.getByRole('heading',{name:title})).toBeVisible()
    await page.locator('.dashboard details summary').last().click()
    await review(title)
  }
  await page.getByLabel('Dashboard scope').selectOption({label:'Family · Our household'})
  await expect(page.getByText('Shared financial position')).toBeVisible()
  await expect(page.getByText('Emergency fund')).toHaveCount(0)
  await review('shared')
  for (const [label,marker] of [['Calendar','Electricity'],['My money','Balances and income'],['Loans','Loan details'],
    ['Forecast','Dated cash projection'],['Reports','Monthly surplus'],['Family','Our household'],
    ['＋ Entry','What are you recording?'],['Account and data','Delete my account']]) {
    await click(label)
    await expect(page.getByText(marker).first()).toBeVisible()
    await review(label.split(' ').at(-1)!)
  }
  expect(errors).toEqual([])
})
