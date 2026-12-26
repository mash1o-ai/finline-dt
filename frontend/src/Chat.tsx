type Movement={id:string;instrument:string;source:string;label:string;amount:number;day:string;product:string}
type Breakdown={observations:{day:string;amount:number}[];start:string;end:string;recorded:number;change:number|null;remainder:number|null;entries:Movement[]}
import React,{useContext,useEffect,useState,useRef} from 'react'
import {AI} from './DocumentAI'
import {ApiError,SessionError,request,type Session} from './api'
import {money} from './Dashboard'
import {answer,describe,isItem,keyOf,options,propose,type Snapshot,type Edit} from './chatRecords'

type Props={session:Session;navigate:(next:string)=>void;onSessionExpired:()=>void}
type Source={document_id:string;name:string;page:number;text:string}
type Turn={question:string;reply:string;sources?:Source[];entries?:Movement[]}
type Projection={gap_date:string|null;gap_paise:number|null;missing:string[];duplicates:string[]}
export function Chat(props:Props){
  const [scope,choose]=useState('')
  const [families,set]=useState<{id:string;name:string}[]>([])
  useEffect(()=>{request<typeof families>('/families').then(set).catch(()=>set([]))},[])
  return <>
    <label>Chat scope<select value={scope} onChange={e=>choose(e.target.value)}>
      <option value="">Personal</option>{families.map(f=><option key={f.id} value={f.id}>Family · {f.name}</option>)}
    </select></label>
    {scope?<FamilyChat key={scope} scope={scope}/>:<PrivateChat {...props}/>}
  </>
}

