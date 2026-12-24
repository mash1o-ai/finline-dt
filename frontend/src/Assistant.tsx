import React,{useState} from 'react'
import {request} from './api'
import {money} from './Dashboard'
import {paise} from './amount'

type Input={label:string;due_on:string;cash_paise:number;certainty:string;received_paise:number;eligible_pledged_paise:number;projected_gap_paise:number}
type Answer={duplicates:string[];as_of:string;starting_paise:number|null;gap_date:string|null;gap_paise:number|null;inputs:Input[];missing:string[]}
type Fact={label:string;category:string;kind:string;matures_on:string|null;amount_paise:number|null}
export function Explain({family,horizon,items=[]}:{family?:string;horizon:string;items?:Fact[]}){
  const [answer,set]=useState<Answer>()
  const [error,fail]=useState(false)
  const debts=items.filter(i=>i.category==='liability' && i.amount_paise!==0)
  const dates=debts.map(d=>d.matures_on||'').sort()
  return <details className="panel">
    <summary>{family?'Ask about shared funding':'Ask about my forecast'}</summary>
    <p>{family?'Family · Only shared bills and declared contributions. Private income stays hidden.':'Individual · Calculated from your dated records.'}</p>
    <button onClick={async()=>{
      fail(false);set(undefined)
      try{set(await request<Answer>('/assistant/explain?horizon_days='+horizon+(family?'&family_id='+encodeURIComponent(family):'')))}
      catch{fail(true)}
    }}>Will I have a shortfall?</button>
    {error && <p role="alert">Could not verify the current scope. Reload this view.</p>}
    {answer && <div aria-live="polite">
      <p>As of {answer.as_of} · Next {horizon} days</p>
      <strong>{answer.gap_date?money(answer.gap_paise)+' short on '+answer.gap_date:
        answer.missing.length?'Insufficient information to rule out a gap.':'No projected shortfall.'}</strong>
      {!family && <p>Starting cash {money(answer.starting_paise)}. Includes estimated receipts and scheduled payments.</p>}
      {answer.inputs.map((i,n)=><p key={n}>{i.due_on} · {i.label} · {family?
        'Received '+money(i.received_paise)+' · Eligible promises '+money(i.eligible_pledged_paise)+' · Gap '+money(i.projected_gap_paise):
        money(i.cash_paise)+' · '+i.certainty}</p>)}
      {answer.missing.map((m,i)=><p key={i}>Check · {m}</p>)}
    </div>}
    {!family && <>
      <details><summary>When could my debts end?</summary>
        {debts.map((d,i)=><p key={i}>{d.label} · {money(d.amount_paise)} · {d.matures_on||'Closure date missing'}</p>)}
        <p>{!debts.length?'No open debts recorded.':debts.some(d=>!d.matures_on || d.amount_paise===null)?
          'Check missing balances and closure dates before estimating.':'Last recorded closure '+dates.at(-1)+'. Assumes payments stay on schedule and no new borrowing.'}</p>
      </details>
      {items.filter(i=>i.category==='investment' && i.matures_on && i.matures_on>=new Date().toISOString().slice(0,10)).map((i,n)=>
        <p key={n}>Recorded maturity · {i.label} · {i.matures_on}</p>)}
      {answer?.duplicates.map((i,n)=><p key={n}>Possible duplicate subscription · {i}. Check both records.</p>)}
    </>}
  </details>
}

type Feed={available:boolean;stories:{reason:string;article:{publisher:string;headline:string;published:string;url:string}}[]}
export function News({category}:{category:string}){
  const [feed,set]=useState<Feed>()
  return <details className="panel" onToggle={e=>{
    if(e.currentTarget.open)request<Feed>('/assistant/news?category='+category).then(set).catch(()=>set({available:false,stories:[]}))
  }}>
    <summary>News for my {category==='investment'?'investments':'liabilities'}</summary>
    <p>Matched locally. Headlines never change your records. Links open the publisher’s website.</p>
    {!feed?'Checking local feed…':!feed.available?'News feed unavailable.':!feed.stories.length?'No matching stories.':
      feed.stories.map(({article:a,reason})=><article key={a.url}>
        <a href={a.url} target="_blank" rel="noreferrer">{a.headline}</a>
        <p>{a.publisher} · {a.published} · Matched {reason}</p>
      </article>)}
  </details>
}

type Result={evidence:{model:string;summary:string;citations:{id:string;page:number;text:string}[]};missing:string[]
  fee_paise:number|null;retain_minimum:number|null;prepay_minimum:number|null;retain_meets:boolean|null;prepay_meets:boolean|null}
export function Advisor({path,csrf,profile,revision}:{path:string;csrf:string;profile:string;revision:string}){
  const [result,set]=useState<Result>()
  const [error,fail]=useState('')
  const [busy,wait]=useState(false)
  return <details><summary>Can I prepay and keep my cash buffer?</summary>
    <p>Individual · Compare the next 30 days using this statement and your personal forecast. Assume a payment today and unchanged EMIs. No interest savings are assumed.</p>
    <form onChange={()=>{set(undefined);fail('')}} onSubmit={async e=>{
      e.preventDefault()
      const data=new FormData(e.currentTarget)
      set(undefined);fail('');wait(true)
      try{
        const prepay_paise=paise(String(data.get('prepay'))),buffer_paise=paise(String(data.get('buffer')))
        set(await request<Result>('/assistant'+path+'/compare',{method:'POST',
          headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
          body:JSON.stringify({prepay_paise,buffer_paise,profile_id:profile,revision,allow_once:true})}))
      }catch{fail('Check positive amounts, current document access and the active offline profile.')}
      finally{wait(false)}
    }}>
      <fieldset disabled={busy}>
        <label>Prepayment in INR<input required inputMode="decimal" name="prepay"/></label>
        <label>Minimum cash buffer in INR<input required inputMode="decimal" name="buffer" defaultValue="50000"/></label>
        <button>Allow once and compare</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <div aria-live="polite">
      <p>{result.evidence.model} · Statement evidence · Verify against the original</p>
      {result.evidence.citations.map(c=><blockquote key={c.id}>Page {c.page} · {c.text}</blockquote>)}
      {result.missing.length?<p>Cannot compare yet. Check {result.missing.join(' · ')}</p>:<>
        <p>Estimated fee {money(result.fee_paise)}</p>
        <p>Keep cash · Lowest {money(result.retain_minimum)} · {result.retain_meets?'Meets buffer':'Below buffer'}</p>
        <p>Prepay · Lowest {money(result.prepay_minimum)} · {result.prepay_meets?'Meets buffer':'Below buffer'}</p>
      </>}
    </div>}
  </details>
}
