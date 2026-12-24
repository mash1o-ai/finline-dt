import { TaskDialog } from './TaskDialog'
import React, {useState} from 'react'
import {ApiError, request, SessionError} from './api'
import {money} from './Dashboard'

type Position = {
  isin:string; name:string; kind:string; units:string; page:number; amount_paise:number
  previous:number|null; previous_units:string|null; target:string|null; action:string
}
type Review = {revision:string; rows:Position[]; absent:string[]; applied:boolean}

export function PortfolioImport({csrf, saved, expired}:{csrf:string; saved:()=>void; expired:()=>void}) {
  const [review,setReview] = useState<Review>()
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const changes = review?.rows.filter(row=>['Create','Update','Link by name'].includes(row.action)).length
  const blocked = review?.rows.some(row=>row.action==='Conflict')
  async function run(form:HTMLFormElement) {
    const data = new FormData(form)
    if (review) data.set('approval',review.revision)
    setBusy(true); setError('')
    try {
      const result = await request<Review>('/documents/portfolio',{
        method:'POST',headers:{'X-CSRF-Token':csrf},body:data})
      setReview(result)
      if (result.applied) saved()
    } catch(reason) {
      if (reason instanceof SessionError) return expired()
      setReview(undefined)
      setError(reason instanceof ApiError && reason.status===409
        ? 'Holdings changed. Preview again before saving.'
        : 'Check the date and file. Use one row per ISIN in the format shown. Remove extra totals and duplicate rows.')
    } finally {setBusy(false)}
  }
  return <TaskDialog preserveDraft title="Import multiple investments">
    <p>Use a holdings table from one consolidated statement. Confirmation saves the original under the first holding. For structured eCAS tables, Equity Shares and Bonds section headings can supply the type.</p>
    <p id="portfolio-format">CSV, UTF-8 text or searchable PDF without a password. Up to 2 MB, 30 pages and 500 holdings. Use these five columns in order, with one holding per line.</p>
    <p>ISIN | Name | Type | Units | Total value in INR</p>
    <p>INE000000001 | Example | Stock | 10 | 1500.00</p>
    <p>Types include Stock, Bond, Mutual fund, ETF, REIT and InvIT. For a full CAS, copy just the holdings into this format.</p>
    <form onChange={()=>{setReview(undefined);setError('')}} onSubmit={e=>{e.preventDefault();void run(e.currentTarget)}}>
      <fieldset disabled={busy}>
        <label>Holdings file<input name="file" type="file" required accept=".csv,.txt,.pdf" aria-describedby="portfolio-format"/></label>
        <label>Holdings as of<input name="observed_on" type="date" required max={new Date().toISOString().slice(0,10)}/></label>
        {error && <p role="alert">{error}</p>}
        {!review && <button>Preview holdings</button>}
        {review && <>
          <h3>{review.applied?'Review complete':'Check each match'}</h3>
          {review.rows.map(row=><article className="panel" key={row.isin}>
            <strong>{row.action} · {row.name}</strong>
            <p>{row.kind} · {row.isin} · Page {row.page}</p>
            {row.target && <p>Matched record — {row.target}</p>}
            <p>{row.previous_units && row.previous_units+' → '}{row.units} units</p>
            <p>{row.previous!==null && money(row.previous)+' → '}{money(row.amount_paise)}</p>
          </article>)}
          {!!review.absent.length && <p>Missing from this file and left unchanged — {review.absent.join(', ')}</p>}
          {review.applied ? <p role="status">Holdings saved. View totals on Home.</p> : <>
            <p>Check name matches carefully. Shared values may change. Older and unchanged rows are skipped.</p>
            {blocked ? <p role="alert">Conflicting matches or same-day changes. Check existing records before retrying.</p> :
              changes ? <button>Confirm {changes} changes</button> : <p>No changes to save.</p>}
            <button type="button" className="link" onClick={()=>setReview(undefined)}>Cancel review</button>
          </>}
        </>}
      </fieldset>
    </form>
    {busy && <p role="status">Checking holdings…</p>}
  </TaskDialog>
}
