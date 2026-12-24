import { TaskDialog } from './TaskDialog'
import React,{useEffect,useState} from 'react'
import {request,SessionError,type Session} from './api'

type Diagnostic={operation:string;request_id:string;status:number}
type Ticket={id:string;category:string;status:string;priority:string;updated:number;revision:number;unread:boolean
  subject:string|null;role:'requester'|'assigned'|'queue';diagnostic:Diagnostic|null
  history:{sender:string;action:string;message:string;status:string;time:number}[]}
type Inbox={operator:boolean;tickets:Ticket[]}
const stamp=(n:number)=>new Date(n*1000).toLocaleString()
const labels:Record<string,string>={claim:'Assign to me',reply:'Send reply',ask:'Request information',note:'Save internal note',
  resolve:'Record resolution',close:'Close ticket','request reopen':'Request reopening',reopen:'Reopen ticket',
  escalate:'Flag urgent incident',release:'Return to queue',read:'Mark as read'}

function choices(t:Ticket){
  if(t.status==='Closed')return []
  if(t.role==='queue')return ['claim']
  if(t.role==='requester')return t.status==='Resolved'?
    t.history.some((h,i)=>h.action==='request reopen' && !t.history.slice(i+1).some(x=>x.action==='resolve'))?
      ['close']:['request reopen','close']:['reply']
  return [...(t.status==='Resolved'?['reopen']:['reply','ask','resolve']),'note','escalate','release']
}

export function Support({session,onSessionExpired,navigate}:{session:Session;onSessionExpired:()=>void;navigate:(p:string)=>void}){
  const [inbox,setInbox]=useState<Inbox>()
  const [diagnostics,setDiagnostics]=useState<Diagnostic[]>([])
  const [ref,selectRef]=useState('')
  const [key,newKey]=useState(()=>crypto.randomUUID())
  const [active,select]=useState('')
  const [queue,setQueue]=useState(false)
  const [error,fail]=useState('')
  const [busy,wait]=useState(false)
  const [version,refresh]=useState(0)
  const reload=()=>refresh(v=>v+1)
  const tickets=inbox?.tickets.filter(t=>(t.role!=='requester')===queue)??[]
  const selected=tickets.find(t=>t.id===active)
  useEffect(()=>{
    const controller=new AbortController()
    const options={signal:controller.signal}
    request<Inbox>('/support/tickets',options).then(data=>{
      if(!controller.signal.aborted)setInbox(data)
    }).catch(e=>{
      if(controller.signal.aborted)return
      setInbox(undefined)
      if(e instanceof SessionError)onSessionExpired()
      else fail('Cannot load tickets. Refresh to try again.')
    })
    return ()=>controller.abort()
  },[version])
  useEffect(()=>{
    window.addEventListener('focus',reload)
    window.addEventListener('records-changed',reload)
    return ()=>{window.removeEventListener('focus',reload);window.removeEventListener('records-changed',reload)}
  },[])
  async function send(body:object,form?:HTMLFormElement,ticket?:Ticket){
    wait(true);fail('')
    try{
      const result=await request<Ticket>('/support/tickets'+(ticket?'/'+ticket.id+'/actions':''),{
        method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token,'Idempotency-Key':key},
        body:JSON.stringify(body)})
      if(!ticket){newKey(crypto.randomUUID());selectRef('');setDiagnostics([])}
      form?.closest('dialog')?.close()
      form?.reset()
      select(result.id);reload()
      window.dispatchEvent(new Event('support-updated'))
    }catch(e){
      if(e instanceof SessionError)return onSessionExpired()
      fail('Check the latest ticket, required message and diagnostic selection before retrying.')
      reload()
    }finally{wait(false)}
  }
  return <section className="inventory">
    <div className="heading"><h2>Help and Support</h2><button onClick={()=>navigate('account')}>Back to account</button></div>
    <p>Never include passwords, balances, card numbers, documents or raw logs in messages.</p>
    {error && <p role="alert">{error}</p>}
    <div className="actions">
      <button aria-pressed={!queue} onClick={()=>{setQueue(false);select('')}}>My Tickets</button>
      {inbox?.operator && <button aria-pressed={queue} onClick={()=>{setQueue(true);select('')}}>Support queue</button>}
      <button onClick={reload}>Refresh tickets</button>
    </div>
    {!queue && <TaskDialog error={error} title="New ticket">
      <form onSubmit={e=>{
        e.preventDefault()
        const data=new FormData(e.currentTarget)
        void send({category:data.get('category'),subject:data.get('subject'),description:data.get('description'),
          ...(ref?{request_id:ref,consent:data.has('consent')}:{})},e.currentTarget)
      }}>
        <fieldset disabled={busy}>
          <label>Issue category<select name="category">{['Account access','Family sharing','Financial calculations','Documents','Other'].map(c=><option key={c}>{c}</option>)}</select></label>
          <label>Subject<input name="subject" required maxLength={80}/></label>
          <label>Description<textarea name="description" required maxLength={2000}/></label>
          <button type="button" className="link" onClick={async()=>{
            try{selectRef('');setDiagnostics((await request<Diagnostic[]>('/me/activity')).reverse())}
            catch{fail('Recent requests unavailable. You can still submit without diagnostics.')}
          }}>Preview optional diagnostics</button>
          {!!diagnostics.length && <label>Recent request<select value={ref} onChange={e=>selectRef(e.target.value)}>
            <option value="">No diagnostic</option>
            {diagnostics.map(d=><option key={d.request_id} value={d.request_id}>{d.operation} · {d.status} · {d.request_id}</option>)}
          </select></label>}
          {ref && <label key={ref}><input type="checkbox" required name="consent"/>Share only this request ID, operation and status with support</label>}
          <button>Submit ticket</button>
        </fieldset>
      </form>
    </TaskDialog>}
    {queue && <p>Claim a ticket to view its contents. For suspected disclosure or corruption, flag it as urgent and follow the incident procedure.</p>}
    {inbox && !tickets.length && <p>No tickets here yet.</p>}
    {tickets.map(t=><article className="panel" key={t.id}>
      <button aria-pressed={active===t.id} onClick={()=>select(t.id)}>{t.unread?'New update · ':''}{t.subject||t.category} · {t.id.slice(0,8)}</button>
      <p>{t.category} · {t.priority} · {t.status} · {stamp(t.updated)}{queue?(t.role==='queue'?' · Unassigned':' · Assigned to you'):''}</p>
    </article>)}
    {selected && <Thread key={selected.id} ticket={selected} busy={busy} submit={(body,form)=>send(body,form,selected)}/>}
  </section>
}

