import React,{useEffect,useState} from 'react'
import {Chart,money} from './Dashboard'
import {TaskDialog} from './TaskDialog'
import {request} from './api'
import {optionalPaise} from './amount'

type Amount=number|null
type Period={period:string;income:Amount;expense:Amount;transfers:Amount;unknown_splits:Amount}
type Coverage={label:string;due_on:string;amount_paise:number;received_paise:number;eligible_pledged_paise:number;received_gap_paise:number;projected_gap_paise:number}
type Report={preview:string;data:{as_of:string;months?:Period[];annual:Omit<Period,"period">&{observed_months:number};health:Record<string,string>
  values:{label:string;status:string;amount:Amount;first:string;observed:string;change:Amount}[]
  entries:{day:string;kind:string;amount:number;label:string}[]
  positions:{label:string;amount_paise:Amount;source:string;observed_on:string}[]
  goals:Coverage[];bills:Coverage[]}}
type Review={duplicates:{label:string;due:string;revision:string}[];comparisons:string[]
  policies:{id:string;label:string;start:string;end:string;last:string;total:number;payments:number;person:string;page:number;clause:string}[]}
type Loan={name:string;interest:number;last:string;cost:Amount;schedule:[string,number][];error?:string}
type Snapshot={minimum:Amount;closing:Amount;gap:string|null}
type Result={baseline:Snapshot;scenario:Snapshot;loans:Loan[];after:Amount;reserve:number;best:string;missing:string[]}
type Props={csrf:string;navigate:(page:string)=>void}
const send=<T,>(path:string,csrf:string,body:object)=>request<T>('/planning/'+path,{
  method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)})
const problem='This review could not be verified. Check the inputs and refresh.'

export function ExportReport({families}:{families:{id:string;name:string}[]}){
  const [scope,choose]=useState('')
  const [result,set]=useState<Report>()
  const [error,fail]=useState('')
  const [busy,wait]=useState(false)
  async function load(download=false){
    wait(true);fail('')
    try{
      const path='/planning/report?'+new URLSearchParams({...scope?{family:scope}:{},...download&&result?{preview:result.preview}:{}})
      const response=await request<Report>(path)
      set(response)
      if(download){
        const link=document.createElement('a')
        link.href=URL.createObjectURL(new Blob([JSON.stringify(response.data,null,2)],{type:'application/json'}))
        link.download='FinLife-'+response.data.as_of+'.json'
        link.click()
        setTimeout(()=>URL.revokeObjectURL(link.href),1000)
      }
    }catch{set(undefined);fail('Access or figures changed. Generate a fresh preview.')}
    finally{wait(false)}
  }
  const data=result?.data
  return <TaskDialog title="Review and export reports" onActive={()=>set(undefined)}>
    <label>Report scope<select disabled={busy} value={scope} onChange={e=>{choose(e.target.value);set(undefined)}}>
      <option value="">My finances</option>{families.map(f=><option value={f.id} key={f.id}>{f.name}</option>)}
    </select></label>
    <button disabled={busy} onClick={()=>void load()}>Generate preview</button>
    {error&&<p role="alert">{error}</p>}
    {data&&<>
      <h3>As of {data.as_of}</h3>
      {data.months?<><h4>Trailing 12 months including this month</h4>
        {data.annual.observed_months===0?<p>No recorded income or spending history. Add settled entries to see totals.</p>:<>
        <p>Recorded activity in {data.annual.observed_months} of 12 months. Missing months are excluded.</p>
        <p>Income {money(data.annual.income)} · Outflows {money(data.annual.expense)} · Net transfers {money(data.annual.transfers)} · Unknown payout splits {data.annual.unknown_splits}</p>
        <Chart title="Monthly totals" labels={data.months.map(m=>m.period)} series={[
          {label:'Income',values:data.months.map(m=>m.income)},{label:'Outflows',values:data.months.map(m=>m.expense)},
          {label:'Net transfers',values:data.months.map(m=>m.transfers)}]}/>
        </>}
        <h4>Balance changes between observations</h4>
        {data.values.map((v,i)=><p key={i}>{v.label} · {money(v.amount)} · {v.status} · {v.first||'Missing'} to {v.observed||'missing'} · Change {money(v.change)}</p>)}
        <h4>Settled entries</h4>
        <div className="data-block" tabIndex={0}>{data.entries.map((e,i)=><p key={i}>{e.day} · {e.label} · {e.kind.replaceAll('_',' ')} · {money(e.amount)}</p>)}</div>
        <h4>Financial health</h4>
        <dl>{Object.entries(data.health).map(([k,v])=><React.Fragment key={k}><dt>{k}</dt><dd>{v}</dd></React.Fragment>)}</dl>
      </>:<>
        {data.positions.map((r,i)=><p key={i}>{r.label} · {r.source} · {money(r.amount_paise)} · {r.observed_on}</p>)}
        {[...data.goals,...data.bills].map((g,i)=><article key={i}><h4>{g.label} · {g.due_on}</h4>
          <p>Due {money(g.amount_paise)} · Received {money(g.received_paise)} · Eligible promises {money(g.eligible_pledged_paise)}</p>
          <p>Outstanding {money(g.received_gap_paise)} · Projected gap {money(g.projected_gap_paise)}</p></article>)}
      </>}
      <label>Exact export in JSON · money in paise<textarea readOnly rows={6} value={JSON.stringify(data,null,2)}/></label>
      <button disabled={busy} onClick={()=>void load(true)}>Download reviewed JSON</button>
    </>}
  </TaskDialog>
}

