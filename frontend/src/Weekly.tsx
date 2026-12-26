import {Findings,ConvertPurchase} from './Planning'
import React,{useEffect,useState} from 'react'
import {request} from './api'
import {money} from './Dashboard'
import {post} from './GuidedEntry'
import {optionalPaise,paise} from './amount'

type Report={
  as_of:string;baseline:string;months:number|null;starting_cash_paise:number|null;recorded_change_paise:number
  first_gap:{date:string;amount_paise:number}|null
  missing_inputs:{label:string}[]
  opening_observations:{id:string;label:string;date:string;paise:number}[]
  recent:{instrument:string;day:string;label:string;amount:number}[]
  warranty:{instrument_id:string;label:string;terms:{expiry:string}}[]
  maturities:{id:string;label:string;matures_on:string}[]
  series:{date:string;events:{id:string;instrument_id:string;kind:string;label:string;cash_paise:number;certainty:string}[]}[]
}
type Result={best:string|null;options:{name:string;cost:number|null;breach:string|null;delay:number|null;payments:[string,number][]}[]}
type Props={csrf:string;navigate:(next:string)=>void}

export function Weekly({csrf,navigate}:Props){
  const [report,show]=useState<Report>()
  const [error,fail]=useState('')
  const [planning,plan]=useState(false)
  const [reserve,setReserve]=useState('0')
  const [essentials,setEssentials]=useState('')
  const [terms,setTerms]=useState<{price:number;first:string;months:number}>()
  const [result,compare]=useState<Result>()
  const [busy,wait]=useState(false)
  async function load(){
    wait(true);fail('');compare(undefined)
    try{
      const monthly=optionalPaise(essentials)
      show(await request<Report>('/guidance/weekly'+(monthly?'?essentials='+monthly:'')))
    }catch{fail('Check the monthly amount and refresh your review.')}
    finally{wait(false)}
  }
  useEffect(()=>{void load()},[])
  async function calculate(form:FormData){
    wait(true);fail('');compare(undefined)
    try{
      const field=(name:string)=>String(form.get(name)??'')
      setTerms({price:paise(field('price')),first:field('first_due'),months:Number(field('months'))})
      compare(await post<Result>('purchase',csrf,{baseline:report?.baseline,reserve:paise(reserve),
        price:paise(field('price')),card_due:field('card_due'),card_fee:optionalPaise(field('card_fee')),
        cashback:optionalPaise(field('cashback'))??0,reward_on:field('reward_on')||null,verified:form.has('verified'),
        first_due:field('first_due'),months:Number(field('months')),emi:paise(field('emi')),emi_fee:optionalPaise(field('emi_fee')),
        goal:optionalPaise(field('goal'))??0,saving:paise(field('saving'))}))
    }catch{fail('Refresh if balances changed. Check that all dates and savings fit within one year and verify cashback.')}
    finally{wait(false)}
  }
  const source=(id:string,label:string)=><button className="link" onClick={()=>navigate('inventory:'+id)}>{label}</button>
  const gap=report?.first_gap
  return <>
    <label>Monthly essentials in INR<input inputMode="decimal" value={essentials} disabled={busy} onChange={e=>{setEssentials(e.target.value);show(undefined);plan(false)}}/></label>
    <button onClick={load} disabled={busy}>Refresh weekly review</button>
    {error&&<p role="alert">{error}</p>}
    {report&&<>
      <h3>Cash on {report.as_of} · {money(report.starting_cash_paise)}</h3>
      <p>{report.months===null?'Add current account balances and monthly essentials above zero to calculate cover.':report.months+' months of essentials covered'}</p>
      {report.opening_observations.map(a=><p key={a.id}>{source(a.id,a.label)} · {a.date} · {money(a.paise)}</p>)}
      <p>Settled since observations · {money(report.recorded_change_paise)}</p>
      <Findings csrf={csrf} navigate={navigate}/>
      <h3>Last seven days</h3>
      {!report.recent.length&&<p>No recorded movements.</p>}
      {report.recent.map((r,i)=><p key={i}>{r.day} · {source(r.instrument,r.label)} · {money(r.amount)}</p>)}
      <h3>Next 90 days</h3>
      {report.maturities.map(m=><p key={m.id}>{source(m.id,m.label)} matures {m.matures_on}</p>)}
      {report.warranty.map((w,i)=><p key={i}><button className="link" onClick={()=>navigate('documents:'+w.instrument_id)}>{w.label}</button> warranty expires {w.terms.expiry}</p>)}
      <h3>Year ahead</h3>
      {!!report.missing_inputs.length&&<p>Partial forecast · {report.missing_inputs.map(r=>r.label).join(', ')}</p>}
      {report.starting_cash_paise===null?<p>Cannot determine a shortfall without starting cash.</p>:gap?<p>First projected shortfall · {money(gap.amount_paise)} on {gap.date}</p>:<p>No shortfall identified from available figures.</p>}
      <div className="data-block" tabIndex={0}>{report.series.flatMap(d=>d.events.filter(e=>e.kind==='fd_maturity'||!gap||d.date<=gap.date).map(e=>
        <p key={e.id}>{d.date} · {source(e.instrument_id,e.label)} · {money(e.cash_paise)} · {e.certainty}</p>))}</div>
      <label>Minimum cash reserve in INR<input value={reserve} disabled={busy} onChange={e=>{setReserve(e.target.value);compare(undefined)}}/></label>
      {!planning?<button onClick={()=>plan(true)}>Compare a purchase</button>:<>
        <form onChange={()=>compare(undefined)} onSubmit={e=>{e.preventDefault();void calculate(new FormData(e.currentTarget))}}>
          <h3>Purchase on {report.as_of}</h3>
          <p>Enter INR amounts. Enter 0 if there is no fee. Blank fees keep costs uncertain. Savings come from available cash.</p>
          <fieldset disabled={busy}>
            <label>Purchase price<input name="price" required inputMode="decimal"/></label>
            <label>Card payment date<input type="date" name="card_due" required min={report.as_of}/></label>
            <label>Card fee today<input name="card_fee" inputMode="decimal"/></label>
            <label>Cashback<input name="cashback" inputMode="decimal"/></label>
            <label>Reward date<input name="reward_on" type="date" min={report.as_of}/></label>
            <label><input name="verified" type="checkbox"/> I verified the cashback terms</label>
            <label>First EMI date<input name="first_due" type="date" required min={report.as_of}/></label>
            <label>Monthly EMI<input name="emi" required inputMode="decimal"/></label>
            <label>Number of instalments<input name="months" type="number" min="1" max="12" defaultValue="12" required/></label>
            <label>EMI fee today<input name="emi_fee" inputMode="decimal"/></label>
            <label>Monthly savings<input name="saving" required inputMode="decimal"/></label>
            <label>Optional year-end goal<input name="goal" inputMode="decimal"/></label>
          </fieldset>
          <button disabled={busy}>Calculate alternatives</button>
        </form>
        {result&&<section aria-live="polite">
          <p>{result.best?'Lowest cost within reserve · '+result.best:'No ranking. Check fees, missing inputs and reserve limits.'}</p>
          {result.options.map(r=><article key={r.name}><h4>{r.name} · {money(r.cost)}</h4>
            <p>{r.breach?'Below reserve on '+r.breach:'No breach identified from known inputs'}{r.delay!==null&&' · Extra months to goal '+r.delay}</p>
            {r.payments.map(([day,value],i)=><p key={i}>{day} · {money(value)}</p>)}
          </article>)}
        </section>}
        {result&&terms&&<ConvertPurchase {...terms} csrf={csrf} navigate={navigate}/>}
        <button disabled={busy} onClick={()=>{plan(false);compare(undefined);fail('')}}>Discard comparison</button>
      </>}
    </>}
  </>
}