type Contribution={label:string;received_paise:number;eligible_pledged_paise:number}
type Shared={preview:string;data:{goals:Contribution[];bills:Contribution[]}}
function FamilyChat({scope}:{scope:string}){
  const [reply,set]=useState<Contribution[]>()
  const [busy,wait]=useState(false)
  const [error,fail]=useState(false)
  return <section className="personal-chat"><h2>Family chat</h2>
    <p>Ask about shared goals, bills or contributions. Private income and documents stay hidden.</p>
    <form onSubmit={async e=>{
      e.preventDefault()
      const question=String(new FormData(e.currentTarget).get('question'))
      wait(true);set(undefined);fail(false)
      try{
        const path='/planning/report?family='+encodeURIComponent(scope)
        const first=await request<Shared>(path)
        const {data}=await request<Shared>(path+'&preview='+encodeURIComponent(first.preview))
        set(/goal/i.test(question)?data.goals:/bill/i.test(question)?data.bills:[...data.goals,...data.bills])
      }catch{fail(true)}finally{wait(false)}
    }}>
      <label>Family question<input name="question" required disabled={busy} onChange={()=>set(undefined)}/></label>
      <button disabled={busy}>Ask family</button>
    </form>
    {error&&<p role="alert">Shared access or figures changed. Ask again.</p>}
    {reply&&<div aria-live="polite"><p>{reply.length?'Source · Shared family plan':'No shared contributions found.'}</p>
      {reply.map((r,i)=><p key={i}>{r.label} · Received {money(r.received_paise)} · Promised {money(r.eligible_pledged_paise)}</p>)}</div>}
  </section>
}
function PrivateChat({session,navigate,onSessionExpired}:Props){
  const {config,review}=useContext(AI)
  const [data,load]=useState<Snapshot>()
  const [turns,update]=useState<Turn[]>([])
  const log=useRef<HTMLDivElement>(null)
  useEffect(()=>{if(log.current)log.current.scrollTop=log.current.scrollHeight},[turns])
  const [selection,select]=useState('')
  const [question,type]=useState('')
  const scope=useRef<{selection:string;ids:string[]}|undefined>(undefined)
  const [field,choose]=useState('')
  const [pending,preview]=useState<Edit>()
  const [busy,wait]=useState(false)
  const heading=useRef<HTMLHeadingElement>(null)
  const message=useRef<HTMLInputElement>(null)
  const reviewing=useRef(false)
  useEffect(()=>{
    if(busy)return
    if(pending)heading.current?.focus()
    else if(reviewing.current)message.current?.focus()
    reviewing.current=!!pending
  },[pending,busy])
  const [error,fail]=useState('')
  const [includeFinances,setIncludeFinances]=useState(false)
  const [searchDocuments,setSearchDocuments]=useState(false)
  const headers={'Content-Type':'application/json','X-CSRF-Token':session.csrf_token}
  const rows=data?[...data.items,...data.events]:[]
  const current=rows.find(row=>keyOf(row)===selection)
  const tell=(question:string,reply:string,sources?:Source[])=>update(old=>[...old.slice(-19),{question,reply,sources}])
  async function refresh(){
    const [items,events,summary]=await Promise.all([
      request<Snapshot['items']>('/instruments'),request<Snapshot['events']>('/inventory/events'),
      request<Snapshot['summary']>('/inventory/summary')])
    const snapshot={items:items.filter(i=>!i.archived),events:events.filter(e=>e.status!=='cancelled'),summary}
    load(snapshot)
    return snapshot
  }
  async function run(fn:()=>Promise<unknown>){
    wait(true);fail('')
    try{await fn()}catch(e){
      if(e instanceof SessionError)return onSessionExpired()
      if(e instanceof ApiError && e.status===409){
        preview(undefined)
        fail('This record changed or the correction conflicts with existing payments. Refresh and review again.')
        await refresh().catch(()=>load(undefined))
      }else fail(e instanceof ApiError?'Could not complete the request. Check your inputs and connection.':
        e instanceof Error?e.message:'Try again.')
    }finally{wait(false)}
  }
  useEffect(()=>{void run(refresh)},[])
  function reset(){
    scope.current=undefined
    preview(undefined);choose('');type('');fail('');select('')
  }
  function ask(input:string,hosted=false){
    const q=input.trim()
    if(!q)return
    preview(undefined)
    if(!hosted&&/guaranteed?.*(return|profit)|risk.free investment/i.test(q)){
      tell(q,'Investment returns can vary. Illustrative example only · ₹10,000 growing at an assumed 5% over one year would reach ₹10,500 before taxes and fees. A 5% loss would leave ₹9,500. Neither outcome is guaranteed.')
      type('')
      return
    }
    if(!hosted&&/explain emi|what is (an )?emi|emi example/i.test(q)){
      tell(q,'Illustrative example · An EMI is a regular loan payment. On ₹10,000 at 12% annual interest, the first month costs ₹100 in interest (₹10,000 × 12% ÷ 12). From a ₹1,000 instalment, ₹900 repays principal, leaving ₹9,100. Next month interest falls to ₹91 assuming the same rate.')
      type('')
      return
    }
    void run(async()=>{
      if(hosted&&config){
        const result=await review<{answer:string;sources:Source[]}>('/assistant/chat-preview',{
          question:q,include_finances:includeFinances,search_documents:searchDocuments,
          instrument_id:current&&isItem(current)?current.id:null},config)
        if(!result)return
        tell(q,'AI answer · '+result.answer+'\nNo changes made.',result.sources)
      }else{
        const snapshot=await refresh()
        const records=[...snapshot.items,...snapshot.events]
        const selected=records.find(row=>keyOf(row)===selection)
        const command=q.match(/^(?:set|change|update|correct|rename)\s+(.+?)\s+(?:to|=)\s+(.+)$/i)
        if(command){
          if(selection&&!selected)throw Error('Selection is no longer available. Choose the record again.')
          const target=command[1].toLowerCase()
          const matches=records.flatMap(row=>{
            if(selected&&keyOf(selected)!==keyOf(row))return []
            const label=row.label.toLowerCase()
            return options(row).filter(f=>{
              const title=f.title.toLowerCase()
              const aliases=title==='current value'?[title,'balance','value']:title==='expected amount'?[title,'amount']:[title]
              if(/^rename /i.test(q))return f.key==='label'&&target===label
              return aliases.some(a=>target===label+' '+a||target===a+' of '+label||(selected&&target===a))||
                (target===label&&['amount_paise','gross_paise'].includes(f.key))
            }).map(f=>({row,field:f.key}))
          })
          if(matches.length!==1)throw Error('Choose one record below and use Correct a record to specify the field.')
          const {row,field}=matches[0]
          preview(propose(row,field,command[2],snapshot.summary.as_of))
          select(keyOf(row));choose('')
          tell(q,'Review the proposed correction below.')
        }else if(/why.*(cash|balance)|(?:cash|balance).*chang|which policy|largest cause/i.test(q)){
          if(selection&&!selected)throw Error('Choose a current account to compare balances.')
          const account=selected&&isItem(selected)&&selected.category==='account'?selected.id:''
          const report=await request<Breakdown>('/guidance/changes'+(account?'?account='+account:''))
          const follow=/which policy|largest cause/i.test(q)
          const previous=scope.current
          if(follow&&(!previous||previous.selection!==selection))throw Error('Ask why cash changed for this selection first.')
          const eligible=follow?report.entries.filter(r=>previous?.ids.includes(r.id)):report.entries
          if(!follow)scope.current={selection,ids:eligible.map(r=>r.id)}
          const entries=/which policy/i.test(q)?eligible.filter(r=>/insurance|policy|premium/i.test(r.product+' '+r.label)).slice(0,1):
            follow?eligible.slice(0,1):eligible
          const balances=report.observations.map(r=>r.day+' · '+money(r.amount)).join(' → ')
          const reply=(balances?balances+'\n':'')+report.start+' to '+report.end+' · Recorded cash flow '+money(report.recorded)+
            (report.change===null?' · Select an account with two dated balances to compare observations.':
              ' · Balance change '+money(report.change)+' · Unexplained '+money(report.remainder))+
            (entries.length?'':' · No matching settled entries.')
          update(old=>[...old.slice(-19),{question:q,reply,entries}])
        }else if(/history|previous values/i.test(q)&&selected&&isItem(selected)){
          const values=await request<{observed_on:string;amount_paise:number|null}[]>('/instruments/'+selected.id+'/valuations')
          tell(q,selected.label+' · valuation history\n'+(values.map(v=>v.observed_on+' · '+money(v.amount_paise)).join('\n')||'No dated values.'))
        }else if(/forecast|shortfall|cash gap|duplicate subscriptions/i.test(q)){
          const p=await request<Projection>('/assistant/explain')
          tell(q,(p.gap_date?'First projected gap '+money(p.gap_paise)+' on '+p.gap_date:p.missing.length?'Insufficient information to rule out a gap.':'No projected gap in the next 30 days from known inputs.')+
            (p.missing.length?'\nMissing inputs: '+p.missing.join(', '):'')+'\nPossible duplicate subscriptions: '+(p.duplicates.join(', ')||'none'))
        }else tell(q,answer(q,snapshot,selected))
      }
      type('')
    })
  }
  return <section className="personal-chat">
    <div className="heading"><h2>Chat</h2><button className="link" disabled={busy} onClick={()=>{
      update([]);reset()
    }}>Clear chat</button></div>
    <p>Ask about your own records or try “Set Home value to 75,00,000”. Only confirmed corrections are saved. This conversation clears when you leave.</p>
    <div className="actions">{['Explain EMI','Guaranteed investment return?','Why did cash change?','Net worth','Upcoming bills','Income','Forecast','My money'].map(q=>
      <button key={q} disabled={busy||!!pending} onClick={()=>ask(q)}>{q}</button>)}</div>
    <div ref={log} role="log" aria-label="Conversation" aria-live="polite">
      {turns.map((t,i)=><article key={i}><strong>{t.question}</strong><p>{t.reply}</p>{t.entries?.map((r,i)=><button key={i} className="link" onClick={()=>navigate('inventory:'+r.instrument)}>
          {r.day} · {r.source} · {r.label} · {money(r.amount)}</button>)}{!!t.sources?.length&&<ul aria-label="Document sources">
        {t.sources.map((source,index)=><li key={source.document_id+'-'+index}>
          <strong>{source.name} · page {source.page}</strong><br/>{source.text}
        </li>)}
      </ul>}</article>)}
    </div>
    {error&&<div><p role="alert">{error}</p><button disabled={busy} onClick={()=>void run(refresh)}>Refresh records</button></div>}
    {busy&&<p role="status">Checking…</p>}
    {pending?<article className="panel">
      <h3 ref={heading} tabIndex={-1}>Review correction</h3><p>{pending.description}</p>
      <p>Changes may affect forecasts and existing shared views. A new valuation keeps earlier observations.</p>
      <div className="actions"><button disabled={busy} onClick={()=>void run(async()=>{
        await request(pending.path,{method:pending.method,headers,body:JSON.stringify(pending.body)})
        tell('Correction saved',pending.description)
        preview(undefined);choose('');type('')
        window.dispatchEvent(new Event('records-changed'))
        await refresh()
      })}>Confirm correction</button>
      <button disabled={busy} className="link" onClick={()=>{preview(undefined);tell('Cancelled','No changes made.')}}>Cancel</button></div>
    </article>:<>
      <label>Personal record<select value={selection} disabled={busy} onChange={e=>{scope.current=undefined;select(e.target.value);choose('');fail('');type('')}}>
        <option value="">No selection</option>
        {rows.map(row=><option key={keyOf(row)} value={keyOf(row)}>{describe(row)} · {row.id.slice(-6)}</option>)}
      </select></label>
      {current&&<button disabled={busy} onClick={()=>choose(options(current)[0].key)}>Correct a record</button>}
      {current&&field&&data&&<form onSubmit={e=>{
        e.preventDefault()
        const input=String(new FormData(e.currentTarget).get('value'))
        fail('')
        try{preview(propose(current,field,input,data.summary.as_of))}
        catch(err){fail((err as Error).message)}
      }}>
        <label>Field to correct<select value={field} onChange={e=>choose(e.target.value)}>
          {options(current).map(f=><option key={f.key} value={f.key}>{f.title}</option>)}
        </select></label>
        <label>New value{field.endsWith('_paise')?' in INR':''}
          <input key={field} name="value" required type={/(_on|_date)$/.test(field)?'date':'text'}
            inputMode={field.endsWith('_paise')?'decimal':'text'} placeholder={field==='certainty'?'confirmed or estimated':''}/></label>
        <button disabled={busy}>Preview correction</button>
      </form>}
      <form onSubmit={e=>{e.preventDefault();ask(question)}}>
        <label>Your message<input ref={message} value={question} onChange={e=>type(e.target.value)} disabled={busy} maxLength={1000} required placeholder="What is my net worth?"/></label>
        <button disabled={busy||!question.trim()}>Send locally</button>
        {config?<><label><input type="checkbox" checked={includeFinances}
          onChange={e=>setIncludeFinances(e.target.checked)}/>Include my current finances</label>
          {includeFinances&&<p>Shares your personal balances and cash-flow summary, recent activity, upcoming payments and records matching your question.</p>}
          <label><input type="checkbox" checked={searchDocuments}
          onChange={e=>setSearchDocuments(e.target.checked)}/>Search my documents</label>
          {searchDocuments&&<p>Search runs locally. The provider receives file names and up to six matching excerpts from {current&&isItem(current)?'documents linked to the selected record':'your private documents'}.</p>}
          <p>Share once with {config.provider} ({config.model}) · your message
          {current&&isItem(current)?' plus the selected name, type, category, value and date':''}{includeFinances?' and your personal finance summary':''}{searchDocuments?' and matching excerpts':''}. No chat history. Charges may apply.</p>
          <button type="button" disabled={busy||!question.trim()} onClick={()=>ask(question,true)}>Share once and ask AI</button></>:
          <button type="button" className="link" onClick={()=>navigate('account')}>Configure AI for broader questions</button>}
      </form>
    </>}
    <p>Use the dedicated screens for loan schedules, document corrections and shared plans.</p>
    <div className="actions">{['Loans','Documents','Family','Calendar'].map(name=>
      <button className="link" key={name} onClick={()=>navigate(name.toLowerCase())}>Open {name}</button>)}</div>
  </section>
}
