import { TaskDialog } from './TaskDialog'
import React,{useEffect,useState} from 'react'
import {ApiError,request,SessionError} from './api'

type Quote={
  revision:string; imported_units:string|null; offline:boolean; state:string
  listing:{symbol:string;exchange:string;currency:string;units:string;automatic:boolean}|null
  source:string|null; observed_at:string|null; native_value:string|null; unit_price:string|null
}

export function Pricing({path,csrf,revision,reload,expired}:{
  path:string;csrf:string;revision:number;reload:()=>void;expired:()=>void
}){
  const [quote,setQuote]=useState<Quote>()
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [editing,edit]=useState(false)
  const [now,tick]=useState(Date.now)
  useEffect(()=>{
    const timer=setInterval(()=>tick(Date.now()),60000)
    return ()=>clearInterval(timer)
  },[])
  useEffect(()=>{
    const controller=new AbortController()
    request<Quote>(path+'/quotes/latest',{signal:controller.signal}).then(setQuote).catch(e=>{
      if(!controller.signal.aborted) setError('Unable to load pricing. Refresh to retry.')
    })
    return ()=>controller.abort()
  },[path,revision])
  const listing=quote?.listing
  async function save(data?:FormData,bind=false){
    if(!quote)return
    setBusy(true);setError('')
    try{
      const field=(name:string)=>String(data?.get(name)||'').trim()
      const exchange=field('exchange')
      const params=bind?{symbol:field('symbol').toUpperCase(),units:field('units'),exchange,
        currency:['NSE','BSE'].includes(exchange)?'INR':'USD',automatic:data?.has('automatic'),confirmed:true}
        :data?{unit_price:field('price'),observed_at:new Date(field('time')).toISOString()}:{}
      const result=await request<Quote>(path+(bind?'/listing':'/quotes'),{
        method:bind?'PUT':'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf,'Idempotency-Key':crypto.randomUUID()},
        body:JSON.stringify({...params,revision:quote.revision})})
      setQuote(result);edit(false);tick(Date.now());reload()
    }catch(e){
      if(e instanceof SessionError)return expired()
      setError(e instanceof ApiError && e.status===409?'Holding changed. Review the latest units and confirm again.':
        'Check the listing, positive units and price. Quotes must be within 24 hours and newer than the last valuation.')
      reload()
    }finally{setBusy(false)}
  }
  const age=quote?.observed_at?Math.max(0,Math.floor((now-Date.parse(quote.observed_at))/60000)):0
  return <article className="panel">
    <h4>Market price</h4>
    {error && <p role="alert">{error}</p>}
    {listing && quote && <>
      <p><strong>{listing.symbol} · {listing.exchange}</strong> · {listing.units} units · {listing.currency}</p>
      {quote.observed_at && <p>{quote.source} · {quote.unit_price} per unit · {quote.native_value} {listing.currency} total<br/>
        {new Date(quote.observed_at).toLocaleString()} · {age<60?age+' min':Math.floor(age/60)+' h'} ago
        {(age>=1440 || quote.state==='stale') && ' · Stale'}</p>}
      {quote.offline && <p role="status">No matching feed price. Your last valuation is unchanged.</p>}
      {quote.state==='manual' && <p>A valuation or holding changed. Pricing is paused until you confirm again.</p>}
      <p>{listing.automatic?'Automatic refresh selected':'On-demand refresh'} · {listing.currency==='USD'?'No currency conversion. Updating marks INR totals incomplete.':'New prices update your totals and any shared values.'}</p>
      {!editing && <button onClick={()=>edit(true)}>Review listing</button>}
      {!editing && quote.state!=='manual' && <>
        <button disabled={busy} onClick={()=>void save()}>Refresh local price</button>
        <TaskDialog key={quote.revision} error={error} title="Enter a unit price">
          <form onSubmit={e=>{e.preventDefault();void save(new FormData(e.currentTarget))}}>
            <label>Unit price in {listing.currency}<input name="price" inputMode="decimal" required/></label>
            <label>Quoted at (local time)<input type="datetime-local" required name="time" step="1"/></label>
            <button disabled={busy}>Update holding value</button>
          </form>
        </TaskDialog>
      </>}
    </>}
    {quote && (!listing || editing) && <form key={quote.revision} onSubmit={e=>{e.preventDefault();void save(new FormData(e.currentTarget),true)}}>
      <p>Confirm the exchange and symbol from your broker. Use a local price file or enter a price yourself.</p>
      <label>Trading symbol<input required name="symbol" maxLength={24} defaultValue={listing?.symbol}/></label>
      <label>Exchange and currency<select required name="exchange" defaultValue={listing?.exchange||''}>
        <option value="">Select exchange</option>
        {['NSE','BSE','NASDAQ','NYSE'].map((x,i)=><option key={x} value={x}>{x} · {i<2?'INR':'USD'}</option>)}
      </select></label>
      <label>Units held{quote.imported_units && ' from eCAS'}<input name="units" inputMode="decimal" required readOnly={!!quote.imported_units} defaultValue={quote.imported_units??listing?.units}/></label>
      <label><input type="checkbox" name="automatic" defaultChecked={listing?.automatic}/>Check the configured local feed every 15 minutes while signed in</label>
      <p>Prices update shared valuations too. USD quotes leave INR totals incomplete.</p>
      <button disabled={busy}>Confirm listing</button>
      {listing && <button type="button" onClick={()=>edit(false)}>Cancel</button>}
    </form>}
  </article>
}
