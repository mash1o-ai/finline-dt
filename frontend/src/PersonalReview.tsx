import React,{useContext,useState} from 'react'
import {ApiError,request,SessionError} from './api'
import {AI} from './DocumentAI'
import {money,type CashFlow} from './Dashboard'
import {TaskDialog} from './TaskDialog'
import {paise} from './amount'

export type Recurring={id?:string;label:string;kind:string;frequency?:string;starts_on?:string;next_due:string|null;due_paise:number;gross_paise?:number|null}
type Props={months:CashFlow[];today:string;horizon:string;plans:Recurring[];csrf:string;navigate:(page:string)=>void;expired:()=>void;reload:()=>void}
export type Story={title:string;url:string;publisher:string;date_published:string}
type Topic='audit'|'trip'|'emi'|'news'|'offer'
const topics:Record<Topic,string>={audit:'Budget review',trip:'Plan a trip',emi:'New EMI',news:'India finance news',offer:'Compare plans'}
type Result={facts:{low_paise?:number;revised_low_paise:number;closing_paise:number;revised_closing_paise:number;extra_paise?:number;total_commitment_paise:number;annual_saving_paise?:number;annual_current_paise:number;annual_offer_paise:number;debt_due_paise:number;recurring_bills_due_paise:number;incomplete:boolean;investments?:number;through:string};tips:string[];perspectives:Record<string,string>}
const field=(data:FormData,key:string)=>String(data.get(key)??'').trim()
const services=['OTT subscription','Mobile recharge','Gadget recharge','Broadband','Subscription']

export function PersonalReview(props:Props){
  const {months,plans,today,horizon,navigate,csrf,reload,expired}=props
  const [period,setPeriod]=useState('')
  const month=months.find(m=>m.month===period)??months[months.length-1]
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const headers={'X-CSRF-Token':csrf,'Content-Type':'application/json'}
  const total=(debt:boolean)=>plans.filter(p=>(!p.id)===debt).reduce((sum,p)=>sum+p.due_paise,0)
  async function change(url:string,body?:object,form?:HTMLFormElement){
    wait(true);fail('')
    try{
      await request(url,{method:'POST',headers,body:body?JSON.stringify(body):undefined})
      form?.closest('dialog')?.close()
      reload()
    }catch(e){
      if(e instanceof SessionError)return expired()
      fail(e instanceof ApiError&&e.status===409?'An active plan already has that name. Check your plans first.':'Check the amount, date and plan name.')
    }finally{wait(false)}
  }
  const split=Object.entries(month.outflow_breakdown).sort((a,b)=>b[1]-a[1])
  return <div className="review-home">
    <article className="panel">
      <div className="heading"><h3>Income & expenses</h3>
        <select aria-label="Report month" value={month.month} onChange={e=>setPeriod(e.target.value)}>
          {[...months].reverse().map(m=><option key={m.month}>{m.month}</option>)}
        </select>
      </div>
      <div className="flow-strip">{[['Income',month.income_paise],['Money out',month.outflows_paise],['Left over',month.surplus_paise]].map(([title,value])=>
        <div key={title}><span>{title}</span><strong>{month.recorded_count?money(Number(value)):'—'}</strong></div>)}</div>
      {month.recorded_count?<><p>Earned {money(month.income_paise-month.passive_paise)} · Passive {money(month.passive_paise)}</p>
        {split.map(([label,value])=><div className="flow-bar" key={label}><span>{label.replaceAll('_',' ')}</span>
          <meter aria-label={label} min={0} max={month.outflows_paise||1} value={value}/><strong>{money(value)}</strong></div>)}
        <p>Recorded payments include investment contributions and debt payments. Transfers are excluded.</p>
        {!!month.unknown_payout_splits&&<p>Income excludes payouts with an unknown interest split.</p>}</>:<p>No recorded cash activity this month.</p>}
      <button className="link" onClick={()=>navigate('reports')}>Compare months</button>
    </article>
    <article className="panel">
      <h3>EMIs & recurring expenses</h3>
      <p>Remaining over {horizon} days, including overdue amounts</p>
      <div className="flow-strip"><div>Loans & cards<strong>{money(total(true))}</strong></div><div>Recurring bills<strong>{money(total(false))}</strong></div></div>
      {plans.length>0&&<div className="plan-list">{plans.map((p,i)=><div className="plan-row" key={p.id??i}>
        <div><strong>{p.label}</strong><small>{p.kind} {p.frequency&&'· '+p.frequency} {p.id&&'· '+money(p.gross_paise??null)}</small>
        <small>{p.next_due?'Due '+p.next_due:'No priced payment in this window'}</small></div>
        <div><strong>{money(p.due_paise)}</strong>{p.id&&<button className="link" disabled={busy} aria-label={'Stop tracking '+p.label} onClick={()=>{
          if(window.confirm('Stop future entries for '+p.label+' after today? This does not cancel the service or its automatic payments.'))void change('/commitments/'+p.id+'/close')
        }}>Stop tracking</button>}</div>
      </div>)}</div>}
      {error&&<p role="alert">{error}</p>}
      <TaskDialog title="Add subscription or recharge" error={error} onActive={()=>fail('')}>
        <form onSubmit={e=>{
          e.preventDefault()
          const form=e.currentTarget,data=new FormData(form)
          try{
            void change('/assistant/subscriptions',{label:field(data,'label'),kind:field(data,'kind'),frequency:field(data,'frequency'),starts_on:field(data,'starts_on'),amount_paise:paise(field(data,'amount'))},form)
          }catch{fail('Enter a valid amount in INR.')}
        }}>
          <label>Service name<input name="label" placeholder="Streaming or mobile plan" required maxLength={80}/></label>
          <label>Service type<select name="kind">{services.map(s=><option key={s}>{s}</option>)}</select></label>
          <label>Price per renewal in INR<input name="amount" inputMode="decimal" required/></label>
          <label>Renews<select name="frequency"><option value="monthly">Monthly</option><option value="weekly">Weekly</option><option value="yearly">Yearly</option></select></label>
          <label>Next renewal<input name="starts_on" min={today} type="date" required/></label>
          <p>Creates a private bill and calendar schedule. No purchase or payment is made.</p>
          <button disabled={busy}>Save recurring bill</button>
        </form>
      </TaskDialog>
      <button className="link" onClick={()=>navigate('loans')}>Manage EMIs</button>
    </article>
    <article className="panel impact-tools">
      <h3>How could this affect my plans?</h3>
      <p>Explore the next 90 days without changing your records. Choose a topic when you’re ready.</p>
      {(Object.keys(topics) as Topic[]).map(topic=><TaskDialog key={topic} title={topics[topic]}>
        <Planner {...props} topic={topic}/>
      </TaskDialog>)}
    </article>
  </div>
}

