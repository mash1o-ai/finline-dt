import React, {createContext, useContext, useEffect, useState} from 'react'
import {ApiError,request,SessionError,type Session} from './api'
import {TaskDialog} from './TaskDialog'
import {money} from './Dashboard'

type Config = {provider:string; model:string; api_key?:string}
type Source = {page:number;quote:string}
type Item = Source & {label:string;category:string;kind:string;duplicate:boolean;amount_paise:number|null;observed_on:string|null}
type Review = {answer:string;sources:Source[];items:Item[]}
export const AI = createContext<{
  config?:Config; set:(value?:Config)=>void; persist:(value?:Config)=>Promise<void>
}>({set:()=>{},persist:async()=>{}})

export function AIProvider({children,session}:{children:React.ReactNode;session:Session}){
  const [config,set] = useState<Config>()
  useEffect(()=>{
    const controller=new AbortController()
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
  return <AI.Provider value={{config,set,persist}}>{children}</AI.Provider>
}

export function ProviderSettings(){
  const {config,set,persist}=useContext(AI)
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  async function change(value?:Config){
    wait(true);fail('')
    try{await persist(value)}
    catch{fail('Unable to save AI settings. For a local install, check FINLIFE_AI_ENCRYPTION_KEY on the backend.')}
    finally{wait(false)}
  }
  return <section>
    <h3>Document AI · optional</h3>
    <p>A saved model is available in Chat and Documents after sign-in. The server encrypts the key. You approve each request before any data is sent to the provider.</p>
    {config ? <>
      <p role="status">{config.api_key?'Configured for this tab':'Saved to your account'} · {config.provider} · {config.model}</p>
      <button type="button" disabled={busy} onClick={()=>config.api_key?set(undefined):void change()}>Clear API configuration</button>
    </> : <form onSubmit={e=>{
      e.preventDefault()
      const data=new FormData(e.currentTarget)
      const value={provider:String(data.get('provider')),model:String(data.get('model')).trim(),api_key:String(data.get('key')).trim()}
      if((e.nativeEvent as SubmitEvent).submitter?.getAttribute('value')==='tab')set(value)
      else void change(value)
      e.currentTarget.reset()
    }}>
      <label>API provider<select name="provider">
        <option value="openai">OpenAI · api.openai.com</option>
        <option value="claude">Claude · api.anthropic.com</option>
      </select></label>
      <label>Model ID<input name="model" required pattern="[A-Za-z0-9._:\-]{1,100}"/></label>
      <label>API key<input name="key" required type="password" autoComplete="off" minLength={8} maxLength={512}/></label>
      <button disabled={busy}>Save to my account</button>
      <button value="tab" disabled={busy}>Use in this tab</button>
    </form>}
    {error&&<p role="alert">{error}</p>}
  </section>
}

export function DocumentAI({id,revision,csrf,expired,refresh}:{
  id:string;revision:string;csrf:string;expired:()=>void;refresh:()=>void
}){
  const {config}=useContext(AI)
  const [result,show]=useState<Review>()
  const [busy,wait]=useState(false)
  const [message,set]=useState('')
  const [question,edit]=useState('')
  const [saved,mark]=useState<string[]>([])
  const headers={'Content-Type':'application/json','X-CSRF-Token':csrf}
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
        show(await request<Review>('/documents/'+id+'/ai-preview',{method:'POST',headers,
          body:JSON.stringify({...config,revision,question:question.trim(),allow_once:true})}))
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
    <button disabled={busy} onClick={()=>run()}>{busy?'Working…':question.trim()?'Share once and ask':'Share once and extract items'}</button>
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
