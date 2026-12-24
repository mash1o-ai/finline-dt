import React, {useEffect, useState} from 'react'
import {ApiError, request, SessionError} from './api'
import {TaskDialog} from './TaskDialog'

type Review = {records:number; documents:number; rules:number; snapshot:string}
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
  async function save(action:'demo'|'reset',form:HTMLFormElement){
    if(busy)return
    const data=new FormData(form)
    const body=action==='reset'?JSON.stringify({
      confirmation:data.get('confirmation'),password:data.get('password'),snapshot:review?.snapshot
    }):undefined
    form.reset()
    setBusy(true)
    setError('')
    try{
      await request('/me/finances/'+action,{method:'POST',headers:{
        'X-CSRF-Token':csrf,'Content-Type':'application/json'
      },body})
      navigate('dashboard')
    }catch(reason){
      if(reason instanceof SessionError)return expired()
      const status=reason instanceof ApiError?reason.status:0
      if(status===409){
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
      <TaskDialog title="Reset personal finances" error={error} onActive={()=>setError('')}>
        <form onSubmit={e=>{e.preventDefault();void save('reset',e.currentTarget)}}>
          <p><strong>This permanently clears all personal finances, including real and demo entries.</strong></p>
          <p>{review.records} records, {review.documents} documents and {review.rules} rules will be removed along with balances, payments, schedules, forecasts based on them and sharing links.</p>
          <p>Your login, family membership, household plans, contributions, settings and support history stay. Existing backups and downloaded files are unaffected.</p>
          <p>Save any documents and download your records first. This action cannot be undone here.</p>
          <label>Type RESET to confirm<input name="confirmation" required pattern="RESET" autoComplete="off"/></label>
          <label>Current passphrase<input name="password" required type="password" autoComplete="current-password"/></label>
          <button className="reset-finances" disabled={busy}>{busy?'Clearing…':'Clear all personal finances'}</button>
        </form>
      </TaskDialog>
    </>}
  </section>
}
