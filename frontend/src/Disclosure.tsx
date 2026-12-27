import React,{useEffect,useRef} from 'react'
import {request} from './api'

type Preview = {
  base_url?:string; purpose:string; provider:string; model:string; approval:string
  evidence:Record<string,unknown>; expires_in_seconds:number
}
export type Pending = {preview:Preview; finish:(approved:boolean)=>void}
export type ReviewRequest = <T>(path:string, body:object, provider:object, nested?:boolean)=>Promise<T|undefined>

export function reviewer(csrf:string, open:(pending:Pending)=>void):ReviewRequest {
  return async function review<T>(path:string,body:object,provider:object,nested=false){
    function send<R>(consent:object){
      const profile={...provider,...consent}
      return request<R>(path,{
        method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},
        body:JSON.stringify({...body,...(nested?{provider:profile}:profile)})
      })
    }
    const trigger=document.activeElement
    const preview=await send<Preview>({allow_once:false,preview_only:true})
    const accepted=await new Promise<boolean>(finish=>open({preview,finish}))
    try {
      if(accepted)return await send<T>({allow_once:true,approval:preview.approval})
      await request('/hosted-model/preview',{method:'DELETE',headers:{'X-CSRF-Token':csrf}})
    } finally {
      requestAnimationFrame(()=>{
        if(trigger instanceof HTMLElement && document.activeElement===document.body)trigger.focus()
      })
    }
  }
}

export function Disclosure({preview,finish}:Pending){
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{ref.current?.showModal()},[])
  return <dialog className="task-dialog disclosure" ref={ref} aria-labelledby="disclosure-title"
    onClose={()=>finish(ref.current?.returnValue==='send')}>
    <h2 id="disclosure-title">Review before sharing</h2>
    <p><strong>{preview.provider} · {preview.model}</strong><br/>Destination · {preview.base_url || (preview.provider==='claude'?'https://api.anthropic.com/v1':'https://api.openai.com/v1')}<br/>{preview.purpose}</p>
    <p>Only the data below goes to this provider. Amounts marked paise use 100 paise per rupee.
      Check for sensitive details. Charges may apply. This review expires in {preview.expires_in_seconds/60} minutes.</p>
    <div className="disclosure-data" tabIndex={0} role="region" aria-label="Data to be shared">
      {Object.entries(preview.evidence).map(([field,value])=><section key={field}>
        <h3>{field.replaceAll('_',' ')}</h3>
        <pre>{typeof value==='string'?value:JSON.stringify(value,null,2)}</pre>
      </section>)}
    </div>
    <form method="dialog" onSubmit={event=>event.stopPropagation()}>
      <button value="cancel">Cancel sharing</button>
      <button value="send">Approve and send</button>
    </form>
  </dialog>
}