function Thread({ticket:t,busy,submit}:{ticket:Ticket;busy:boolean;submit:(body:object,form?:HTMLFormElement)=>void}){
  const actions=choices(t)
  const [choice,choose]=useState('')
  const action=actions.includes(choice)?choice:actions[0]
  const required=['reply','note','ask','resolve','request reopen','escalate'].includes(action)
  return <article className="panel" style={{overflowWrap:'anywhere'}}>
    <h3>{t.subject||t.category}</h3>
    <p>Reference {t.id}</p>
    {t.unread && <button disabled={busy} onClick={()=>submit({action:'read',revision:t.revision})}>Mark as read</button>}
    {t.diagnostic && <p>Shared diagnostic · {t.diagnostic.operation} · {t.diagnostic.status} · {t.diagnostic.request_id}</p>}
    {t.history.map((h,i)=><div className="event" key={i}>
      <strong>{h.sender} · {h.action==='note'?'Internal note':h.action} · {h.status}</strong>
      <small>{stamp(h.time)}</small><p>{h.message}</p>
    </div>)}
    {t.role==='requester' && <p>{t.status==='Waiting for user'?'Support needs your reply.':
      t.status==='Resolved'?(actions.length===1?'Reopening requested. Await review.':'Request reopening or close this ticket.'):
      t.status==='Closed'?'This conversation is closed.':'Await support or add information.'}</p>}
    {!!actions.length && <form onSubmit={e=>{
      e.preventDefault()
      const message=String(new FormData(e.currentTarget).get('message')||'')
      submit({action,message,revision:t.revision},e.currentTarget)
    }}>
      <fieldset disabled={busy}>
        <label>Next action<select value={action} onChange={e=>choose(e.target.value)}>
          {actions.map(a=><option key={a} value={a}>{labels[a]}</option>)}
        </select></label>
        {required && <label key={action}>{action==='note'?'Private operator note':'Message visible to requester'}<textarea required name="message" maxLength={2000}/></label>}
        <button>{labels[action]}</button>
      </fieldset>
    </form>}
  </article>
}
