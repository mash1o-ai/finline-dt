import React, {useEffect,useRef,useState} from 'react'
import {ApiError,request,SessionError} from './api'
import {paise} from './amount'

type Inputs = {as_of:string; through:string; revision:string; sources:{id:string;label:string;first_due:string;count:number}[]}
type Point = {date:string; baseline_paise:number|null; scenario_paise:number|null; difference_paise:number; impact_paise:number}
type Gap = {date:string; amount_paise:number}|null
type Result = {
  series:Point[]; baseline_gap:Gap; first_gap:Gap
  baseline_minimum_paise:number|null; minimum_paise:number|null
  missing_inputs:{code:string;label:string}[]; rule_versions:{version:string}[]
}
const money = (n:number|null)=>n===null?'Unknown':(n/100).toLocaleString('en-IN',{style:'currency',currency:'INR'})
const gap = (g:Gap,low:number|null)=>g?money(g.amount_paise)+' on '+g.date:low===null?'Unknown':'None projected'

function Comparison({result,flags}:{result:Result;flags:Record<string,string>}) {
  const rows = result.series
  const first = rows[0], last = rows[rows.length-1]
  const high = Math.max(0,...rows.map(r=>r.baseline_paise??0))
  const low = Math.min(0,...rows.map(r=>r.scenario_paise??0))
  const y = (n:number)=>10+140*(high-n)/(high-low||1)
  const x = (r:Point)=>10+380*(Date.parse(r.date)-Date.parse(first.date))/(Date.parse(last.date)-Date.parse(first.date))
  const path = (key:'baseline_paise'|'scenario_paise')=>rows.map((r,i)=>
    (i?'H':'M')+x(r)+(i?' V':' ')+y(r[key]??0)).join(' ')
  return <section className="scenario-results" aria-label="Comparison results">
    <h3>Six-month cash comparison</h3>
    <p role="status">Change in closing cash {money(last.difference_paise)}</p>
    {result.missing_inputs.length>0 && <div><strong>Incomplete forecast · check these inputs</strong>
      <ul>{result.missing_inputs.map((m,i)=><li key={i}>{flags[m.code]??m.code} · {m.label}</li>)}</ul></div>}
    <div className="grid">
      {[{title:'Current plan',min:result.baseline_minimum_paise,short:result.baseline_gap,end:last.baseline_paise},
        {title:'What if',min:result.minimum_paise,short:result.first_gap,end:last.scenario_paise}].map(v=>
        <article className="panel" key={v.title}><h4>{v.title}</h4>
          <p>First shortfall · {gap(v.short,v.min)}</p><p>Lowest cash · {money(v.min)}</p>
          <p>Closing cash · {money(v.end)}</p></article>)}
    </div>
    {result.minimum_paise!==null && <figure style={{margin:'1rem 0'}}>
      <figcaption>Cash in INR · solid green for current plan, dashed purple for What if</figcaption>
      <svg viewBox="0 0 400 176" width="100%" role="img" aria-label="Cash over six months. Exact values in the table below.">
        <path d={'M10 '+y(0)+' H390'} stroke="#859399"/>
        <path d={path('baseline_paise')} stroke="#00675c" strokeWidth="4" fill="none"/>
        <path d={path('scenario_paise')} stroke="#7141a5" strokeDasharray="6 4" strokeWidth="3" fill="none"/>
        <text x="10" y="172" fill="currentColor">{first.date}</text>
        <text x="390" y="172" textAnchor="end" fill="currentColor">{last.date}</text>
      </svg>
    </figure>}
    <details><summary>View dated comparison</summary>
      <div className="forecast-table" tabIndex={0}><table>
        <caption>End-of-day cash in INR</caption>
        <thead><tr><th>Date</th><th>Current plan</th><th>What if</th><th>Difference</th></tr></thead>
        <tbody>{rows.map(r=><tr key={r.date}><th scope="row">{r.date}</th><td>{money(r.baseline_paise)}</td>
          <td>{money(r.scenario_paise)}</td><td>{money(r.difference_paise)}</td></tr>)}</tbody>
      </table></div>
    </details>
    <p>Includes estimated receipts. Existing repayments stay as scheduled. No additional growth or inflation assumed.</p>
    {result.rule_versions.length>0 && <p>Calculation versions · {result.rule_versions.map(r=>r.version).join(', ')}</p>}
  </section>
}

