import React,{useState} from 'react'
import {money,type Report} from './Dashboard'
import {hierarchy} from './LifeMap'
import {NavIcon} from './NavIcon'
import {Planner,type Story} from './PersonalReview'
import {TaskDialog} from './TaskDialog'
import {request,SessionError} from './api'
import './home-canvas.css'

type Item=Report['items'][number]
type Props={
  report:Report; cash:(number|null)[]; days:string; csrf:string
  expired:()=>void; navigate:(page:string)=>void; investments:(kind:string)=>void
}
const palette=['#008575','#5074c3','#e6a138','#9765ad','#359bb4','#d67566']
const total=(rows:Item[])=>rows.some(r=>r.amount_paise!==null)
  ? rows.reduce((sum,r)=>sum+(r.amount_paise??0),0):null

function breakdown(items:Item[],label:(item:Item)=>string){
  const groups=new Map<string,Item[]>()
  for(const row of items){
    const name=label(row)
    if(!groups.has(name))groups.set(name,[])
    groups.get(name)!.push(row)
  }
  const sum=total(items)
  return [...groups].map(([name,rows])=>({name,value:total(rows)}))
    .sort((a,b)=>(b.value??-1)-(a.value??-1))
    .map(({name,value},i)=>({name,value,color:palette[i%palette.length],
      percent:sum&&value!==null?100*value/sum:0}))
}
type Parts=ReturnType<typeof breakdown>

function Mix({parts,ring=false}:{parts:Parts;ring?:boolean}){
  let start=0
  return <div className={ring?'mix ring-mix':'mix'}>
    {ring&&<svg viewBox="0 0 120 120" aria-hidden="true">
      <circle cx="60" cy="60" r="48" stroke="#e9f0f2" fill="none" strokeWidth="18"/>
      {parts.map(part=>{
        const offset=start
        start+=part.percent
        return part.percent>0&&<circle key={part.name} cx="60" cy="60" r="48" pathLength="100"
          fill="none" strokeWidth="18" stroke={part.color} strokeDasharray={part.percent+' 100'}
          strokeDashoffset={-offset} transform="rotate(-90 60 60)"/>
      })}
      <text x="60" y="63" textAnchor="middle" fontSize="22" fontWeight="700" fill="#123c40">{parts.length}</text>
      <text x="60" y="79" textAnchor="middle" fontSize="12" fill="#476566">groups</text>
    </svg>}
    <div className="mix-list">{parts.map(p=><div key={p.name}>
      <div className="mix-line"><span><i style={{background:p.color}}/>{p.name}</span><b>{money(p.value)}</b></div>
      {!ring&&p.value!==null&&<div className="mix-track"><div style={{background:p.color,width:p.percent+'%'}}/></div>}
    </div>)}</div>
  </div>
}

function Spark({cash}:{cash:Props['cash']}){
  const values=cash.filter((v):v is number=>v!==null)
  if(!values.length)return <p>Add a spendable balance to plot future cash.</p>
  const low=Math.min(0,...values), high=Math.max(0,...values), range=high-low||1
  const y=(v:number)=>90-80*(v-low)/range
  const x=(i:number)=>i*300/Math.max(1,cash.length-1)
  const path=cash.map((v,i)=>v===null?'':i===0||cash[i-1]===null?
    'M'+x(i)+' '+y(v):'H'+x(i)+'V'+y(v)).join(' ')
  return <svg viewBox="0 0 300 100" role="img" aria-label={'Projected cash ranges from '+money(Math.min(...values))+' to '+money(Math.max(...values))}>
    <path d={'M0 '+y(0)+'H300'} stroke="#83999f" strokeDasharray="4 4"/>
    {cash.map((v,i)=>v!==null&&i>0&&cash[i-1]!==null&&
      <rect key={i} x={x(i-1)} width={x(i)-x(i-1)} y={Math.min(y(cash[i-1]!),y(0))}
        height={Math.abs(y(cash[i-1]!)-y(0))} fill={cash[i-1]!<0?'#f9d5c9':'#c6eee5'}/>)}
    <path d={path} stroke="#00796c" strokeWidth="3" strokeLinejoin="round" fill="none"/>
  </svg>
}

function Watch({report,csrf,expired}:{report:Report;csrf:string;expired:()=>void}){
  const [stories,set]=useState<Story[]>()
  const [busy,wait]=useState(false)
  const [error,fail]=useState(false)
  const topics=['Income tax & budget changes']
  if(report.items.some(i=>i.category==='liability'||i.kind==='Fixed deposit'))topics.push('RBI rates & loan resets')
  if(report.items.some(i=>i.category==='investment'))topics.push('Market rules & capital gains')
  if(report.items.some(i=>hierarchy(i.category,i.kind)[1]==='Retirement'))topics.push('Pension & provident fund rules')
  if(report.items.some(i=>i.kind==='Property'))topics.push('Housing & property taxes')
  async function load(){
    wait(true);fail(false)
    try{set(await request<Story[]>('/assistant/india-news-preview?offers=false',{method:'POST',headers:{'X-CSRF-Token':csrf}}))}
    catch(e){if(e instanceof SessionError)expired();else fail(true)}
    finally{wait(false)}
  }
  return <article className="watch-card">
    <h3><NavIcon name="reports"/>India news watch</h3>
    <p>Topics for your records</p>
    <div className="watch-tags">{topics.map(t=><span key={t}>{t}</span>)}</div>
    {error&&<p role="status">Headlines unavailable. Try again later.</p>}
    {stories?.length===0&&<p>No recent headlines found.</p>}
    {stories?.slice(0,3).map(s=><div className="watch-story" key={s.url}>
      <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a>
      <p>{s.publisher} · {s.date_published}</p>
      <TaskDialog title="Review impact"><Planner topic="news" initialHeadline={s.title} plans={report.recurring}
        today={report.as_of} csrf={csrf} expired={expired}/></TaskDialog>
    </div>)}
    <p>Only a public news query is sent.</p>
    <button disabled={busy} onClick={load}>{busy?'Loading…':stories?'Refresh headlines':'Load latest headlines'}</button>
  </article>
}