export function Planner({topic,plans,today,csrf,expired,initialHeadline=''}:Pick<Props,'plans'|'today'|'csrf'|'expired'>&{topic:Topic;initialHeadline?:string}){
  const {config,review:share}=useContext(AI)
  const [result,show]=useState<Result>()
  const [last,remember]=useState<object>()
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const [stories,feed]=useState<Story[]>()
  const [headline,pick]=useState(initialHeadline)
  const headers={'X-CSRF-Token':csrf,'Content-Type':'application/json'}
  const until=new Date(Date.parse(today)+90*86400000).toISOString().slice(0,10)
  const bills=plans.filter(p=>p.id&&p.gross_paise)
  async function run(fn:()=>Promise<void>){
    wait(true);fail('')
    try{await fn()}catch(e){
      if(e instanceof SessionError)return expired()
      fail('Check the details or try again later. Your plan has not changed.')
    }finally{wait(false)}
  }
  function review(body:object,hosted=false){
    void run(async()=>{
      const path='/assistant/impact-preview'
      const data=hosted&&config?await share<Result>(path,body,config,true):
        await request<Result>(path,{method:'POST',headers,body:JSON.stringify({...body,provider:null})})
      if(!data)return
      remember(body);show(data)
    })
  }
  const facts=result?.facts
  return <>
    {(topic==='news'||topic==='offer')&&<>
      <p>{topic==='news'?'Check recent Indian finance headlines from RBI, Economic Times and Google News.':'Look for streaming bundles and recharge offers, including Amazon Prime, Flipkart and telecom plans. Verify prices and eligibility on the seller’s site.'} Only a public feed query is sent.</p>
      <button disabled={busy} onClick={()=>void run(async()=>feed(await request<Story[]>('/assistant/india-news-preview?offers='+String(topic==='offer'),{method:'POST',headers})))}>
        {topic==='offer'?'Look up India offers':'Load India headlines'}</button>
      {topic==='offer'&&<p><a href="https://www.amazon.in/prime" target="_blank" rel="noreferrer">Amazon Prime</a> · <a href="https://www.flipkart.com/" target="_blank" rel="noreferrer">Flipkart</a></p>}
      {stories&&!stories.length&&<p>No recent results available. You can still enter details below.</p>}
      {stories?.map(s=><div className="plan-row" key={s.url}>
        <div><a href={s.url} target="_blank" rel="noreferrer">{s.title}</a><small>{s.publisher} · {s.date_published}</small></div>
        <button disabled={busy} onClick={()=>{pick(s.title);show(undefined)}}>Use story</button></div>)}
    </>}
    <form onChange={()=>show(undefined)} onSubmit={e=>{
      e.preventDefault()
      const d=new FormData(e.currentTarget)
      try{review({topic,headline,amount_paise:d.has('amount')?paise(field(d,'amount')):null,
        subscription_id:field(d,'subscription')||null,starts_on:field(d,'start')||null,months:Number(field(d,'months')||1)})}
      catch{fail('Check the amount in INR.')}
    }}>
      <fieldset disabled={busy}>
        {(topic==='news'||topic==='offer')&&<label>{topic==='news'?'Headline to review':'Offer headline (optional)'}
          <textarea maxLength={250} value={headline} required={topic==='news'} onChange={e=>pick(e.target.value)}/></label>}
        {topic==='offer'&&<>
          {!bills.length&&<p>Add a priced recurring bill first to compare alternatives.</p>}
          <label>Current plan<select name="subscription" required>{bills.map(p=><option key={p.id} value={p.id}>{p.label} · {money(p.gross_paise??null)} {p.frequency}</option>)}</select></label>
          <label>Verified alternative total for one year in INR<input required inputMode="decimal" name="amount"/></label>
          <p>Compare equivalent coverage including taxes and any joining or renewal charges. Weekly plans assume 52 renewals.</p>
        </>}
        {(topic==='trip'||topic==='emi')&&<>
          <label>{topic==='trip'?'Trip budget in INR':'Monthly EMI in INR'}<input name="amount" required inputMode="decimal"/></label>
          <label>{topic==='trip'?'Payment date':'First EMI date'}<input name="start" type="date" required min={today} max={until}/></label>
          {topic==='emi'&&<label>Number of instalments<input name="months" type="number" min="1" max="600" defaultValue="12" required/></label>}
        </>}
        <button disabled={topic==='offer'&&!bills.length}>Check impact locally</button>
      </fieldset>
    </form>
    {busy&&<p role="status">Reviewing your plan…</p>}
    {error&&<p role="alert">{error}</p>}
    {result&&facts&&last&&<section className="impact-result" aria-label="Personal impact">
      <h3>Through {facts.through}</h3>
      <p>Scheduled debt payments {money(facts.debt_due_paise)} · Recurring bills {money(facts.recurring_bills_due_paise)}</p>
      {facts.extra_paise!==undefined&&<p>Added in this window {money(facts.extra_paise)} · Full commitment {money(facts.total_commitment_paise)}</p>}
      {facts.low_paise!==undefined&&<p>Lowest available cash {money(facts.low_paise)}{facts.extra_paise!==undefined&&' → '+money(facts.revised_low_paise)}<br/>
        Closing cash {money(facts.closing_paise)}{facts.extra_paise!==undefined&&' → '+money(facts.revised_closing_paise)}</p>}
      {facts.annual_saving_paise!==undefined&&<p>Annual cost {money(facts.annual_current_paise)} → {money(facts.annual_offer_paise)} · {facts.annual_saving_paise>=0?'Potential savings':'Additional cost'} {money(Math.abs(facts.annual_saving_paise))}</p>}
      {facts.investments!==undefined&&<p>Recorded investments to consider · {facts.investments}</p>}
      {facts.incomplete&&<p>Some inputs are missing. Treat this as a partial estimate.</p>}
      {result.tips.map(t=><p key={t}>{t}</p>)}
      {Object.entries(result.perspectives).map(([role,text])=><div key={role}><h4>{role}</h4><p>{text}</p></div>)}
      {config?<><p>Optional · send the financial summary, activity totals, counts, dates and any headline to {config.provider} for two separate AI reviews. Charges may apply. Review suggestions before acting.</p>
        <button disabled={busy} onClick={()=>review(last,true)}>Share once for two perspectives</button></>:<p>For optional AI perspectives, configure a provider in Account and data.</p>}
    </section>}
  </>
}