export function WhatIf({csrf,expired,flags}:{csrf:string;expired:()=>void;flags:Record<string,string>}) {
  const [open,setOpen] = useState(false)
  const [inputs,setInputs] = useState<Inputs>()
  const [pause,setPause] = useState(false)
  const [result,setResult] = useState<Result>()
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const [version,reload] = useState(0)
  const seq = useRef(0)
  useEffect(()=>{
    if (!open) return
    const controller = new AbortController()
    request<Inputs>('/scenarios/inputs',{signal:controller.signal}).then(setInputs).catch(e=>{
      if (!controller.signal.aborted) e instanceof SessionError?expired():setError('Close and reopen to retry.')
    })
    return ()=>{controller.abort();seq.current++}
  },[open,version])
  function clear(){
    seq.current++;setResult(undefined);setError('');setBusy(false)
  }
  async function run(form:FormData){
    if (!inputs) return
    clear()
    const ticket = seq.current
    setBusy(true)
    try {
      const change = pause?{kind:'income_interruption',source_id:form.get('source')}:
        {kind:'recurring_expense',amount_paise:paise(String(form.get('amount')))}
      const data = await request<Result>('/scenarios/compare',{method:'POST',
        headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
        body:JSON.stringify({...change,revision:inputs.revision,starts_on:form.get('start'),ends_on:form.get('end')})})
      if (seq.current===ticket) setResult(data)
    } catch(e) {
      if (seq.current!==ticket) return
      if (e instanceof SessionError) return expired()
      if (e instanceof ApiError && e.status===409) {
        setInputs(undefined);reload(v=>v+1);setError('Your plan changed. Check the latest inputs and compare again.')
      } else setError(e instanceof ApiError?'Check the amount and dates. A pause must include a scheduled receipt.':
        e instanceof Error?e.message:'Please try again.')
    } finally {if (seq.current===ticket) setBusy(false)}
  }
  return <details onToggle={e=>{if(e.target!==e.currentTarget)return;setOpen(e.currentTarget.open);clear();setInputs(undefined);setPause(false)}}>
    <summary>What if? Compare six months</summary>
    <p>Explore a change without saving it to your records.</p>
    {error && <p role="alert">{error}</p>}
    {open && !inputs && !error && <p>Loading your current plan…</p>}
    {open && inputs && <form onChange={clear} onSubmit={e=>{e.preventDefault();void run(new FormData(e.currentTarget))}}>
      <p>Personal forecast · {inputs.as_of} to {inputs.through}</p>
      <label>Change to explore<select value={pause?'pause':'expense'} onChange={e=>setPause(e.target.value==='pause')}>
        <option value="expense">Add a monthly expense</option><option value="pause">Pause income</option>
      </select></label>
      {pause ? inputs.sources.length ? <label>Income to pause<select name="source" required defaultValue="">
        <option value="">Choose a source</option>{inputs.sources.map(s=><option key={s.id} value={s.id}>
          {s.label} · {s.count} payments from {s.first_due}</option>)}</select></label> :
        <p>Schedule earned or passive income first. Received payments stay unchanged.</p> :
        <label>Monthly expense in INR<input name="amount" required inputMode="decimal" placeholder="6,000"/></label>}
      <label>{pause?'Pause from':'First payment'}<input type="date" name="start" min={inputs.as_of} max={inputs.through} defaultValue={inputs.as_of} required/></label>
      <label>Include through<input type="date" name="end" min={inputs.as_of} max={inputs.through} defaultValue={inputs.through} required/></label>
      <button disabled={busy || (pause && !inputs.sources.length)}>{busy?'Comparing…':'Compare cash flow'}</button>
      <button type="button" className="link" onClick={()=>{clear();setPause(false);setInputs(undefined);reload(v=>v+1)}}>Clear scenario</button>
    </form>}
    {result && <Comparison result={result} flags={flags}/>}
  </details>
}
