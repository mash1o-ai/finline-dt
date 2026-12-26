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
