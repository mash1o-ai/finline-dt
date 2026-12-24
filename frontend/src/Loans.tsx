import { paise } from './amount'
import React, {useEffect, useState} from 'react'
import {ApiError, request, SessionError, type Session} from './api'
import {Chart, money} from './Dashboard'

export const products = ['Home loan', 'EMI purchase', 'Car loan', 'Personal loan', 'Gold loan', 'Insurance policy loan']
type Loan = {id:string; category:string; archived:boolean; label:string; kind:string; rate_type:string; amount_paise:number|null}
type Payment = {instrument_id:string; kind:string; due_on:string; status:string; gross_paise:number; remaining_paise:number}
type Change = {action:string; due_on:string; amount_paise:number}
type Estimate = {emi_paise:number; interest_paise:number; months:number; final_emi_paise:number}
type Preview = {schedule:Change[]; repayment:Estimate}
type Revision = {id:number; status:string; terms:{effective_on:string; source:string; resolved_rate?:{annual_percent:string; repayment?:Estimate}}}
const today = () => new Date().toISOString().slice(0,10)

export function Loans({session,page,navigate,onSessionExpired}:{
  session:Session; page:string; navigate:(page:string)=>void; onSessionExpired:()=>void
}) {
  const [,initialId='',product='Home loan',name='',amount='',assetId=''] = page.split(':')
  const [id,setId] = useState(initialId)
  const [assets,setAssets] = useState<Loan[]>([])
  const [linked,setLinked] = useState(assetId)
  const [items,setItems] = useState<Loan[]>([])
  const [events,setEvents] = useState<Payment[]>([])
  const [history,setHistory] = useState<Revision[]>([])
  const [revision,refresh] = useState(0)
  const [effective,setEffective] = useState(today)
  const [preview,setPreview] = useState<Preview>()
  const [notice,setNotice] = useState('')
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const [ready,setReady] = useState(false)
  const [key,setKey] = useState(() => crypto.randomUUID())
  const selected = items.find(row => row.id === id)
  const payments = events.filter(row => row.instrument_id === id && row.kind === 'debt_payment' && row.status !== 'cancelled')
  const upcoming = payments.filter(row => row.due_on >= today() && row.due_on >= effective)

  function fail(reason:unknown) {
    if (reason instanceof SessionError) return onSessionExpired()
    setError(reason instanceof ApiError && reason.status === 409
      ? 'Check the first unpaid EMI and effective date. Close overlapping recurring EMIs and reload any changed schedule before retrying.'
      : reason instanceof Error ? reason.message : 'Could not load loans.')
  }
  useEffect(() => {
    function reload() {
      setPreview(undefined)
      refresh(n => n + 1)
    }
    window.addEventListener('records-changed', reload)
    return () => window.removeEventListener('records-changed', reload)
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    const options = {signal:controller.signal}
    setReady(false)
    Promise.all([request<Loan[]>('/instruments',options),request<Payment[]>('/occurrences',options),
      id ? request<Revision[]>('/instruments/'+id+'/loan-revisions',options) : []])
      .then(([list,rows,changes]) => {
        if (controller.signal.aborted) return
        setAssets(list.filter(row=>!row.archived&&['asset','investment'].includes(row.category)))
        setItems(list.filter(row => row.category === 'liability' && !row.archived))
        setEvents(rows); setHistory(changes.reverse()); setReady(true)
      }).catch(reason => { if (!controller.signal.aborted) fail(reason) })
    return () => controller.abort()
  },[id,revision])

  async function submit(form:FormData) {
    setBusy(true); setError(''); setNotice('')
    try {
      const principal = paise(String(form.get('principal')))
      if (!principal) throw new Error('Enter an outstanding amount above zero.')
      const body = {asset_id:id?null:linked||null,instrument_id:id || null, label:selected?.label ?? form.get('label'), kind:selected?.kind ?? form.get('kind'),
        rate_type:selected?.rate_type ?? form.get('type'), principal, percent:form.get('percent'), months:Number(form.get('months')),
        effective_on:effective, first_due:form.get('due'), source:form.get('source'), approved:preview?.schedule}
      const result = await request<Preview & {instrument_id:string}>('/loan-plans',{
        method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token,'Idempotency-Key':key},
        body:JSON.stringify(body)})
      if (!preview) { setPreview(result); return }
      setNotice('Saved · '+body.label+' · Monthly EMI '+money(preview.repayment.emi_paise))
      setPreview(undefined); setKey(crypto.randomUUID()); setId(result.instrument_id); refresh(r=>r+1)
      window.scrollTo(0,0)
    } catch (reason) { fail(reason) } finally { setBusy(false) }
  }

  return <section className="inventory loans">
    <div className="heading"><div><h2>Loans &amp; EMIs</h2><p>Plan a purchase or update an existing repayment schedule.</p></div>
      <button onClick={()=>navigate('forecast')}>View forecast →</button></div>
    {linked&&<button className="link" onClick={()=>navigate('inventory:'+linked)}>← Back to linked asset</button>}
    <label>Choose a loan<select disabled={busy} value={id} onChange={e=>navigate('loans:'+e.target.value)}>
      <option value="">＋ New loan or EMI purchase</option>
      {items.map(row=><option key={row.id} value={row.id}>{row.label} · {row.kind}</option>)}
    </select></label>
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
    {ready && (!id || selected) && <>
      {selected && <section className="loan-history">
        <h3>{selected.label} · Rate history</h3>
        <button onClick={()=>navigate('documents:'+selected.id)}>Loan documents</button>
        {!history.length ? <p>No rate entered yet.</p> : <div className="forecast-table"><table>
          <thead><tr>{['Effective from','Annual rate','Term','Monthly EMI','Source','Status'].map(h=><th key={h}>{h}</th>)}</tr></thead>
          <tbody>{history.map(row=>{
            const rate = row.terms.resolved_rate
            return <tr key={row.id}><td>{row.terms.effective_on}</td><td>{rate ? rate.annual_percent+'%' : '—'}</td>
              <td>{rate?.repayment?.months ?? '—'} months</td><td>{money(rate?.repayment?.emi_paise ?? null)}</td>
              <td>{row.terms.source}</td><td>{row.status === 'confirmed' && row.terms.effective_on > today() ? 'Scheduled' : row.status}</td></tr>
          })}</tbody></table></div>}
        {history.length > 0 && <div className="rate-chart" aria-label="Annual interest by effective date">
          {history.filter(row=>row.status==='confirmed' && row.terms.resolved_rate).map(row=>
            <div key={row.id}><span>{row.terms.effective_on}</span>
            <progress max={Math.max(1,...history.map(r=>Number(r.terms.resolved_rate?.annual_percent ?? 0)))}
              value={Number(row.terms.resolved_rate?.annual_percent)}/>
            <strong>{row.terms.resolved_rate?.annual_percent}%</strong></div>)}
        </div>}
        {!!payments.length && <Chart title="Monthly instalments" labels={payments.map(row=>row.due_on)}
          series={[{label:'EMI',values:payments.map(row=>row.gross_paise)}]}/>}
      </section>}
      <div className="builder loan-layout">
      <form className="entry" key={id+revision} onChange={e=>{
        if (e.target.getAttribute("name") !== 'verified') setPreview(undefined)
        setNotice(''); setError('')
      }} onSubmit={e=>{e.preventDefault(); void submit(new FormData(e.currentTarget))}}>
        <fieldset disabled={busy}>
          <legend>{id ? 'Change rate or remaining term' : 'Loan details'}</legend>
          <div className="fields">
          {!selected && <>
            <label>Loan or purchase type<select name="kind" defaultValue={product}>{products.map(p=><option key={p}>{p}</option>)}</select></label>
            {!!assets.length&&<label>Linked asset (optional)<select value={linked} onChange={e=>setLinked(e.target.value)}>
              <option value="">No asset</option>
              {assets.map(a=><option key={a.id} value={a.id}>{a.label} · {a.kind}</option>)}
            </select></label>}
            <label>Record name<input required name="label" maxLength={80} defaultValue={decodeURIComponent(name)} placeholder="e.g. Apartment loan"/></label>
          </>}
          {!selected?.rate_type && <label>Rate type<select name="type"><option value="fixed">Fixed</option><option value="floating">Floating</option><option value="hybrid">Hybrid</option></select></label>}
          <label>Outstanding principal in INR<input name="principal" defaultValue={amount ? (Number(amount)/100).toFixed(2) : selected?.amount_paise != null ? (selected.amount_paise/100).toFixed(2) : ''} required inputMode="decimal" placeholder="Amount at rate change"/></label>
          <label>Annual interest rate (%)<input name="percent" type="number" step="0.00001" required min="0" max="100"/></label>
          <label>Rate effective from<input type="date" value={effective} onChange={e=>setEffective(e.target.value)} required/></label>
          <label>Remaining tenure (months)<input key={'months'+effective} name="months" type="number" min="1" max="600" defaultValue={upcoming.length || ''} required/></label>
          <label>First affected EMI date<input key={'date'+effective} name="due" type="date" required min={effective > today()?effective:today()} defaultValue={upcoming[0]?.due_on}/></label>
          <label>Lender or source<input name="source" required maxLength={80} placeholder="e.g. Bank rate notice"/></label>
          </div>
          {preview && <label><input type="checkbox" name="verified" required/> I checked the amounts and dates against my lender’s schedule.</label>}
          <button>{busy?'Working…':preview?'Save schedule':'Preview EMI'}</button>
        </fieldset>
      </form>
      <article className="panel">
        <h3>{preview ? 'Review payments' : 'How this works'}</h3>
        {!preview ? <p>Use the lender’s annual rate, including for floating loans. Monthly reducing-balance payments use this rate until you record another change. Enter 0 for a no-interest purchase. Financed amounts count as debt. Only instalments enter the cash forecast.</p> : <>
          <dl><dt>Monthly EMI</dt><dd>{money(preview.repayment.emi_paise)}</dd>
          <dt>Total interest</dt><dd>{money(preview.repayment.interest_paise)}</dd>
          <dt>Last payment</dt><dd>{money(preview.repayment.final_emi_paise)}</dd></dl>
          <p>Only future instalments from the effective date are revised. Check all changes before saving.</p>
          <div className="forecast-table"><table><thead><tr><th>Date</th><th>Action</th><th>EMI</th></tr></thead>
            <tbody>{preview.schedule.map((row,i)=><tr key={i}><td>{row.due_on ?? upcoming[i]?.due_on}</td>
              <td>{row.action}</td><td>{money(row.amount_paise)}</td></tr>)}</tbody></table></div>
        </>}
      </article></div>
    </>}
  </section>
}
