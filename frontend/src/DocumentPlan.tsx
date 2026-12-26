import React,{useEffect,useState} from 'react'
import {ApiError,request,SessionError} from './api'
import {optionalPaise,paise} from './amount'
import {money} from './Dashboard'

export type Plan = {
  matches?:{id:string;card:string;label:string}[]
  label:string; instrument_id:string; kind:string; count:number; total:number; instalment:number; last_due:string|null; replaces:number
  terms:{start:string; expiry:string|null; bank:string|null; product:string|null; network:string|null; reference:string|null
    months:number|null; payment_months:number|null; frequency:string|null; cover:number|null; amount:number|null}
}
export const today = ()=>new Date().toISOString().slice(0,10)
const duration = (s:string)=>s ? parseInt(s)*(/year/i.test(s)?12:1) : ''
function endDate(start:string,months:number|''){
  if(!months || !start) return ''
  const d=new Date(start+'T00:00:00Z')
  if(!Number.isFinite(d.getTime()) || months>1200) return ''
  const day=d.getUTCDate()
  d.setUTCMonth(d.getUTCMonth()+months+1,0)
  d.setUTCDate(Math.min(day,d.getUTCDate()))
  return d.toISOString().slice(0,10)
}

export function Summary({plan:p}:{plan:Plan}){
  const t=p.terms
  return <div className="event">
    <strong>{p.label} · {p.kind} · {t.start}</strong>
    {t.reference && <p>Reference {t.reference}</p>}
    {t.bank && <p>{t.bank} · {t.product} {t.network} {t.amount && '· Balance '+money(t.amount)}</p>}
    {t.frequency && <p>Coverage {t.months} months {t.cover && '· '+money(t.cover)} · Pay {t.frequency} for {t.payment_months} months</p>}
    {p.count>0 && <p>{p.count} payments · Regular amount {money(p.instalment)} · Last due {p.last_due}</p>}
    {p.replaces>0 && <p>Replaces {p.replaces} future premiums.</p>}
    {p.total>0 && <p>Total including any down payment {money(p.total)}</p>}
    {t.expiry && <p>Warranty expires {t.expiry}</p>}
  </div>
}

