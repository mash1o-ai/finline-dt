import React,{useState} from 'react'
import {request} from './api'
import {TaskDialog} from './TaskDialog'

type Candidate={file:File;label:string;kind:string;matches:string[];page:number|null;evidence:string;
  fields:{label:string;value:string;page:number}[];confidence:string;unreadable:number[];saved?:boolean;error?:string}
type Item={id:string;label:string;archived:boolean}
export function Batch({items,csrf,reload}:{items:Item[];csrf:string;reload:()=>void}){
  const [rows,set]=useState<Candidate[]>([])
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const headers={'X-CSRF-Token':csrf}
  async function read(files:File[]){
    if(files.length>12){fail('Choose up to 12 files.');return}
    set([]);wait(true);fail('')
    for(const file of files){
      const body=new FormData()
      body.append('file',file)
      try{
        const row=await request<Candidate>('/documents/classify',{method:'POST',headers,body})
        set(old=>[...old,{...row,file}])
      }catch{fail(old=>old+' '+file.name+' could not be read. Check format and password protection.')}
    }
    wait(false)
  }
  async function save(row:Candidate,body:FormData){
    wait(true)
    body.append('file',row.file)
    try{
      await request('/documents',{method:'POST',headers,body})
      set(old=>old.map(r=>r===row?{...r,saved:true}:r))
      reload()
    }catch{fail('Check the linked record and retry.')}finally{wait(false)}
  }
  return <TaskDialog title={'Review multiple files'+(rows.some(r=>!r.saved)?' · pending':'')}>
    <p>Up to 12 searchable PDFs or UTF-8 text files, 2 MB each. Unlinked files stay here until you leave Documents. Review financial amounts in the saved file.</p>
    <label>Choose documents<input multiple type="file" disabled={busy} accept=".pdf,.txt" onChange={e=>void read(Array.from(e.target.files??[]))}/></label>
    {busy&&<p role="status">Checking files…</p>}
    {error&&<p role="alert">{error}</p>}
    {rows.map((r,i)=><article className="panel" key={i}>
      <h4>{r.file.name} · {r.label}</h4>
      {r.saved?<p>Linked for review</p>:<form onSubmit={e=>{e.preventDefault();void save(r,new FormData(e.currentTarget))}}>
        <p>Confidence · {r.confidence} {r.page&&' · Page '+r.page+' · '+r.evidence}</p>
        {r.fields.map((f,j)=><p key={j}>{f.label} · {f.value} · page {f.page}</p>)}
        <p>{r.fields.length?'Only listed fields were extracted.':'Unsupported fields require manual entry.'} {r.unreadable.length>0&&'Unreadable pages '+r.unreadable.join(', ')}</p>
        <label>Document type<select name="kind" defaultValue={r.kind}>{['Statement','Policy','Card statement','Receipt','Other','Warranty'].map(k=><option key={k}>{k}</option>)}</select></label>
        <label>Link to record<select name="instrument_id" required defaultValue={r.matches.length===1?r.matches[0]:''}>
          <option value="">Pending · choose a record</option>{items.filter(t=>!t.archived).map(t=><option key={t.id} value={t.id}>{t.label}{r.matches.includes(t.id)?' · match':''}</option>)}
        </select></label>
        <button disabled={busy}>Confirm link</button>
      </form>}
    </article>)}
  </TaskDialog>
}

type Page={text:string;method:string;uncertain:boolean}
export function Scan({items,csrf,reload}:{items:Item[];csrf:string;reload:()=>void}){
  return <TaskDialog title="Read a scan or protected PDF"><ScanReview items={items} csrf={csrf} reload={reload}/></TaskDialog>
}
function ScanReview({items,csrf,reload}:{items:Item[];csrf:string;reload:()=>void}){
  const [pages,set]=useState<Page[]>([])
  const [message,say]=useState('')
  const [busy,wait]=useState(false)
  const headers={'X-CSRF-Token':csrf}
  return <>
    <p>PDF only · 5 pages · 2 MB. English and Hindi OCR where installed. The server uses your password for this read only. Save only the corrected text, without PDF protection.</p>
    <form onSubmit={async e=>{
      e.preventDefault()
      const data=new FormData(e.currentTarget)
      const password=e.currentTarget.elements.namedItem('password') as HTMLInputElement
      password.value=''
      wait(true);set([]);say('Reading…')
      try{set(await request<Page[]>('/documents/scan-preview',{method:'POST',headers,body:data}));say('Check each page before saving.')}
      catch{say('Check the password, page count and PDF format. No record saved.')}finally{wait(false)}
    }}>
      <label>PDF file<input type="file" accept=".pdf" required name="file" disabled={busy} onChange={()=>set([])}/></label>
      <label>PDF password if needed<input type="password" autoComplete="off" name="password" disabled={busy}/></label>
      <button disabled={busy}>Read pages</button>
    </form>
    <p role="status">{message}</p>
    {!!pages.length&&<form onSubmit={async e=>{
      e.preventDefault()
      const data=new FormData(e.currentTarget)
      const file=new File(data.getAll('page').map(t=>String(t)+'\n'),'reviewed.txt',{type:'text/plain'})
      data.delete('page');data.set('file',file);data.set('kind','Statement')
      wait(true)
      try{await request('/documents',{method:'POST',headers,body:data});set([]);say('Reviewed text saved.');reload()}
      catch{say('Check the text and linked record.')}finally{wait(false)}
    }}>
      {pages.map((p,i)=><label key={i}>Page {i+1} · {p.method} {p.uncertain?'· Check unclear or missing text':''}
        <textarea rows={6} name="page" required defaultValue={p.text}/></label>)}
      <label>Link reviewed text to<select required name="instrument_id" defaultValue=""><option value="">Choose record</option>
        {items.filter(i=>!i.archived).map(i=><option value={i.id} key={i.id}>{i.label}</option>)}</select></label>
      <button disabled={busy}>Save reviewed text</button>
    </form>}
  </>
}
