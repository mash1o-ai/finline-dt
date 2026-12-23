import React,{useState,useEffect} from 'react'
import {money} from './Dashboard'
import {paise} from './amount'
import {type Plan,today} from './DocumentPlan'
import {request,SessionError} from './api'

type Offer={instrument_id:string;name:string;source:string;ends:string;category:string;kind:string;per_100:number;cap:number;minimum:number;fee:number;point_paise:number;emi:boolean}
type Result={offer:{name:string;source:string;ends:string};label:string;saving:number;cost:number}
export function CardPlanner({plans,csrf,expired}:{plans:Plan[];csrf:string;expired:()=>void}){
  const cards=Array.from(new Map(plans.filter(p=>p.kind==='Card statement').sort((a,b)=>a.terms.start.localeCompare(b.terms.start)).map(p=>[p.instrument_id,p])).values())
  const [id,choose]=useState('')
  const [points,toggle]=useState(false)
  const [result,show]=useState<Result[]>()
  const [links,setLinks]=useState<{title:string;url:string}[]>()
  const [message,say]=useState('')
  const [busy,setBusy]=useState(false)
  const card=cards.find(p=>p.instrument_id===id)||cards[0]
  const [offers,setOffers]=useState<Offer[]>([])
  useEffect(()=>{
    if(!card) return
    const controller=new AbortController()
    request<Offer[]>('/documents/offers',{signal:controller.signal}).then(setOffers).catch(()=>{
      if(!controller.signal.aborted) say('Saved offers unavailable. Refresh to retry.')
    })
    return ()=>controller.abort()
  },[plans])
  if(!card) return null
  const query=[card.terms.bank,card.terms.product,card.terms.network].filter(Boolean).join(' ')
  async function search(){
    setBusy(true);setLinks(undefined);say('')
    try{
      setLinks(await request<{title:string;url:string}[]>('/documents/offers/search',{method:'POST',
        headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
        body:JSON.stringify({instrument_id:card.instrument_id,public_name:query,allow_once:true})}))
    }catch(e){
      if(e instanceof SessionError) return expired()
      say('In-app search unavailable. Use the Google link or consult the issuer directly.')
    }finally{setBusy(false)}
  }
  async function submit(data:FormData,save:boolean){
    const read=(key:string)=>String(data.get(key)||'').trim()
    setBusy(true);say('');show(undefined)
    try{
      const common={category:read('category'),emi:data.has('emi')}
      const body=save?{...common,instrument_id:card.instrument_id,name:read('name'),source:read('url'),
        starts:read('starts'),ends:read('ends'),minimum:paise(read('min')),cap:paise(read('cap')),fee:paise(read('fee')),
        kind:points?'points':'cashback',per_100:points?Number(read('rate')):paise(read('rate')),
        point_paise:points?paise(read('point')):1}:{...common,amount:paise(read('amount')),day:read('day')}
      const value=await request<Result[]|Offer>(save?'/documents/offers':'/documents/compare',{method:'POST',
        headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)})
      if(!Array.isArray(value)){
        setOffers(old=>[value,...old.filter(o=>o.instrument_id!==value.instrument_id || o.name!==value.name)])
        say('Offer saved. Compare a planned purchase below.')
      }
      else show(value)
    }catch(e){
      if(e instanceof SessionError) return expired()
      say('Check dates, amounts, reward rate and the issuer’s HTTPS link.')
    }finally{setBusy(false)}
  }
  return <details className="panel">
    <summary>Plan a purchase with card rewards</summary>
    <label>Card for offer search<select disabled={busy} value={card.instrument_id} onChange={e=>{setLinks(undefined);say("");choose(e.target.value)}}>
      {cards.map(c=><option key={c.instrument_id} value={c.instrument_id}>{c.label} · {c.terms.bank} {c.terms.product}</option>)}
    </select></label>
    <p>Only open the search if this public product name contains no personal details. Verify terms on the issuer’s website.</p>
    {/^[a-zA-Z .&+()-]+$/.test(query) && <>
      <button disabled={busy} onClick={search}>Search Brave once for {query} offers</button>
      <p>Requires a configured Brave Search key. Results are unverified.</p>
      {links?.map(l=><p key={l.url}><a target="_blank" rel="noreferrer" href={l.url}>{l.title} · {new URL(l.url).hostname}</a></p>)}
      {links?.length===0 && <p>No links found.</p>}
      <a href={'https://www.google.com/search?q='+encodeURIComponent(query+' official rewards cashback offers')} target="_blank" rel="noreferrer">Search Google for {query} offers ↗</a></>}
    {offers.filter(o=>o.instrument_id===card.instrument_id).map(o=><div key={o.name} className="event">
      <strong>{o.name} · {o.category}</strong>
      <p>{o.kind==='cashback'?o.per_100/100+'% cashback':o.per_100+' points per ₹100 at '+money(o.point_paise)+' each'}
        {' · Minimum '+money(o.minimum)+' · Cap '+money(o.cap)+' · Fees '+money(o.fee)}</p>
      <p>{o.emi?'Includes EMI':'Excludes EMI'} · <a href={o.source} target="_blank" rel="noreferrer">Issuer terms</a> through {o.ends}</p>
    </div>)}
    <details key={card.instrument_id}><summary>Save issuer terms</summary>
      <form onSubmit={e=>{e.preventDefault();void submit(new FormData(e.currentTarget),true)}}>
        <label>Offer name (reuse to update)<input name="name" required/></label>
        <label>Issuer terms URL<input type="url" pattern="https://.+" name="url" required/></label>
        <label>Eligible category or merchant (or All)<input name="category" required/></label>
        <label>Valid from<input name="starts" type="date" required/></label>
        <label>Valid through<input name="ends" type="date" required/></label>
        <label>Reward<select value={points?'points':'cashback'} onChange={e=>toggle(e.target.value==='points')}><option value="cashback">Cashback</option><option value="points">Points</option></select></label>
        <label>{points?'Whole points per ₹100':'Cashback (%)'}<input key={String(points)} name="rate" required/></label>
        {points && <label>Value per point in INR<input name="point" required/></label>}
        <label>Minimum spend in INR<input name="min" required defaultValue="0"/></label>
        <label>Remaining reward cap in INR<input name="cap" required/></label>
        <label>Fees in INR<input name="fee" required defaultValue="0"/></label>
        <label><input type="checkbox" name="emi"/>Eligible for EMI too</label>
        <button disabled={busy}>Save offer</button>
      </form>
    </details>
    <p role="status">{message}</p>
    <form onChange={()=>show(undefined)} onSubmit={e=>{e.preventDefault();void submit(new FormData(e.currentTarget),false)}}>
      <label>Planned spend in INR<input name="amount" required/></label>
      <label>Category or merchant as saved<input name="category" required/></label>
      <label>Planned date<input name="day" type="date" min={today()} defaultValue={today()} required/></label>
      <label><input type="checkbox" name="emi"/>Buying on EMI</label>
      <button disabled={busy}>Compare saved offers</button>
    </form>
    {result && <p>{result.length?'Ranked by estimated savings after fees.':'No eligible savings found.'} Check exclusions, credit available and financing costs separately. Offers are compared individually.</p>}
    {result?.map(r=><div className="event" key={JSON.stringify(r)}><strong>{r.label} · Save {money(r.saving)}</strong>
      <p>Estimated cost {money(r.cost)} · <a target="_blank" rel="noreferrer" href={r.offer.source}>{r.offer.name}</a> through {r.offer.ends}</p></div>)}
  </details>
}