export function DocumentPlan({kind,item,unique,revision,path,csrf,saved,expired}:{
  kind:string; item:{category:string;kind:string}; unique:(label:string)=>string;revision:string;path:string;csrf:string;saved:()=>void;expired:()=>void
}){
  const [preview,show]=useState<Plan>()
  const [error,fail]=useState('')
  const [busy,setBusy]=useState(false)
  const policy=kind==='Policy', receipt=kind==='Receipt', card=kind==='Card statement'
  const emi=receipt && item.category==='liability' && item.kind==='EMI purchase'
  const start=unique(card?'Statement date':'Start date')
  const amount=(label:string)=>unique(label).replace(/^(INR|Rs\.?)\s*/i,'')
  const frequency=unique('Frequency').toLowerCase().replace(/^(annual|yearly)$/,'annually')
  if((policy && item.category!=='insurance') || (receipt && !emi && item.category!=='bill') ||
      (card && (item.category!=='liability' || item.kind!=='Credit card')))
    return <p>Move this file below to {policy?'an insurance record':card?'a credit card':'a Shopping bill for a paid expense or an EMI purchase liability'} to review a plan.</p>
  async function submit(data:FormData){
    const read=(key:string)=>String(data.get(key)||'').trim()
    setBusy(true);fail('')
    try {
      const body={target_revision:revision,start:read('start'),reference:read('reference')||null,
        insured:read('insured')||null,clause:read('clause')||null,page:Number(read('page'))||null,
        match:read('match')||null,create_asset:read('asset')||null,
        expiry:read('expiry')||null,amount:optionalPaise(read('amount')),
        ...(card && {bank:read('bank'),product:read('product'),network:read('network')||null}),
        ...((policy||emi) && {months:Number(read('months')),first_due:read('first')}),
        ...(policy && {frequency:read('frequency'),payment_months:Number(read('term')),cover:optionalPaise(read('cover'))}),
        ...(emi && {percent:read('rate'),down:paise(read('down')||'0')})}
      const result=await request<Plan>(path+'/plan'+(preview?'?confirm=true':''),{method:'POST',
        headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)})
      if(preview) saved()
      else show(result)
    } catch(e){
      if(e instanceof SessionError) return expired()
      show(undefined)
      fail(e instanceof ApiError ? e.status===409?'Check for existing payments or an earlier import. Refresh before retrying.':'Check dates, payment amounts and terms against the original.' : String(e))
    } finally {setBusy(false)}
  }
  return <form onChange={e=>{if(e.target.getAttribute("name")!=="match")show(undefined)}} onSubmit={e=>{e.preventDefault();void submit(new FormData(e.currentTarget))}}>
    <h3>{policy?'Premium schedule':card?'Card details':emi?'Finance this purchase':receipt?'Record a paid expense':'Track warranty'}</h3>
    <p>Check against the original. Only confirmed amounts affect your finances and any shared totals.</p>
    <fieldset disabled={busy}>
      <label>{policy?'Policy start':card?'Statement date':'Purchase date'}<input name="start" type="date" required max={policy?undefined:today()} defaultValue={start}/></label>
      {card ? <>
        <p>Enter public product names only. Leave out card numbers and personal details.</p>
        <label>Bank<input name="bank" required defaultValue={unique('Bank')}/></label>
        <label>Card type or product<input name="product" required defaultValue={unique('Card product')}/></label>
        <label>Network<input name="network" defaultValue={unique('Network')}/></label>
      </> : <label>Reference (optional)<input name="reference" defaultValue={unique('Reference')}/></label>}
      {(receipt||policy||card) && <label>{policy?'Premium per payment':card?'Outstanding balance (optional)':'Purchase price'} in INR
        <input name="amount" inputMode="decimal" required={!card} defaultValue={amount(policy?'Premium':card?'Balance':'Total')|| (policy?amount('EMI'):'')}/></label>}
      {policy && <>
        <p>For overlap checks, enter all three optional evidence fields.</p>
        <label>Insured person<input name="insured"/></label>
        <label>Coverage or exclusion clause from file<input name="clause" maxLength={400}/></label>
        <label>Clause page<input type="number" min="1" max="30" name="page"/></label>
        <label>Premium frequency<select required name="frequency" defaultValue={frequency}>
          <option value="">Choose frequency</option><option value="monthly">Monthly</option>
          <option value="quarterly">Quarterly</option><option value="annually">Annually</option>
        </select></label>
        <label>Sum insured in INR (optional)<input name="cover" inputMode="decimal" defaultValue={amount('Sum assured')}/></label>
        <label>Payment term from start (months)<input type="number" required name="term" min="1" max="600" defaultValue={duration(unique('Payment term'))}/></label>
      </>}
      {emi && <>
        <p>Only the down payment is spent now. Check the calculated EMI against your lender’s offer.</p>
        <label>Create linked asset (optional name)<input name="asset" maxLength={80}/></label>
        <label>Down payment in INR<input name="down" defaultValue={amount('Down payment')||'0'}/></label>
        <label>Annual interest (%)<input type="number" required min="0" max="100" step="0.00001" name="rate" defaultValue={unique('Interest rate').replace('%','').trim()}/></label>
      </>}
      {(policy||emi) && <>
        <label>{policy?'Policy coverage':'EMI tenure'} (months)<input name="months" type="number" required min="1" max="600" defaultValue={duration(unique('Policy term')||unique('Tenure'))}/></label>
        <label>First unpaid due date<input name="first" type="date" min={emi?today():undefined} required defaultValue={unique('First due')}/></label>
      </>}
      {(receipt||kind==='Warranty') && <label>Warranty expiry {receipt?'(optional)':''}
        <input type="date" name="expiry" required={!receipt} defaultValue={unique('Warranty expiry')||endDate(start,duration(unique('Warranty term')))}/></label>}
      {error && <p role="alert">{error}</p>}
      {!!preview?.matches?.length&&<label>Existing card payment<select name="match" required>
        <option value="">Choose a payment or leave pending</option>
        {preview.matches.map(m=><option value={m.id} key={m.id}>{m.card} · {m.label} · {m.id.slice(-6)}</option>)}
      </select></label>}
      {preview && <Summary plan={preview}/>}
      <button>{preview?'Confirm plan':'Preview plan'}</button>
    </fieldset>
  </form>
}

export function Warranties({navigate,all=false}:{navigate:(page:string)=>void;all?:boolean}){
  const [plans,set]=useState<Plan[]>([])
  const [error,fail]=useState(false)
  useEffect(()=>{
    let controller=new AbortController()
    function reload(){
      controller.abort()
      controller=new AbortController()
      const {signal}=controller
      request<Plan[]>('/documents/plans',{signal}).then(p=>{if(!signal.aborted){set(p);fail(false)}})
        .catch(()=>{if(!signal.aborted)fail(true)})
    }
    reload()
    window.addEventListener('records-changed',reload)
    window.addEventListener('focus',reload)
    return ()=>{controller.abort();window.removeEventListener('records-changed',reload);window.removeEventListener('focus',reload)}
  },[])
  const rows=plans.flatMap(p=>{
    const expiry=p.terms.expiry
    if(!expiry) return []
    const days=(Date.parse(expiry)-Date.parse(today()))/86400000
    return all || (days>=-7 && days<=30)?[{p,days,expiry}]:[]
  }).sort((a,b)=>a.days-b.days)
  if(error) return <p role="alert">Warranty reminders unavailable. Refresh to retry.</p>
  return rows.length?<article className="panel"><h3>Warranty reminders</h3>
    {rows.map(({p,days,expiry},i)=><p key={i}><button className="link" onClick={()=>navigate('documents:'+p.instrument_id)}>{p.label}</button>
      {' · '+(days<0?'Expired':days===0?'Expires today':'Expires in '+days+' days')+' · '+expiry}</p>)}</article>:null
}