export function Findings({csrf,navigate}:Props){
  const [data,set]=useState<Review>()
  const [error,fail]=useState('')
  async function refresh(revision?:string){
    try{
      if(revision)await send('snooze',csrf,{revision})
      set(await request<Review>('/planning/review'))
    }catch{fail(problem)}
  }
  useEffect(()=>{void refresh()},[])
  return <>
    {error&&<p role="alert">{error}</p>}
    {data?.duplicates.map(r=><article key={r.revision}>
      <p>Possible duplicate subscription · {r.label} · {r.due}</p>
      <button onClick={()=>void refresh(r.revision)}>Snooze for seven days</button>
    </article>)}
    {!!data?.policies.length&&<><h3>Policy coverage</h3>
      {data.policies.map((p,i)=><article key={i}>
        <button className="link" onClick={()=>navigate('documents:'+p.id)}>{p.label} · {p.person||'Insured person unknown'}</button>
        <p>Cover from {p.start} until {p.end} (exclusive). {p.payments} payments through {p.last} · {money(p.total)}</p>
        {p.clause&&<blockquote>Page {p.page} · {p.clause}</blockquote>}
      </article>)}
      {data.comparisons.map((c,i)=><p key={i}>{c}. Check both exclusions before relying on coverage.</p>)}
    </>}
  </>
}

const events=['Education','Raise','Bonus','Marriage','Children','Property','Rent increase','Rental income','Medical','Maturity','Retirement','Other income','Other expense']
export function Simulation({csrf}:{csrf:string}){
  const [count,set]=useState(0)
  const [result,show]=useState<Result>()
  const [loans,list]=useState<{id:string;label:string}[]>([])
  const [error,fail]=useState('')
  const [busy,wait]=useState(false)
  async function run(form:FormData){
    const read=(key:string)=>String(form.get(key)||'')
    const amount=(key:string)=>optionalPaise(read(key))
    show(undefined)
    if(!read('loan')&&['rate','reset','refi','refee'].some(key=>read(key)))
      return fail('Select a scheduled loan before entering rate or refinancing details.')
    if(read('loan')&&(!read('rate')||!read('reset')))
      return fail('Enter both the reset date and the new annual rate for this loan.')
    if(read('refee')&&!read('refi'))return fail('Enter the refinancing rate or clear its fee.')
    wait(true);fail('')
    try{
      show(await send<Result>('simulate',csrf,{
        pause:Number(read('pause')),loan:read('loan')||null,reset:read('reset')||null,rate:read('rate')||null,
        prepay:amount('prepay')??0,fee:amount('fee'),refinance_fee:amount('refee'),refinance_rate:read('refi')||null,
        reserve:amount('reserve')??0,events:Array.from({length:count},(_,i)=>({
          kind:read('kind'+i),day:read('day'+i),amount:amount('amount'+i),monthly:form.has('repeat'+i)}))
      }))
    }catch{fail('Check INR amounts, dates within the next year and the loan’s remaining schedule.')}
    finally{wait(false)}
  }
  return <TaskDialog title="Compare life events and loan costs" onActive={open=>{
    show(undefined);set(0);fail('')
    if(open)request<{id:string;label:string;category:string;archived:boolean}[]>('/instruments')
      .then(rows=>list(rows.filter(r=>r.category==='liability'&&!r.archived))).catch(()=>fail(problem))
  }}>
    <form onChange={()=>show(undefined)} onSubmit={e=>{e.preventDefault();void run(new FormData(e.currentTarget))}}>
      <fieldset disabled={busy}>
        <legend>Next 366 days · amounts in INR</legend>
        <label>Pause salary from today (months)<input name="pause" type="number" min="0" max="12" defaultValue="0"/></label>
        {Array.from({length:count},(_,i)=><fieldset key={i}>
          <label>Life event<select name={'kind'+i}>{events.map(e=><option key={e}>{e}</option>)}</select></label>
          <label>Event date<input type="date" required name={'day'+i}/></label>
          <label>Event amount<input inputMode="decimal" required name={'amount'+i}/></label>
          <label><input type="checkbox" name={'repeat'+i}/> Repeat monthly</label>
        </fieldset>)}
        <button type="button" disabled={count>=50} onClick={()=>{show(undefined);set(count+1)}}>Add life event</button>
        {count>0&&<button type="button" onClick={()=>{show(undefined);set(count-1)}}>Remove last event</button>}
        <p>Raises, bonuses, rental income, maturities and other income increase cash. Other events are costs.</p>
        <label>Scheduled loan<select name="loan"><option value="">No rate change</option>{loans.map(l=><option key={l.id} value={l.id}>{l.label}</option>)}</select></label>
        <label>Future reset date<input name="reset" type="date"/></label>
        <label>New annual rate (%)<input name="rate" type="number" min="0" max="100" step="0.00001"/></label>
        <p>The projection uses the revised EMI. Compare the other offers separately. Enter 0 for confirmed zero fees.</p>
        {Object.entries({prepay:'Prepayment',fee:'Prepayment fee',reserve:'Cash reserve goal',refi:'Refinancing rate (%)',refee:'Refinancing fee'}).map(([k,v])=>
          <label key={k}>{v}<input name={k} inputMode="decimal"/></label>)}
        <button>Compare projections</button>
      </fieldset>
    </form>
    {error&&<p role="alert">{error}</p>}
    {result&&<section aria-live="polite">
      {result.missing.length>0&&<p>Missing inputs · {result.missing.join(', ')}</p>}
      {[result.baseline,result.scenario].map((r,i)=><p key={i}>{i?'Scenario':'Baseline'} · Minimum {money(r.minimum)} · First gap {r.minimum===null?'cannot determine without starting cash':r.gap||'none identified'} · Closing {money(r.closing)}</p>)}
      <p>Cash after prepayment and fee {money(result.after)} · Reserve {money(result.reserve)}</p>
      <p>{result.best?'Lowest interest plus fees · '+result.best:'No ranked offer'}</p>
      {result.loans.map(l=><article key={l.name}><h4>{l.name}</h4>{l.error?<p>{l.error}</p>:<>
        <p>Interest {money(l.interest)} · Including fees {money(l.cost)} · Last payment {l.last}</p>
        <div className="data-block" tabIndex={0}><table><caption>{l.name} schedule</caption><tbody>
          {l.schedule.map(([d,a])=><tr key={d}><th scope="row">{d}</th><td>{money(a)}</td></tr>)}
        </tbody></table></div></>}</article>)}
    </section>}
  </TaskDialog>
}

