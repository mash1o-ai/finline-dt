import React, {createContext, useContext, useEffect, useState} from 'react'
import {ApiError,request,SessionError,type Session} from './api'
import {TaskDialog} from './TaskDialog'
import {money} from './Dashboard'

import {Disclosure,reviewer,type Pending,type ReviewRequest} from './Disclosure'

type Mode='disabled'|'local'|'hosted'
const defaultBase = (provider:string) => provider==='claude'?'https://api.anthropic.com/v1':'https://api.openai.com/v1'
type Config = {base_url?:string; provider:string; model:string; api_key?:string}
type Source = {page:number;quote:string}
type Item = Source & {label:string;category:string;kind:string;duplicate:boolean;amount_paise:number|null;observed_on:string|null}
type Review = {answer:string;sources:Source[];items:Item[]}
export const AI = createContext<{
  unavailable?:boolean; mode?:Mode; choose:(value:Mode)=>Promise<void>; review:ReviewRequest
  stored?:Config; config?:Config; set:(value?:Config)=>void; persist:(value?:Config)=>Promise<void>
}>({choose:async()=>{},review:async()=>undefined,set:()=>{},persist:async()=>{}})

export function AIProvider({children,session}:{children:React.ReactNode;session:Session}){
  const [unavailable,setUnavailable]=useState(false)
  const [mode,select]=useState<Mode>()
  const [pending,open]=useState<Pending>()
  async function choose(mode:Mode){
    await request('/hosted-model/mode',{method:'PUT',body:JSON.stringify({mode}),
      headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token}})
    select(mode)
  }
  const [config,set] = useState<Config>()
  useEffect(()=>{
    const controller=new AbortController()
    request<{mode:Mode}>('/hosted-model/mode',{signal:controller.signal})
      .then(data=>{if(!controller.signal.aborted)select(data.mode)})
      .catch(()=>{if(!controller.signal.aborted)setUnavailable(true)})
    request<{profile:Config|null}>('/hosted-model',{signal:controller.signal})
      .then(({profile})=>{if(!controller.signal.aborted)set(profile??undefined)})
      .catch(()=>{})
    return ()=>controller.abort()
  },[])
  async function persist(value?:Config){
    const headers={'Content-Type':'application/json','X-CSRF-Token':session.csrf_token}
    if(value){
      const {profile}=await request<{profile:Config}>('/hosted-model',{
        method:'PUT',headers,body:JSON.stringify({...value,allow_once:false})
      })
      set(profile)
    }else{
      await request('/hosted-model',{method:'DELETE',headers})
      set(undefined)
    }
  }
  return <AI.Provider value={{unavailable,mode,choose,stored:config,config:mode==='hosted'?config:undefined,
    set,persist,review:reviewer(session.csrf_token,open)}}>
    {children}
    {pending&&<Disclosure preview={pending.preview} finish={accepted=>{
      open(undefined)
      pending.finish(accepted)
    }}/>}
  </AI.Provider>
}

const testMessages={
  connected:'Connection successful. The model returned the expected JSON response.',
  credentials:'Access denied. Check the API key and model permissions.',
  endpoint:'Endpoint or model not found. Check the provider URL and model ID.',
  quota:'Rate limit or quota reached. Check billing or try again later.',
  format:'The model could not complete the JSON test. Check the API format and choose a text model.',
  timeout:'The provider timed out. Try again later.',
  unavailable:'Could not reach the provider. Check the public HTTPS URL and provider availability.'
}
type Check=keyof typeof testMessages

