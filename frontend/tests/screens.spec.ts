import {expect,test} from '@playwright/test'

test('M1 and M2 screen review at desktop, tablet and mobile widths', async ({page}, info)=>{
  test.setTimeout(60000)
  const errors:string[] = []
  page.on('pageerror',error=>errors.push(error.message))
  async function review(name:string) {
    await expect(page.getByRole('alert')).toHaveCount(0)
    for (const width of [1366,768,375]) {
      await page.setViewportSize({width,height:900})
      await page.evaluate(()=>window.scrollTo(0,0))
      expect.soft(await page.evaluate(()=>document.documentElement.scrollWidth),name).toBeLessThanOrEqual(width)
      if (width===375 && name==='home') {
        expect(await page.locator('header').evaluate(el=>el.clientHeight)).toBeLessThan(170)
        const buttons=page.getByRole('navigation').getByRole('button')
        await expect(buttons).toHaveCount(10)
        const heights=await buttons.evaluateAll(nodes=>nodes.map(n=>n.clientHeight))
        expect(Math.min(...heights)).toBeGreaterThanOrEqual(44)
        expect(Math.max(...heights)).toBeLessThan(60)
      }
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
  await click('Mind map')
  await expect(page.getByRole('button',{name:/Emergency fund/})).toBeVisible()
  await review('map')
  for (const title of ['Investments','Liabilities']) {
    await click(title)
    await expect(page.getByRole('heading',{name:title})).toBeVisible()
    await expect(page.locator('.dashboard details')).toHaveCount(0)
    await review(title)
  }
  await page.getByLabel('Dashboard scope').selectOption({label:'Family · Our household'})
  await expect(page.getByText('Shared financial position')).toBeVisible()
  await expect(page.getByText('Emergency fund')).toHaveCount(0)
  await review('shared')
  for (const [label,marker] of [['Calendar','Electricity'],['My money','Balances and income'],['Loans','Loan details'],
    ['Forecast','Dated cash projection'],['Reports','Monthly surplus'],['Family','Our household'],
    ['Documents','Attach a document'],['Chat','Clear chat'],
    ['＋ Entry','What are you recording?'],['Account and data','Delete my account'],['Help and Support','Back to account']]) {
    await click(label)
    await expect(page.getByText(marker).first()).toBeVisible()
    await review(label.split(' ').at(-1)!)
  }
  expect(errors).toEqual([])
})

test('Personal budget, comparison and linked home costs on mobile',async({page})=>{
  await page.setViewportSize({width:375,height:900})
  const click=(name:string)=>page.getByRole('button',{name,exact:true}).click()
  const tomorrow=new Date(Date.now()+86400000).toISOString().slice(0,10)
  await page.goto('/')
  await page.getByLabel('Username').fill('impact-demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await click('Sign in')
  await click('Add subscription or recharge')
  await page.getByLabel('Service name').fill('Weekend TV')
  await page.getByLabel('Price per renewal').fill('250')
  await page.getByLabel('Next renewal').fill(tomorrow)
  await click('Save recurring bill')
  await expect(page.getByRole('button',{name:'Stop tracking Weekend TV'})).toBeVisible()
  await click('Compare plans')
  await page.getByLabel('Verified alternative').fill('2500')
  await click('Check impact locally')
  await expect(page.getByText(/Potential savings ₹500/)).toBeVisible()
  await click('Close')
  page.once('dialog',d=>d.accept())
  await click('Stop tracking Weekend TV')
  await expect(page.getByText('Weekend TV',{exact:true})).toHaveCount(0)
  await click('New EMI')
  await page.getByLabel('Monthly EMI in INR').fill('1000')
  await page.getByLabel('First EMI date').fill(tomorrow)
  await click('Check impact locally')
  await expect(page.getByText(/Full commitment ₹12,000/)).toBeVisible()
  await click('Close')
  await click('My money')
  await click('Add an item')
  const dialog=page.getByRole('dialog')
  await dialog.getByLabel('Item label').fill('Our flat')
  await dialog.getByLabel('Category').selectOption('asset')
  await dialog.getByLabel('Current value').fill('5000000')
  await click('Add private item')
  await click('Plan insurance or upkeep')
  await dialog.getByLabel('Cost type').selectOption('Planned work')
  await dialog.getByLabel('Cost name').fill('Paint walls')
  await dialog.getByLabel('Amount per payment').fill('15000')
  await dialog.getByLabel('First payment date').fill(tomorrow)
  await click('Save linked cost')
  const panel=page.getByRole('article',{name:'Asset overview'})
  await expect(panel.getByText(/₹15,000/)).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  await click('Home')
  await click('Manage Our flat')
  await click('View payment timeline')
  await expect(dialog.getByText(/Paint walls/)).toBeVisible()
  await click('Close')
  await click('Add linked loan')
  await expect(page.getByLabel('Loan or purchase type')).toHaveValue('Home loan')
  await page.getByLabel('Outstanding principal').fill('1000000')
  await page.getByRole('spinbutton',{name:'Annual interest rate (%)'}).fill('8')
  await page.getByLabel('Remaining tenure').fill('120')
  await page.getByLabel('First affected').fill(tomorrow)
  await page.getByLabel('Lender or source').fill('Test lender')
  await click('Preview EMI')
  await page.getByLabel('I checked').check()
  await click('Save schedule')
  await expect(page.getByRole('status')).toContainText('Saved')
  await click('← Back to linked asset')
  await expect(panel.getByText('₹40,00,000.00')).toBeVisible()
  await click("Home")
  await expect(page.locator(".home-canvas")).toContainText("₹40,00,000.00")
  await expect(page.locator(".home-canvas")).toContainText("₹10,00,000.00")
  await click("Review property →")
  await expect(panel).toBeVisible()

  await click('＋ Entry')
  const entry=page.getByRole('form',{name:'Record entry'})
  await entry.getByLabel('Amount in INR').fill('19000')
  await entry.getByLabel('Link to').selectOption('')
  await entry.getByLabel('Record name').fill('Rental receipts')
  await entry.getByLabel('Category').selectOption('income')
  await entry.getByLabel('Record type').selectOption('Rent')
  await entry.getByLabel('Linked asset').selectOption({index:1})
  await expect(entry).toContainText('Assets › Our flat › Income')
  await click('Save transaction')
  await click('See mind map')
  const map=page.getByRole('article',{name:'Financial mind map'})
  await expect(map.getByRole('button',{name:/Our flat/})).toBeVisible()
  await expect(map.getByRole('button',{name:/Paint walls/})).toHaveCount(0)
  const receipt=map.getByRole('button',{name:/Rental receipts/})
  await expect(receipt).toBeInViewport()
  await expect(receipt).toBeFocused()
  await receipt.click()
  await expect(dialog).toContainText('Assets › Our flat › Income')
  await expect(dialog).toContainText('₹19,000.00')
  await click('Close')
  await click('Show full map')
  await expect(map.getByRole('button',{name:/Paint walls/})).toBeVisible()
  await map.getByLabel('Focus branch').selectOption({label:'Events'})
  await expect(map.getByRole('button',{name:/Rental receipts/})).toHaveCount(0)
  await map.getByLabel('Focus branch').selectOption({label:'Assets'})
  await expect(map.getByRole('button',{name:/Rental receipts/})).toBeVisible()
  await click('Overview')
  await expect(page.getByText(/Passive ₹19,000.00/)).toBeVisible()
  await click('Reports')
  const exporting=page.waitForEvent('download')
  await page.getByRole('link',{name:'Export CSV'}).click()
  const download=await exporting
  expect(download.suggestedFilename()).toMatch(/^cash-flow-.*\.csv$/)
  const text=await (await download.createReadStream()).toArray()
  expect(Buffer.concat(text).toString()).toMatch(/Total income.*19000/)
  await expect(page.getByRole('article')).toContainText('₹19,000.00')
})

test('large portfolio filters, details and paged map',async({page})=>{
  test.setTimeout(60000)
  const click=(name:string)=>page.getByRole('button',{name,exact:true}).click()
  await page.goto('/')
  await page.getByLabel('Username').fill('portfolio-demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await click('Sign in')
  await expect(page.getByText('Plan for your next bill')).toBeVisible()
  const headers={'X-CSRF-Token':(await (await page.request.get('/api/v1/me')).json()).csrf_token}
  for(let i=0;i<24;i++){
    const kind=['Stock','Bond','Mutual fund'][i%3]
    const response=await page.request.post('/api/v1/instruments',{headers,data:{
      label:'Horizon Capital Series '+String(i+1).padStart(2,'0'),category:'investment',kind,
      initial_valuation:i===23?undefined:{observed_on:'2020-12-31',amount_paise:(3-i%3)*10000000}
    }})
    expect(response.ok()).toBeTruthy()
  }
  await page.reload()
  await click('Investments')
  await expect(page.locator('.portfolio-total')).toContainText('₹47,00,000.00')
  await expect(page.locator('.portfolio-total')).toContainText('1 without a value')
  for(const width of [1366,375]){
    await page.setViewportSize({width,height:900})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    if(process.env.UI_SHOTS)await page.screenshot({path:'/tmp/hold'+width+'.png'})
  }
  await page.locator('.allocation-key button').first().click()
  await expect(page.locator('.holding-list>.task-action')).toHaveCount(8)
  await page.getByPlaceholder('Name or type').fill('Series 01')
  await page.locator('.holding-list>.task-action').click()
  await expect(page.getByRole('dialog')).toContainText('Cost basis')
  await click('Close')
  await click('Mind map')
  const map=page.getByRole('article',{name:'Financial mind map'})
  for(const width of [1366,375]){
    await page.setViewportSize({width,height:900})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    if(process.env.UI_SHOTS)await map.screenshot({path:'/tmp/tree'+width+'.png'})
  }
  await click('Next Investments')
  await expect(map).toContainText('6–10 of 24')
  await map.getByLabel('Find a record').fill('Series 24')
  await map.getByRole('button',{name:/Series 24/}).click()
  await expect(map.getByRole('dialog')).toContainText('Open record')
})

test('Home financial picture keeps subsets separate and news opt-in',async({page})=>{
  test.setTimeout(60000)
  const click=(name:string)=>page.getByRole('button',{name,exact:true}).click()
  await page.goto('/')
  await page.getByLabel('Username').fill('canvas-demo')
  await page.getByLabel('Passphrase').fill('synthetic browser passphrase')
  await click('Sign in')
  await expect(page.getByText('Plan for your next bill')).toBeVisible()
  const headers={'X-CSRF-Token':(await (await page.request.get('/api/v1/me')).json()).csrf_token}
  const day=(n:number)=>new Date(Date.now()+n*86400000).toISOString().slice(0,10)
  async function post(path:string,data:object){
    const res=await page.request.post('/api/v1'+path,{headers,data})
    expect(res.ok()).toBeTruthy()
    return res.json()
  }
  for(const [category,kind,label,amount] of [
    ['account','Savings account','Savings',95000],
    ['asset','Property','Family home',6500000],
    ['investment','Stock','River Energy',180000],
    ['investment','Stock','Lotus Industries',120000],
    ['investment','Mutual fund','Index fund',450000],
    ['investment','EPF','Employee fund',300000],
    ['investment','NPS','National pension',200000],
    ['investment','PPF','Public fund',100000]
  ] as const){
    const {id}=await post('/instruments',{category,kind,label,initial_valuation:{observed_on:day(0),amount_paise:amount*100}})
    if(category==='account')for(const [n,value] of [[3,12000],[8,8000],[20,18000]]){
      await post('/instruments/'+id+'/events',{kind:'bill',label:'Bill '+n,gross_paise:value*100,due_on:day(n)})
    }
  }
  let calls=0
  await page.route('**/india-news-preview*',async route=>{
    calls++
    await route.fulfill({json:[{title:'Illustrative pension rule review',publisher:'Sample',date_published:day(0),url:'https://example.org/story'}]})
  })
  await page.reload()
  const canvas=page.getByRole('region',{name:'Financial picture'})
  for(const value of ['₹79,45,000.00','₹13,50,000.00','₹6,00,000.00','₹3,00,000.00','60.0%','₹57,000.00']){
    await expect(canvas).toContainText(value)
  }
  for(const width of [1366,768,375]){
    await page.setViewportSize({width,height:960})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    if(process.env.UI_SHOTS)await canvas.screenshot({path:'/tmp/homecanvas'+width+'.png'})
  }
  expect(calls).toBe(0)
  await click('Load latest headlines')
  await click('Review impact')
  await expect(page.getByLabel('Headline to review')).toHaveValue('Illustrative pension rule review')
  await click('Close')
  await click('Review stocks →')
  await expect(page.getByLabel('Filter by type')).toHaveValue('Stock')
  await expect(page.locator('.holding-list>.task-action')).toHaveCount(2)
})
