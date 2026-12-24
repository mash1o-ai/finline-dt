import { TaskDialog } from './TaskDialog'
import React, {useState} from 'react'
import {ApiError, request, SessionError} from './api'
import {money} from './Dashboard'

type Position = {
  isin:string; name:string; kind:string; units:string; page:number; amount_paise:number
  previous:number|null; previous_units:string|null; target:string|null; action:string
}
type Review = {observed_on:string;revision:string; rows:Position[]; absent:string[]; applied:boolean}

export function PortfolioImport({csrf, saved, expired, documentId}:{documentId?:string;csrf:string; saved:()=>void; expired:()=>void}) {
  const formatId = React.useId()
  const [review,setReview] = useState<Review>()
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const changes = review?.rows.filter(row=>['Create','Update','Link by name'].includes(row.action)).length
  const blocked = review?.rows.some(row=>row.action==='Conflict')
  async function run(form:HTMLFormElement) {
    const data = new FormData(form)
    if (documentId) data.set('document_id',documentId)
    if (!data.get('observed_on')) data.delete('observed_on')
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
        : 'Could not reconcile this file. Leave the date blank for a supported NSDL PDF. For other formats enter the date and use one row per ISIN.')
    } finally {setBusy(false)}
  }
  return <TaskDialog preserveDraft title={documentId?'Read holdings from this file':'Import multiple investments'}>
    <p>Upload a full searchable NSDL CAS with portfolio composition, or a holdings table. Check all matches before saving. Repeated ISINs across accounts in a full statement are combined.</p>
    <p id={formatId}>CSV, UTF-8 text or searchable PDF without a password. Up to 2 MB, 30 pages and 500 holdings.</p>
    <p>For a table use ISIN | Name | Type | Units | Total value in INR</p>
    <form onChange={()=>{setReview(undefined);setError('')}} onSubmit={e=>{e.preventDefault();void run(e.currentTarget)}}>
      <fieldset disabled={busy}>
        {!documentId && <label>Holdings file<input name="file" type="file" required accept=".csv,.txt,.pdf" aria-describedby={formatId}/></label>}
        <label>Holdings as of (leave blank for full NSDL CAS)<input name="observed_on" type="date" max={new Date().toISOString().slice(0,10)}/></label>
        {error && <p role="alert">{error}</p>}
        {!review && <button>Preview holdings</button>}
        {review && <>
          <h3>{review.applied?'Review complete':'Check each match'}</h3>
          <p>{review.rows.length} positions as of {review.observed_on} · {money(review.rows.reduce((sum,r)=>sum+r.amount_paise,0))}</p>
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