export function ProviderSettings({csrf,expired}:{csrf:string;expired:()=>void}){
  const {stored:config,set,persist,mode,choose,unavailable}=useContext(AI)
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const [editing,edit]=useState(false)
  const [provider,format]=useState('openai')
  const [base,url]=useState(defaultBase('openai'))
  const [result,show]=useState<Check|'testing'>()
  const reset=()=>{show(undefined);fail('')}
  async function test(value:Config){
    wait(true);fail('');show('testing')
    try{
      const data=await request<{result:Check}>('/hosted-model/test',{
        method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
        body:JSON.stringify({...value,allow_once:true})
      })
      show(data.result)
    }catch(err){
      show(undefined)
      if(err instanceof SessionError)return expired()
      const code=err instanceof ApiError?err.status:0
      fail(code===422?'Check your provider URL, format, model ID and key.':
        code===409?'The saved profile changed. Reload before testing.':
        code===403?'Enable Hosted with approval before testing.':'Unable to run the test. Try again later.')
    }finally{wait(false)}
  }
  const testControl=mode==='hosted'&&<div className="provider-check">
    <p>Send one short JSON test to this model. No financial records or documents are sent. Provider charges may apply.</p>
    <button type="button" disabled={busy} onClick={e=>{
      const form=e.currentTarget.form
      if(!form){if(config)void test(config);return}
      if(!form.reportValidity())return
      const data=new FormData(form)
      void test({provider,base_url:base.trim(),model:String(data.get('model')).trim(),api_key:String(data.get('key')).trim()})
    }}>{result==='testing'?'Testing…':'Test connection'}</button>
    {result&&<p role="status" className={result==='connected'?'positive':result==='testing'?'':'negative'}>
      {result==='testing'?'Waiting for a model response…':testMessages[result]}
    </p>}
  </div>
  async function change(value?:Config){
    wait(true);reset()
    try{await persist(value);edit(false);format('openai');url(defaultBase('openai'))}
    catch(err){fail(err instanceof ApiError && err.status===422?'Check the API format, HTTPS URL, model ID and key.':'Unable to save AI settings. For a local install, check FINLIFE_AI_ENCRYPTION_KEY on the backend.')}
    finally{wait(false)}
  }
  if(unavailable)return <p role="alert">AI settings could not be verified. Reload before using AI. Manual entry and reports remain available.</p>
  return <section>
    <label>AI processing
      <select disabled={busy||!mode} value={mode??''} onChange={event=>{
        wait(true);reset()
        choose(event.target.value as Mode).catch(()=>fail('Could not save your choice. Try again.')).finally(()=>wait(false))
      }}>
        {!mode&&<option value="">Checking settings…</option>}
        <option value="local">Local only</option>
        <option value="hosted">Hosted with approval</option>
        <option value="disabled">AI off</option>
      </select>
    </label>
    <p role="status">{mode==='disabled'?'AI is off. Manual entry and reports remain available.':
      mode==='local'?'Offline summaries only. No data goes to a provider.':
      mode==='hosted'?'Review the data before each request. Offline summaries are paused.':''}</p>
    {(mode==='hosted'||config)&&<>
    <h3>Chat and document AI · optional</h3>
    <p>A saved model is available in Chat and Documents after sign-in. The server encrypts the key. You approve each request before any data is sent to the provider.</p>
    {config && !editing ? <>
      <p role="status">{config.api_key?'Configured for this tab':'Saved to your account'} · {config.provider} · {config.model}<br/>{config.base_url??defaultBase(config.provider)}</p>
      <button type="button" disabled={busy} onClick={()=>{
        reset();format(config.provider);url(config.base_url??defaultBase(config.provider));edit(true);fail('')
      }}>Edit API configuration</button>
      <button type="button" disabled={busy} onClick={()=>{reset();config.api_key?set(undefined):void change()}}>Clear API configuration</button>
      {testControl}
    </> : <form className="provider-settings" onChange={reset} onSubmit={e=>{
      e.preventDefault()
      if(busy)return
      reset()
      const data=new FormData(e.currentTarget)
      const destination=new URL(base)
      if(destination.username||destination.password||destination.search||destination.hash||
        destination.port||!destination.hostname.includes('.')||/^[0-9.]+$/.test(destination.hostname)){
        fail('Use a public HTTPS URL without credentials, custom ports, queries or fragments.')
        return
      }
      const value={provider,base_url:base.trim(),model:String(data.get('model')).trim(),api_key:String(data.get('key')).trim()}
      if((e.nativeEvent as SubmitEvent).submitter?.getAttribute('value')==='tab'){set(value);edit(false);fail('')}
      else void change(value)
    }}>
      <label>API provider<select disabled={busy} name="provider" value={provider} onChange={e=>{
        format(e.target.value);url(defaultBase(e.target.value))
      }}>
        <option value="openai">OpenAI compatible</option>
        <option value="claude">Claude compatible</option>
      </select></label>
      <label>Provider URL<input disabled={busy} type="url" required pattern="https://.+" maxLength={512}
        value={base} onChange={e=>url(e.target.value)} autoComplete="off"/></label>
      <small>Use a trusted public HTTPS base including the API version. FinLife appends {provider==='claude'?'/messages':'/chat/completions'} unless already included. No passwords or query parameters.</small>
      {provider==='openai'&&/^https:\/\/generativelanguage\.googleapis\.com\/v1beta\/?$/.test(base)&&
        <p>For Gemini chat use https://generativelanguage.googleapis.com/v1beta/openai and a text model.</p>}
      <button type="button" disabled={busy} onClick={()=>{reset();url(defaultBase(provider))}}>Use official URL</button>
      <label>Model ID<input disabled={busy} name="model" defaultValue={config?.model} required pattern="[A-Za-z0-9._:\/\-]{1,100}"/></label>
      <label>API key<input disabled={busy} key={provider+base} name="key" required type="password" autoComplete="off" minLength={8} maxLength={512}/></label>
      <small>Enter a key for this destination. Changing the URL clears the key field.</small>
      {testControl}
      {editing&&<button type="button" disabled={busy} onClick={()=>{edit(false);reset()}}>Cancel edit</button>}
      <button disabled={busy}>Save to my account</button>
      <button value="tab" disabled={busy}>Use in this tab</button>
    </form>}
    </>}
    {error&&<p role="alert">{error}</p>}
  </section>
}

export function DocumentAI({id,revision,csrf,expired,refresh}:{
  id:string;revision:string;csrf:string;expired:()=>void;refresh:()=>void
}){
  const {config,review}=useContext(AI)
  const [result,show]=useState<Review>()
  const [busy,wait]=useState(false)
  const [message,set]=useState('')
  const [question,edit]=useState('')
  const [saved,mark]=useState<string[]>([])
  const headers={'Content-Type':'application/json','X-CSRF-Token':csrf}
  const trigger=React.useRef<HTMLButtonElement>(null)
  const cancelled=React.useRef(false)
  useEffect(()=>{
    if(!busy&&cancelled.current){
      cancelled.current=false
      trigger.current?.focus()
    }
  },[busy])
  async function run(item?:Item){
    if(!config)return
    wait(true);set('')
    try {
      if(item){
        await request('/instruments',{method:'POST',headers,body:JSON.stringify({
          source_document:id,label:item.label,category:item.category,kind:item.kind,
          initial_valuation:item.amount_paise===null?null:{amount_paise:item.amount_paise,observed_on:item.observed_on}
        })})
        mark(prev=>[...prev,item.label]);refresh()
      }else{
        show(undefined)
        const answer=await review<Review>('/documents/'+id+'/ai-preview',{revision,question:question.trim()},config)
        cancelled.current=!answer
        show(answer)
      }
    }catch(e){
      if(e instanceof SessionError)return expired()
      set(e instanceof ApiError && e.status===409?'Possible duplicate or changed file. Check My money before retrying.':
        'Could not verify the result. Check the provider, key, model, file size and readable pages.')
    }finally{wait(false)}
  }
  if(!config)return <p>For optional OpenAI or Claude analysis, configure Document AI in Account and data → AI models and privacy.</p>
  return <TaskDialog title="Extract items or ask AI">
    <p>This sends all indexed text from this file, including personal and financial details, and your question to {config.provider} ({config.model}). Charges may apply. Use Import multiple investments for securities.</p>
    <label>Question for provider (leave blank to extract items)
      <input disabled={busy} maxLength={500} value={question} onChange={e=>{edit(e.target.value);show(undefined);set('')}}/>
    </label>
    <button ref={trigger} disabled={busy} onClick={()=>run()}>{busy?'Working…':question.trim()?'Share once and ask':'Share once and extract items'}</button>
    {message && <p role="alert">{message}</p>}
    {result && <>
      <p>Verify against the original. AI may make mistakes. Nothing is added until you approve each item.</p>
      {question.trim()?<p>{result.answer}</p>:!result.items.length && <p>No supported items verified.</p>}
      {result.sources.map((s,i)=><p key={i}>Page {s.page} · {s.quote}</p>)}
      {result.items.map((item,i)=><article key={i} className="panel">
        <h4>{item.label} · {item.kind}</h4>
        <p>Page {item.page} · {item.quote}</p>
        <p>{item.observed_on?money(item.amount_paise)+' on '+item.observed_on:'No verified valuation'}</p>
        {saved.includes(item.label)?<p>Saved in My money</p>:item.duplicate?<p>Possible duplicate · skipped</p>:
          <button disabled={busy} onClick={()=>run(item)}>Create private item</button>}
      </article>)}
    </>}
  </TaskDialog>
}
