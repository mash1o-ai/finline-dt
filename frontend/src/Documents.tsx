import {Batch,Scan} from './Batch'
import {BankCredits} from './GuidedEntry'
import {DocumentAI} from "./DocumentAI"
import { TaskDialog } from './TaskDialog'
import {CardPlanner} from './CardPlanner'
import {DocumentPlan,Summary,type Plan} from './DocumentPlan'
import {Payslip} from './Payslip'
import {DocumentQuestions} from './DocumentQuestions'
import {PortfolioImport} from './PortfolioImport'
import React, {useEffect, useState} from 'react'
import {ApiError, request, SessionError, type Session} from './api'
import {money} from './Dashboard'
import {paise} from './amount'
import {products} from './Loans'

type Item = {id:string; label:string; kind:string; category:string; archived:boolean}
type Attachment = {
  id:string; name:string; uploaded_at:string; instrument_id:string; kind:string
  fields:{label:string; value:string; source:string; page:number}[]
  state:'review'|'confirmed'|'rejected'; current_paise:number|null; current_date:string|null
  index_revision:string|null; unreadable_pages:number[]
  history:string[]; target_revision:string
}
type Props = {page:string; session:Session; navigate:(page:string)=>void; onSessionExpired:()=>void}
const planning = ['Receipt','Policy','Warranty','Card statement']
const kinds = ['Statement',...planning,'Other','Payslip','eCAS']