export function HomeCanvas({report,cash,days,csrf,expired,navigate,investments}:Props){
  const assets=report.items.filter(i=>i.category!=='liability')
  const holdings=assets.filter(i=>i.category==='investment')
  const stocks=holdings.filter(i=>i.kind==='Stock')
  const pensions=holdings.filter(i=>hierarchy(i.category,i.kind)[1]==='Retirement')
  const realEstate=(i:Item)=>i.category==='asset'&&['Property','Land'].includes(i.kind)
  const homes=assets.filter(realEstate)
  const equity=homes.map(h=>report.components.find(c=>c.asset_id===h.id)?.equity_paise)
  const net=equity.length&&equity.every(v=>v!=null)?equity.reduce<number>((s,v)=>s+v!,0):null
  const gross=total(homes)
  const stale=report.items.filter(i=>i.value_status==='stale').length
  const parts=breakdown(assets,i=>i.category==='account'?'Accounts':i.category==='investment'?'Investments':
    realEstate(i)?'Real estate':'Other assets')
  const retirement=breakdown(pensions,i=>i.kind)
  const types=breakdown(holdings,i=>hierarchy(i.category,i.kind)[1]==='Retirement'?'Retirement':i.kind)
  const rest=types.slice(3)
  const byType=types.length<=4?types:[...types.slice(0,3),{
    name:'Other investments',color:palette[3],
    value:rest.some(p=>p.value!==null)?rest.reduce((sum,p)=>sum+(p.value??0),0):null,
    percent:rest.reduce((sum,p)=>sum+p.percent,0)
  }]
  const leaders=[...stocks].filter(i=>i.amount_paise!==null).sort((a,b)=>b.amount_paise!-a.amount_paise!).slice(0,3)
  const stockValue=total(stocks)
  if(!report.items.length)return null
  return <section className="home-canvas" aria-label="Financial picture">
    <div className="canvas-note">Known values · {stale} stale · {report.current.missing_count} missing. Stocks and retirement balances are included in investments.</div>
    <article><h3><NavIcon name="inventory"/>Asset mix</h3>
      <strong>{money(total(assets))}</strong>
      <Mix parts={parts} ring/>
      <button onClick={()=>navigate('inventory')}>Explore assets →</button>
    </article>
    <article><h3><NavIcon name="forecast"/>Investment mix</h3>
      <strong>{money(total(holdings))}</strong>
      {holdings.length?<Mix parts={byType}/>:<p>Add a holding to see your allocation.</p>}
      <button onClick={()=>investments('')}>All investments →</button>
    </article>
    <article><h3><NavIcon name="calendar"/>Cash in {days} days</h3>
      <strong>{money(cash.at(-1)??null)}</strong>
      <Spark cash={cash}/>
      <p>Today · {money(cash[0])} {report.forecast.missing_inputs.length>0?'· Partial forecast':''}</p>
      <button onClick={()=>document.getElementById('home-outlook')?.scrollIntoView({behavior:'instant'})}>Explore forecast ↓</button>
    </article>
    <article><h3><NavIcon name="account"/>Retirement savings</h3>
      <strong>{money(total(pensions))}</strong>
      {pensions.length?<Mix parts={retirement}/>:<p>Track EPF, PPF, NPS and pension scheme balances here.</p>}
      <button onClick={()=>navigate(pensions.length===1?'inventory:'+pensions[0].id:'inventory')}>Review savings →</button>
    </article>
    <article><h3><NavIcon name="dashboard"/>Property & land</h3>
      <strong>{money(gross)}</strong>
      {homes.length?<>{net!==null&&gross!==null?<><div className="mix-track equity-track">
        <div style={{width:(gross>0?Math.max(0,net/gross*100):0)+'%'}}/></div>
        <div className="mix-line"><span><i/>Equity</span><b>{money(net)}</b></div>
        <div className="mix-line"><span><i className="debt-dot"/>Linked debt</span><b>{money(gross-net)}</b></div>
        <p>Based on linked loans only.</p></>:<p>Complete property and linked loan balances to see equity.</p>}</>:<p>Add a property and link its loan to compare market value with equity.</p>}
      <button onClick={()=>navigate(homes.length===1?'inventory:'+homes[0].id:'inventory')}>Review property →</button>
    </article>
    <article><h3><NavIcon name="reports"/>Stock exposure</h3>
      <strong>{money(stockValue)}</strong>
      {leaders.length?<><p>Largest holdings · share of valued stocks</p>
        {leaders.map(i=><div key={i.id}><div className="mix-line"><span>{i.label}</span>
          <b>{stockValue?(i.amount_paise!/stockValue*100).toFixed(1)+'%':'—'}</b></div>
          <div className="mix-track"><div style={{background:'#5074c3',width:(stockValue?i.amount_paise!/stockValue*100:0)+'%'}}/></div></div>)}</>:<p>Add stock valuations to see your largest positions.</p>}
      <button onClick={()=>stocks.length?investments('Stock'):navigate('inventory')}>Review stocks →</button>
    </article>
    <Watch report={report} csrf={csrf} expired={expired}/>
  </section>
}
