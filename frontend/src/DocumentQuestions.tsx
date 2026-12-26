import {AI} from "./DocumentAI"
import {Advisor} from './Assistant'
import React, {useEffect,useState} from 'react'
import {request,SessionError} from './api'

type Profile = {id:string;model:string;status:string}
type Citation = {id:string;page:number;text:string}
type Answer = {model:string;document:string;summary:string;citations:Citation[];missing:string[];conflicts:string[]}
type Props = {
  loan:boolean;path:string;revision:string|null;pages:number[];csrf:string
  refresh:()=>void;settings:()=>void;expired:()=>void
}

export function DocumentQuestions({loan,path,revision,pages,csrf,refresh,settings,expired}:Props) {
  const {mode}=React.useContext(AI)
  const [profile,setProfile] = useState<Profile|null>()
  const [answer,setAnswer] = useState<Answer>()
  const [source,setSource] = useState<Citation>()
  const [question,setQuestion] = useState('')
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const headers = {'Content-Type':'application/json','X-CSRF-Token':csrf}
  useEffect(()=>{
    const controller = new AbortController()
    request<Profile[]>('/model-profiles',{signal:controller.signal}).then(list=>{
      setProfile(list.find(p=>p.status==='active')??null)
    }).catch(reason=>{
      if (!controller.signal.aborted) fail(reason)
    })
    return ()=>controller.abort()
  },[])
  function fail(reason:unknown) {
    setAnswer(undefined);setSource(undefined)
    if (reason instanceof SessionError) return expired()
    setError('Could not verify this file or profile. Reopen the file and check your model settings.')
  }
  async function run(action:()=>Promise<void>) {
    setBusy(true);setError('');setSource(undefined)
    try {await action()} catch(reason) {fail(reason)} finally {setBusy(false)}
  }
  if(mode!=="local")return <p>Offline questions are unavailable. Select Local only in AI models and privacy to use them.</p>
  return <section className="panel" aria-label="Document questions">
    <h3>Ask about this file</h3>
    {error && <p role="alert">{error}</p>}
    {!revision ? <>
      <p>This file needs a search index before you can ask questions.</p>
      <button disabled={busy} onClick={()=>run(async()=>{
        await request(path+'/index',{method:'POST',headers});refresh()
      })}>Index this file</button>
    </> : <>
      <p>{pages.length?'Partial index · check original pages '+pages.join(', '):'Ready to search'}</p>
      {profile===undefined ? <p>Checking profile…</p> : !profile || profile.model==='hosted-demo' ?
        <button onClick={settings}>Choose an offline profile in Account</button> :
        <form onSubmit={e=>{
          e.preventDefault()
          setAnswer(undefined)
          void run(async()=>setAnswer(await request<Answer>(path+'/questions',{method:'POST',headers,
            body:JSON.stringify({question,profile_id:profile.id,revision,allow_once:true})})))
        }}>
          <p>Using {profile.model} offline. Only this file is searched. Answers do not update records.</p>
          <label>Your question<input required maxLength={400} disabled={busy} value={question}
            placeholder="What is my EMI?" onChange={e=>{
              setQuestion(e.target.value);setAnswer(undefined);setSource(undefined)
            }}/></label>
          <button disabled={busy || !question.trim()}>Allow once and ask</button>
        </form>}
      {loan && profile && profile.model!=="hosted-demo" && <Advisor path={path} profile={profile.id} csrf={csrf} revision={revision}/>}
      {busy && <p role="status">Checking evidence…</p>}
      {answer && <article aria-live="polite">
        <p><strong>{answer.document} · {answer.model}</strong></p>
        <p>{answer.summary}</p>
        {!!answer.missing.length && <p>Not found in readable text · {answer.missing.join(', ')}</p>}
        {!!answer.conflicts.length && <p>Different entries found · {answer.conflicts.join(', ')}. Check each source.</p>}
        {answer.citations.map((c,i)=><button className="link" key={c.id} disabled={busy}
          onClick={()=>run(async()=>setSource(await request<Citation>(path+'/citations/'+c.id)))}>
          Source {i+1} · page {c.page}</button>)}
        {source && <blockquote>Page {source.page} · {source.text}</blockquote>}
        <button disabled={busy} onClick={()=>{setQuestion('');setAnswer(undefined);setSource(undefined)}}>Clear answer</button>
      </article>}
    </>}
  </section>
}