export function Documents({page,session,navigate,onSessionExpired}:Props) {
  const [items,setItems] = useState<Item[]>([])
  const [files,setFiles] = useState<Attachment[]>([])
  const [target,setTarget] = useState(page.split(':')[1] || '')
  const [plans,setPlans]=useState<Plan[]>([])
  const [search,setSearch]=useState('')
  const [filter,setFilter] = useState('')
  const [selected,select] = useState('')
  const [version,refresh] = useState(0)
  const [loaded,setLoaded] = useState(false)
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [message,setMessage] = useState('')
  const headers = {'X-CSRF-Token':session.csrf_token}
  const visible = files.filter(file=>file.name.toLowerCase().includes(search.toLowerCase()) && (!target || file.instrument_id===target) && (!filter || file.kind===filter))
  const doc = visible.find(file=>file.id===selected)
  const item = items.find(i=>i.id===doc?.instrument_id)
  const path = '/documents/'+selected
  function fail(reason:unknown) {
    if (reason instanceof SessionError) return onSessionExpired()
    setError(reason instanceof ApiError && reason.status===409 ? 'This record changed. Check the latest balance before confirming again.' :
      reason instanceof ApiError && reason.status===422 ? 'Check the date and file. Use a searchable PDF without password protection or a UTF-8 text file, up to 2 MB and 30 pages.' :
      reason instanceof Error ? reason.message : 'Please try again.')
  }
  useEffect(()=>{
    const reload = ()=>refresh(n=>n+1)
    window.addEventListener('records-changed',reload)
    return ()=>window.removeEventListener('records-changed',reload)
  },[])
  useEffect(()=>{
    const controller = new AbortController()
    const options = {signal:controller.signal}
    Promise.all([request<Item[]>('/instruments',options),request<Attachment[]>('/documents',options),request<Plan[]>('/documents/plans',options)])
      .then(([list,docs,history])=>{
        if (controller.signal.aborted) return
        setItems(list); setFiles(docs); setPlans(history); setLoaded(true)
      }).catch(reason=>{if (!controller.signal.aborted) fail(reason)})
    return ()=>controller.abort()
  },[version])
  async function save(action:()=>Promise<void>) {
    setBusy(true); setError(''); setMessage('')
    try { await action() }
    catch(reason) { fail(reason) }
    finally { setBusy(false); refresh(n=>n+1) }
  }
  function decide(confirm:boolean, form?:FormData) {
    if (!doc) return
    void save(async()=>{
      const body = {target_revision:doc.target_revision,action:confirm?'confirm':'reject',
        amount_paise:form && paise(String(form.get('amount'))),observed_on:form?.get('date')}
      await request(path+'/decision',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(body)})
      setMessage(confirm?'Balance saved. Check your updated totals on Home.':'Statement kept. Suggested balance dismissed.')
    })
  }
  useEffect(()=>{
    if (doc) document.getElementById('review-title')?.focus()
  },[doc?.id])
  function salarySaved(){
    setTarget('');setFilter('');select('');setError('');refresh(n=>n+1)
    setMessage('Salary recorded. See the payslip breakdown in My money.')
    window.scrollTo(0,0)
  }
  function unique(label:string) {
    const matches = doc?.fields.filter(f=>f.label===label)
    return matches?.length===1 ? matches[0].value : ''
  }
  const balance = unique('Balance').replace(/^(INR|Rs\.?)\s*/i,'')
  const isLoan = item?.category==='liability' && products.includes(item.kind)
  return <section className="inventory documents">
    <div className="heading"><div><h2>Documents</h2><p>Only you can see these files, even when you share a record.</p></div>
      <button onClick={()=>navigate('inventory')}>My money</button></div>
    {error && <p role="alert">{error}</p>}
    <p role="status">{busy?'Saving…':message}</p>
    <TaskDialog title="Import bank credits"><BankCredits items={items} csrf={session.csrf_token} saved={()=>refresh(n=>n+1)}/></TaskDialog>
    <Scan items={items} csrf={session.csrf_token} reload={()=>refresh(n=>n+1)}/>
    <Batch items={items} csrf={session.csrf_token} reload={()=>refresh(n=>n+1)}/>
    <CardPlanner plans={plans} csrf={session.csrf_token} expired={onSessionExpired}/>
    <Payslip items={items} csrf={session.csrf_token} saved={salarySaved} expired={onSessionExpired}/>
    <PortfolioImport csrf={session.csrf_token} saved={()=>refresh(n=>n+1)} expired={onSessionExpired}/>
    <div className="grid">
      <article className="panel">
        <h3>Attach a document</h3>
        <p>Full NSDL statement? Use the investment import above without linking a record.</p>
        <p>Use an insurance record for a policy, a credit card for a card statement, or a Shopping bill or EMI purchase for a receipt. Attach the warranty to the same purchase.</p>
        <TaskDialog key={"link-" + target} error={error} title="Create a linked record">
          <form onSubmit={e=>{
            e.preventDefault()
            const data=new FormData(e.currentTarget)
            const [category,kind]=String(data.get('product')).split('/')
            void save(async()=>{
              const created=await request<Item>('/instruments',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({category,kind,label:data.get('label')})})
              setTarget(created.id);select('');setMessage('Record created. Choose your document type below.')
            })
          }}>
            <label>Record name<input name="label" maxLength={80} required/></label>
            <label>Record type<select name="product"><option value="bill/Shopping">Paid purchase</option>
              <option value="liability/EMI purchase">EMI purchase</option><option value="insurance/Insurance">Insurance</option>
              <option value="liability/Credit card">Credit card</option></select></label>
            <button disabled={busy}>Create record</button>
          </form>
        </TaskDialog>
        <label>Linked record<select disabled={busy} value={target} onChange={e=>{setTarget(e.target.value);select('');setMessage('')}}>
          <option value="">All records · choose one to upload</option>
          {items.map(i=><option key={i.id} value={i.id}>{i.label} · {i.kind}{i.archived?' (archived)':''}</option>)}
        </select></label>
        {loaded && !items.length && <button onClick={()=>navigate('inventory')}>Create a record in My money</button>}
        <form key={target} onSubmit={e=>{
          e.preventDefault()
          const form = e.currentTarget
          const data = new FormData(form)
          data.set('instrument_id',target)
          void save(async()=>{
            const saved = await request<Attachment>('/documents',{method:'POST',headers,body:data})
            form.reset();setSearch('');setFilter('');select(saved.id)
            setMessage(files.some(f=>f.id===saved.id)?'Already attached. Showing your saved file.':'File saved. Review the details below.')
          })
        }}>
          <fieldset disabled={busy || !items.some(i=>i.id===target && !i.archived)}>
            <label>Document type<select name="kind">{kinds.filter(k=>k!=='Payslip' && k!=='eCAS').map(k=><option key={k}>{k}</option>)}</select></label>
            <div id="file-requirements">
              <p><strong>Supported files</strong></p>
              <ul>
                <li>Searchable PDF (.pdf) with selectable text</li>
                <li>Plain text (.txt) saved as UTF-8</li>
              </ul>
              <p>Up to 2 MB and 30 pages per file. Use one record per file.</p>
              <p>Password-protected PDFs and image-only scans require “Read a scan or protected PDF” (5 pages, 2 MB). Photos, spreadsheets and Word documents are unsupported.</p>
            </div>
            <label>Choose file<input type="file" name="file" accept=".txt,.pdf" aria-describedby="file-requirements" required/></label>
            <button>Upload and review</button>
          </fieldset>
        </form>
      </article>
      <article className="panel"><h3>Saved files</h3>
        <label>Search by filename<input type="search" value={search} onChange={e=>setSearch(e.target.value)}/></label>
        <label>Filter by type<select value={filter} onChange={e=>{setFilter(e.target.value);select('')}}>
          <option value="">All types</option>{kinds.map(k=><option key={k}>{k}</option>)}</select></label>
        {loaded && !visible.length && <p>No files for this selection.</p>}
        {visible.map(file=><div key={file.id}><button className="link" aria-pressed={selected===file.id}
          onClick={()=>{select(file.id);setMessage('')}}>{file.name}</button>
          <p>{items.find(i=>i.id===file.instrument_id)?.label} · {file.kind} · {file.uploaded_at.slice(0,10)} · {file.state}</p></div>)}
      </article>
    </div>
    {!!plans.length && <div className="data-block"><h4>Plan history</h4>
      {plans.filter(p=>!target || p.instrument_id===target).map((p,i)=><Summary key={i} plan={p}/>)}
    </div>}
    {doc && item && <article className="panel" key={doc.id+doc.target_revision+doc.state}>
      <div className="heading"><h3 id="review-title" tabIndex={-1}>{doc.name} · {item.label}</h3>
        <a href={'/api/v1'+path+'/content'} download={doc.name}>Download original</a></div>
      {doc.index_revision && <DocumentAI id={doc.id} revision={doc.index_revision} csrf={session.csrf_token} expired={onSessionExpired} refresh={()=>refresh(n=>n+1)}/>}
      {doc.kind==='eCAS' && <p>Consolidated holdings · preview positions before updating My money. The statement supplies the valuation date.</p>}
      <PortfolioImport documentId={doc.id} csrf={session.csrf_token} saved={()=>refresh(n=>n+1)} expired={onSessionExpired}/>
      <DocumentQuestions loan={!!isLoan} key={version+String(doc.index_revision)} path={path} revision={doc.index_revision}
        pages={doc.unreadable_pages} csrf={session.csrf_token} refresh={()=>refresh(n=>n+1)}
        settings={()=>navigate('account')} expired={onSessionExpired}/>
      {['Statement','Other'].includes(doc.kind) && <Payslip items={items} csrf={session.csrf_token} saved={salarySaved} documentId={doc.id} expired={onSessionExpired}/>}
      {planning.includes(doc.kind) && <>
        {doc.fields.map((f,i)=><p key={i}>{f.source} · page {f.page}</p>)}
        {doc.state==='review' && !item.archived && <DocumentPlan kind={doc.kind} item={item} unique={unique} revision={doc.target_revision} path={path}
          csrf={session.csrf_token} expired={onSessionExpired} saved={()=>{refresh(n=>n+1);setMessage('Plan saved. View the details in Plan history.')}}/>}
      </>}
      {['Statement','Other'].includes(doc.kind) && <>
      <p>Current balance {money(doc.current_paise)} {doc.current_date && 'on '+doc.current_date}</p>
      {doc.fields.map((field,i)=><div className="event" key={i}><strong>{field.label} · page {field.page}</strong>{field.source}</div>)}
      {!balance && <p>Balance unclear or missing. Check the original before entering an amount.</p>}
      {doc.state==='review' && !item.archived && <form onSubmit={e=>{e.preventDefault();decide(true,new FormData(e.currentTarget))}}>
        <label>Balance in INR<input required name="amount" inputMode="decimal" defaultValue={balance}/></label>
        <label>Balance date<input required type="date" name="date" defaultValue={unique('Statement date')} max={new Date().toISOString().slice(0,10)}/></label>
        <p>Save a dated balance for {item.label}. Shared totals may change. Scheduled payments stay the same.</p>
        <button disabled={busy}>Confirm balance</button>
        <button disabled={busy} type="button" className="link" onClick={()=>decide(false)}>Dismiss suggestion</button>
      </form>}
      </>}
      <TaskDialog key={"link-" + target} error={error} title="Change linked record or view history">
        {doc.history.map((entry,i)=><p key={i}>Previously linked · {entry}</p>)}
        <p>Existing balances stay on the original record. Review this file again after moving it.</p>
        <form onSubmit={e=>{
          e.preventDefault()
          const next = String(new FormData(e.currentTarget).get('next'))
          if (window.confirm('Move the file only and start a new review?')) void save(async()=>{
            await request(path+'/link',{method:'PUT',headers:{...headers,'Content-Type':'application/json'},
              body:JSON.stringify({instrument_id:next,target_revision:doc.target_revision})})
            setTarget(next);setMessage('File moved. Check the new record before saving a balance.')
          })
        }}>
          <label>New record<select required name="next"><option value="">Choose another record</option>
            {items.filter(i=>!i.archived && i.id!==item.id).map(i=><option key={i.id} value={i.id}>{i.label} · {i.kind}</option>)}
          </select></label>
          <button disabled={busy}>Move file</button>
        </form>
      </TaskDialog>
      <div className="actions">
        <button onClick={()=>navigate('dashboard')}>View Home</button>
        {isLoan && !item.archived && <button onClick={()=>navigate('loans:'+item.id)}>Review EMI schedule</button>}
        <button className="link" disabled={busy} onClick={()=>{
          if (window.confirm('Delete this private file? Saved balances, plans and reminders will remain.')) void save(async()=>{
            await request(path,{method:'DELETE',headers});select('');setMessage('File removed.')
          })
        }}>Delete file</button>
      </div>
    </article>}
  </section>
}
