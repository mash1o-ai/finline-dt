import {AI,ProviderSettings} from "./DocumentAI"
import { TaskDialog } from './TaskDialog'
import React, {useEffect,useState} from 'react'
import {request,SessionError} from './api'
import {money} from './Dashboard'

const names = {brief:'Brief · offline', detailed:'Detailed · offline', 'hosted-demo':'Hosted demo · sharing blocked'}
type Model = keyof typeof names
type Profile = {id:string;model:Model;status:string;decision:string|null}
type Answer = {model:Model;summary:string;facts:Record<string,number|null>}
type Resource = {id:string;name:string}
const labels:Record<string,string> = {
  opening_paise:'Starting cash',closing_paise:'Closing cash',warnings:'Forecast warnings',
  pledged_paise:'Eligible pledges',projected_gap_paise:'Projected gap',value_paise:'Current value',
  extracted_fields:'Extracted fields'
}
const base = '/model-profiles'

export function ModelSettings({csrf,expired}:{csrf:string;expired:()=>void}) {
  const {mode}=React.useContext(AI)
  const [version,refresh] = useState(0)
  const [profiles,setProfiles] = useState<Profile[]>([])
  const [open,setOpen] = useState(false)
  const [busy,setBusy] = useState(false)
  const [scope,setScope] = useState('forecast')
  const [choices,setChoices] = useState<Resource[]>([])
  const [answer,setAnswer] = useState<Answer>()
  const [message,setMessage] = useState('')
  const [error,setError] = useState('')
  const active = profiles.find(p=>p.status==='active')
  const available = (Object.keys(names) as Model[]).filter(key=>!profiles.some(p=>p.model===key))
  function fail(reason:unknown) {
    if (reason instanceof SessionError) return expired()
    setError('Check your access and selected profile. Close and reopen settings to refresh.')
  }
  useEffect(()=>{
    const reload = ()=>{setAnswer(undefined);setMessage('');refresh(n=>n+1)}
    window.addEventListener('records-changed',reload)
    return ()=>window.removeEventListener('records-changed',reload)
  },[])
  useEffect(()=>{
    if (!open) return
    const controller = new AbortController()
    const opts = {signal:controller.signal}
    setChoices([])
    async function load(){
      const list = await request<Profile[]>(base,opts)
      if (!opts.signal.aborted) setProfiles(list)
      if (!list.some(p=>p.status==='active' && p.model!=='hosted-demo')) return
      const resources = scope==='family'?await request<Resource[]>('/families',opts):
        scope==='document'?await request<Resource[]>('/documents',opts):
        scope==='record'?(await request<{id:string;label:string;archived:boolean}[]>('/instruments',opts))
          .filter(i=>!i.archived).map(i=>({id:i.id,name:i.label})):[]
      if (!opts.signal.aborted) setChoices(resources)
    }
    load().catch(e=>{if(!opts.signal.aborted)fail(e)})
    return ()=>controller.abort()
  },[open,version,scope])
  async function update(path:string,body?:object) {
    setBusy(true);setAnswer(undefined);setMessage('');setError('')
    try {
      const result = await request<Answer|Profile|undefined>(base+path,{
        method:body?'POST':'DELETE',headers:{'X-CSRF-Token':csrf,'Content-Type':'application/json'},
        body:JSON.stringify(body)})
      if(result && 'summary' in result) setAnswer(result)
      else {
        setScope('forecast')
        setMessage(!result?'Profile removed.':result.status==='tested'?
          result.model==='hosted-demo'?'Sharing block verified.':'Sample check passed.':names[result.model]+' · '+result.status)
      }
      refresh(n=>n+1)
    } catch(e){fail(e)} finally {setBusy(false)}
  }
  return <TaskDialog onActive={active =>{setOpen(active);setAnswer(undefined);setMessage('');setError('')}} title="AI models and privacy">
    <ProviderSettings csrf={csrf} expired={expired}/>
    {mode==='local'&&<>
    <h3>Offline summaries</h3>
    <p role="status">{message}</p>
    {error && <p role="alert">{error}</p>}
    {available.length>0 && <form onSubmit={e=>{
      e.preventDefault();void update('',{model:new FormData(e.currentTarget).get('model')})
    }}>
      <label>Demo profile<select name="model">{available.map(m=><option key={m} value={m}>{names[m]}</option>)}</select></label>
      <button disabled={busy}>Add profile</button>
    </form>}
    {profiles.map(p=><article className="panel" key={p.id}>
      <h3>{names[p.model]}</h3>
      <p>{p.status==='active'?'Active profile':p.status==='tested'?'Ready to use':p.status==='new'?'Test before use':'Disabled'}</p>
      <div className="actions">
        {p.status==='tested'?<button disabled={busy} onClick={()=>update('/'+p.id+'/actions',{action:'activate'})}>Use this profile</button>:
          p.status!=='active' && <button disabled={busy} onClick={()=>update('/'+p.id+'/actions',{action:'test'})}>
            {p.model==='hosted-demo'?'Test sharing block':'Test with sample data'}</button>}
        {p.status!=='disabled' && <button disabled={busy} onClick={()=>update('/'+p.id+'/actions',{action:'disable'})}>Disable</button>}
        <button className="link" disabled={busy} onClick={()=>{if(window.confirm('Remove this profile and its decision?'))void update('/'+p.id)}}>Remove</button>
      </div>
    </article>)}
    {active && <form key={active.id} onSubmit={e=>{
      e.preventDefault()
      if(active.model!=='hosted-demo') void update('/'+active.id+'/consents',{
        decision:'allow_once',scope,resource_id:new FormData(e.currentTarget).get('resource')})
    }}>
      <h3>Permission for one summary</h3>
      {active.model==='hosted-demo'?<p>Hosted processing is unavailable. No information will be sent.</p>:<>
        <label>What can this profile use?<select value={scope} disabled={busy} onChange={e=>{
          setScope(e.target.value);setChoices([]);setAnswer(undefined)
        }}>
          <option value="forecast">My 90-day forecast totals</option>
          <option value="family">Family bill gaps and pledges only</option>
          <option value="record">One record’s current value</option>
          <option value="document">One document’s extracted field count</option>
        </select></label>
        {scope!=='forecast' && <label>Choose one<select name="resource" key={scope} disabled={busy} required defaultValue="" onChange={()=>setAnswer(undefined)}>
          <option value="">{choices.length?'Select an item':'No available items'}</option>
          {choices.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
        </select></label>}
        <button disabled={busy}>Allow once and summarize</button>
      </>}
      <button type="button" disabled={busy} onClick={()=>update('/'+active.id+'/consents',{decision:'decline'})}>Decline sharing</button>
      {active.decision==='allow_once' && <button type="button" disabled={busy} onClick={()=>update('/'+active.id+'/consents',{decision:'revoke'})}>Revoke and clear</button>}
    </form>}
    {answer && answer.model===active?.model && <article className="panel" aria-live="polite">
      <strong>{names[answer.model]}</strong><p>{answer.summary}</p>
      {Object.entries(answer.facts).map(([key,n])=><p key={key}>{labels[key]} · {key.endsWith('_paise')?money(n):n}</p>)}
    </article>}
    </>}
  </TaskDialog>
}