type Receipt={id:string;name:string;instrument_id:string;kind:string;state:string;target_revision:string}
type Offer={count:number;instalment:number;total:number;last_due:string}
export function ConvertPurchase({price,months,first,csrf,navigate}:Props&{price:number;months:number;first:string}){
  const [files,list]=useState<Receipt[]>([])
  const [offer,show]=useState<Offer>()
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const [saved,finish]=useState(false)
  useEffect(()=>{
    Promise.all([request<Receipt[]>('/documents'),request<{id:string;kind:string;archived:boolean}[]>('/instruments')])
      .then(([docs,items])=>list(docs.filter(d=>d.kind==='Receipt'&&d.state==='review'&&items.some(i=>i.id===d.instrument_id&&i.kind==='EMI purchase'&&!i.archived))))
      .catch(()=>fail(problem))
  },[])
  async function confirm(data:FormData){
    const doc=files.find(f=>f.id===data.get('receipt'))
    if(!doc)return
    wait(true);fail('')
    try{
      const result=await request<Offer>('/documents/'+doc.id+'/plan'+(offer?'?confirm=true':''),{
        method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
        body:JSON.stringify({target_revision:doc.target_revision,amount:price,first_due:first,months,
          percent:data.get('rate'),create_asset:data.get('asset'),expiry:data.get('expiry'),start:data.get('start'),
          down:optionalPaise(String(data.get('down')))??0})})
      if(offer){finish(true);window.dispatchEvent(new Event('records-changed'))}
      else show(result)
    }catch{show(undefined);fail('Check the receipt, amount, dates and existing loan schedule.')}
    finally{wait(false)}
  }
  if(saved)return <p role="status">Purchase saved. Open My money to see the asset and its financing.</p>
  return <section><h4>Record a financed purchase</h4>
    {error&&<p role="alert">{error}</p>}
    {!files.length?<p>Attach a receipt to an EMI purchase liability in <button onClick={()=>navigate('documents')}>Documents</button> to record financing.</p>:
    <form onChange={()=>show(undefined)} onSubmit={e=>{e.preventDefault();void confirm(new FormData(e.currentTarget))}}>
      <fieldset disabled={busy}>
        <legend>{money(price)} · {months} months starting {first}</legend>
        <label>Purchase receipt<select name="receipt" required><option value="">Select receipt</option>
          {files.map(f=><option key={f.id} value={f.id}>{f.name}</option>)}</select></label>
        <label>Asset name<input name="asset" required maxLength={80}/></label>
        <label>Purchase date<input name="start" type="date" required/></label>
        <label>Down payment in INR<input name="down" required inputMode="decimal"/></label>
        <label>Contract rate (%)<input name="rate" type="number" min="0" max="100" step="0.00001" required/></label>
        <label>Warranty expiry<input name="expiry" type="date" required/></label>
        {offer&&<p>Contract schedule · {offer.count} payments · EMI {money(offer.instalment)} · Last due {offer.last_due} · Total with down payment {money(offer.total)}. Record any separate fees in Entry.</p>}
        <button>{offer?'Confirm financed purchase':'Review financing'}</button>
      </fieldset>
    </form>}
  </section>
}
