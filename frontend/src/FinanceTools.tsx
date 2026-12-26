import React, {useEffect, useState} from 'react'
import {ApiError, request, SessionError} from './api'
import {TaskDialog} from './TaskDialog'

type Version={id:string;created:number;expires:number;records:number;documents:number;rules:number}
const timestamp=(value:number)=>new Date(value*1000).toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short'})
type Review = {versions:Version[];records:number; documents:number; rules:number; snapshot:string}
type Props = {csrf:string; navigate:(page:string)=>void; expired:()=>void; account?:boolean}

export function FinanceTools({csrf,navigate,expired,account}:Props){
  const [review,setReview]=useState<Review>()
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [version,refresh]=useState(0)
  useEffect(()=>{
    if(!account)return
    const controller=new AbortController()
    request<Review>('/me/finances',{signal:controller.signal}).then(data=>{
      if(!controller.signal.aborted)setReview(data)
    }).catch(reason=>{
      if(controller.signal.aborted)return
      if(reason instanceof SessionError)expired()
      else setError('Unable to review your records. Reopen Account and data to try again.')
    })
    return ()=>controller.abort()
  },[account,version])
  async function save(action:'demo'|'reset'|'restore',form:HTMLFormElement,id?:string){
    if(busy)return
    const data=new FormData(form)
    const body=action!=='demo'?JSON.stringify({
      confirmation:data.get('confirmation'),password:data.get('password'),snapshot:action==='reset'?review?.snapshot:undefined
    }):undefined
    form.reset()
    setBusy(true)
    setError('')
    try{
      const destination=action==='restore'?'versions/'+id+'/restore':action
      await request('/me/finances/'+destination,{method:'POST',headers:{
        'X-CSRF-Token':csrf,'Content-Type':'application/json'
      },body})
      navigate('dashboard')
    }catch(reason){
      if(reason instanceof SessionError)return expired()
      const status=reason instanceof ApiError?reason.status:0
      if(status===404){setError('That version is no longer available. Reopen Account and data.')}else if(status===409){
        setError(action==='demo'?'Demo data needs an empty personal ledger. Your records were kept.':
          'Your records changed. Review the updated counts before confirming again.')
        refresh(v=>v+1)
      }else if(status===403)setError('Check your passphrase and try again.')
      else if(status===429)setError('Please wait a minute before trying again.')
      else setError('Could not confirm the result. Refresh your dashboard to check your records.')
    }finally{setBusy(false)}
  }
  const empty=review&&review.records===0&&review.rules===0
  return <section className="finance-tools" aria-label="Demo and reset">
    {account&&<><h3>Demo and reset</h3>
      {review?<p>{review.records} personal records · {review.documents} documents · {review.rules} calculation rules</p>:
        <p>{error||'Checking your records…'}</p>}
    </>}
    {!account&&<p>Explore a sample home, salary and bills on your private map.</p>}
    {(!account||empty)&&<TaskDialog title="Try demo data" error={error} onActive={()=>setError('')}>
      <form onSubmit={e=>{e.preventDefault();void save('demo',e.currentTarget)}}>
        <p>Explore four months of sample income and spending, a rental flat with a mortgage, a car, investments, insurance and upcoming bills.</p>
        <p>Examples are private and labelled “Demo”. They are saved in this account and included in reports. No family or other account is created.</p>
        <p>Use Account and data → Reset personal finances before entering real records. Reset removes all personal finances, including anything you add.</p>
        <button disabled={busy}>{busy?'Loading…':'Load demo data'}</button>
      </form>
    </TaskDialog>}
    {account&&review&&!empty&&<>
      <p>Demo data is available only on an empty ledger. To keep existing finances, try it with a separate empty account.</p>
      <TaskDialog id="reset-ledger" title="Reset personal finances" error={error} onActive={()=>setError('')}>
        <form onSubmit={e=>{e.preventDefault();void save('reset',e.currentTarget)}}>
          <p><strong>Clear all personal finances, including real and demo entries?</strong></p>
          <p>{review.records} records, {review.documents} documents and {review.rules} rules will be removed along with balances, payments, schedules, forecasts based on them and sharing links.</p>
          <p>Your login, family membership, household plans, contributions, settings and support history stay. Existing backups and downloaded files are unaffected.</p>
          <p>A private version including documents will be saved for 30 days. Restore it here into an empty ledger. Sharing permissions will stay off.</p>
          <label>Type RESET to confirm<input name="confirmation" required pattern="RESET" autoComplete="off"/></label>
          <label>Current passphrase<input name="password" required type="password" autoComplete="current-password"/></label>
          <button className="reset-finances" disabled={busy}>{busy?'Clearing…':'Clear all personal finances'}</button>
        </form>
      </TaskDialog>
    </>}
    {account&&review&&review.versions.length>0&&<article className="panel">
      <h3>Restore a version</h3>
      <p>Each reset saves a private copy for 30 days. Restored records start private. Repeating schedules resume from their saved dates.</p>
      {!empty&&<p>Reset the current ledger first to save it as another version. Restoring requires an empty ledger.</p>}
      {review.versions.map(v=><div className="plan-row" key={v.id}>
        <div><strong>{timestamp(v.created)} · {v.id.slice(0,6)}</strong>
          <small>{v.records} records · {v.documents} documents · {v.rules} rules</small>
          <small>Expires {timestamp(v.expires)}</small></div>
        {empty&&<TaskDialog title={'Restore '+v.id.slice(0,6)} error={error} onActive={()=>setError('')}>
          <form onSubmit={e=>{e.preventDefault();void save('restore',e.currentTarget,v.id)}}>
            <p>Restore {v.records} personal records and {v.documents} documents from {timestamp(v.created)}? Family permissions will remain off.</p>
            <label>Type RESTORE to confirm<input required pattern="RESTORE" name="confirmation" autoComplete="off"/></label>
            <label>Current passphrase<input required type="password" name="password" autoComplete="current-password"/></label>
            <button disabled={busy}>{busy?'Restoring…':'Restore personal finances'}</button>
          </form>
        </TaskDialog>}
      </div>)}
    </article>}
  </section>
}
