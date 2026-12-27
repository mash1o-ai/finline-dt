import {request} from './api'
import type {CashEvent} from './Inventory'
import React,{useEffect,useState} from 'react'
import {money} from './Dashboard'
import {NavIcon} from './NavIcon'
import {TaskDialog} from './TaskDialog'
import './life-map.css'

type Flow={date:string;cash:number;label:string;certainty?:string}
export type MapRecord={id?:string;label:string;category:string;kind?:string;parent?:string|null;amount_paise:number|null
  observed_on?:string|null;last?:Flow|null;next?:Flow|null;target_paise?:number|null;target_date?:string|null;due_on?:string|null}
export type Branch={name:string;records:MapRecord[];joint?:boolean}
type Tree={title:string;icon?:string;record?:MapRecord;children?:Tree[];tone?:string}
type Navigate=(page:string)=>void

export function hierarchy(category:string,kind=''){
  switch(category){
    case 'investment':
      if(['EPF','PPF','NPS','Pension scheme'].includes(kind))return ['Assets','Retirement']
      if(['Fixed deposit','Recurring deposit'].includes(kind))return ['Assets','Cash & deposits']
      return ['Assets','Investments']
    case 'account':return ['Assets','Cash & deposits']
    case 'asset':return ['Assets',kind||'Property & vehicles']
    case 'income':return ['Events','Income']
    case 'insurance':return ['Events','Protection']
    case 'liability':return ['Events','Loans & credit']
    case 'bill':return ['Events',/tax/i.test(kind)?'Taxes':'Living costs']
    case 'goal':return ['Events','Life plans']
    default:return ['Events','Other records']
  }
}

export function mapPath(category:string,kind:string,parentLabel?:string){
  const [side,group]=hierarchy(category,kind)
  return parentLabel ? ['Assets',parentLabel,group].join(' › ') : [side,group].join(' › ')
}

function leaf(record:MapRecord):Tree{
  const tone=record.category==='income'?'income':['insurance','bill','liability'].includes(record.category)?'cost':''
  return {title:record.label,record,tone:tone||(hierarchy(record.category)[0]==='Assets'?'asset':'event')}
}

function personal(records:MapRecord[]):Tree[]{
  const roots:Tree[]=[{title:'Assets',icon:'inventory',children:[]},{title:'Events',icon:'calendar',children:[]}]
  const children=new Map<string,Tree[]>()
  const groups=new Map<string,Tree>()
  for(const r of records){
    if(!r.parent)continue
    if(!children.has(r.parent))children.set(r.parent,[])
    children.get(r.parent)!.push(leaf(r))
  }
  for(const r of records){
    if(r.parent)continue
    const [side,group]=hierarchy(r.category,r.kind)
    const root=roots[side==='Assets'?0:1].children!
    if(r.category==='asset'||children.has(r.id!)){
      root.push({...leaf(r),children:children.get(r.id!)})
    }else{
      if(!groups.has(group)){
        const branch={title:group,children:[]}
        groups.set(group,branch)
        root.push(branch)
      }
      groups.get(group)!.children!.push(leaf(r))
    }
  }
  return roots
}

function family(branches:Branch[]):Tree[]{
  return branches.map(b=>({title:b.name,icon:b.joint?'dashboard':'account',
    children:['Assets','Events'].map(title=>({title,tone:title==='Assets'?'asset':'event',children:b.records
      .filter(r=>hierarchy(r.category)[0]===title).map(leaf)})).filter(t=>t.children.length)}))
}

const training:Branch[]=[
  {name:'Meera',records:[{label:'Stocks',category:'investment',amount_paise:24000000},{label:'NPS',category:'investment',amount_paise:40000000}]},
  {name:'Arjun',records:[{label:'Rental flat',category:'asset',amount_paise:300000000},{label:'Pension',category:'income',amount_paise:null}]},
  {name:'Tara',records:[{label:'Education fund',category:'investment',amount_paise:15000000}]},
  {name:'Shared household',joint:true,records:[{label:'Rent paid',category:'bill',amount_paise:1800000},{label:'Holiday goal',category:'goal',amount_paise:8000000}]}
]
const signed=(value:number)=>(value>0?'+':'')+money(value)
function Activity({id}:{id:string}){
  const [events,setEvents]=useState<CashEvent[]>()
  const [error,fail]=useState(false)
  useEffect(()=>{
    const controller=new AbortController()
    request<CashEvent[]>('/inventory/events',{signal:controller.signal})
      .then(rows=>setEvents(rows.filter(e=>e.instrument_id===id&&e.status!=='cancelled')))
      .catch(()=>{if(!controller.signal.aborted)fail(true)})
    return ()=>controller.abort()
  },[id])
  if(error)return <p>Could not load the related payments.</p>
  if(!events)return <p>Loading related payments…</p>
  if(!events.length)return null
  return <section><h4>Recorded and scheduled activity</h4><div className="plan-list">
    {events.map(e=><div key={e.id} className="plan-row">
      <div>{e.label}<small>{e.due_on??'Undated'} · {e.status.replaceAll('_',' ')}</small></div>
      <div>{e.net_paise==null?'Unknown':signed(e.direction==='in'?e.net_paise:-e.net_paise)}
        {e.status==='partial'&&<small>Remaining {money(e.remaining_paise)}</small>}</div>
    </div>)}
  </div></section>
}

function Badge({row}:{row:MapRecord}){
  const flow=row.next??row.last
  if(row.amount_paise!=null)return <small>{money(row.amount_paise)}</small>
  if(row.target_paise!=null)return <small>Goal {money(row.target_paise)}</small>
  if(flow)return <small>{row.next?'Next':'Last'} {signed(flow.cash)} · {new Date(flow.date+'T00:00:00Z').toLocaleDateString('en-IN',{day:'numeric',month:'short',timeZone:'UTC'})}</small>
  return <small>{row.kind??row.category}</small>
}

function Limb({node,navigate,trainingMode,parentLabel}:{parentLabel?:string;node:Tree;navigate:Navigate;trainingMode:boolean}){
  const r=node.record
  const children=node.children??[]
  const [index,page]=useState(0)
  const size=children.every(child=>child.record)?5:Math.max(1,children.length)
  const pages=Math.ceil(children.length/size)
  const current=Math.min(index,Math.max(0,pages-1))
  const start=current*size
  const title=<span>{r?.kind&&(r.amount_paise!=null||r.next||r.last||r.target_paise!=null)&&<span className="map-kind">{r.kind}</span>}{node.title}{r&&<Badge row={r}/>}</span>
  return <li className="life-limb">
    <div className={'life-node '+(node.tone??'')}>
      {r?<TaskDialog title={title} id={r.id?'map-record-'+r.id:undefined}>
        <p className="map-path">{mapPath(r.category,r.kind??'',parentLabel)}</p>
        {r.kind&&<p>{r.kind}</p>}
        {r.amount_paise!=null&&<p>{money(r.amount_paise)} {r.observed_on&&'as of '+r.observed_on}</p>}
        {(r.due_on||r.target_date)&&<p>Planned for {r.due_on??r.target_date}</p>}
        {r.last&&<p>Last recorded · {r.last.label} · {signed(r.last.cash)} on {r.last.date}</p>}
        {r.next&&<p>Next in forecast · {r.next.label} · {signed(r.next.cash)} on {r.next.date} · {r.next.certainty}</p>}
        {r.id&&<Activity id={r.id}/>}
        {r.id?<div className="actions">
          <button onClick={()=>navigate('inventory:'+r.id)}>Open record</button>
          {r.category==='liability'&&<button onClick={()=>navigate('loans:'+r.id)}>Review EMIs</button>}
          <button onClick={()=>navigate('documents:'+r.id)}>Documents</button>
        </div>:<p>{trainingMode?'Fictional family for training only.':'Shared summary only. The owner controls access to personal records.'}</p>}
      </TaskDialog>:<strong className={node.icon?'primary-node':''}>
        <NavIcon name={node.icon??(node.title==='Investments'?'forecast':node.title==='Loans & credit'?'loans':'reports')}/>
        <span>{node.title}</span>
        {!!children.length&&<small>{children.length} {children.every(child=>child.record)?(children.length===1?'record':'records'):(children.length===1?'branch':'branches')}</small>}
        {!!node.icon&&!node.children?.length&&<small>No records</small>}</strong>}
      {pages>1&&<div className="branch-pages">
        <span aria-live="polite">{start+1}–{Math.min(start+size,children.length)} of {children.length}</span>
        <button aria-label={'Previous '+node.title} disabled={!current} onClick={()=>page(current-1)}>‹</button>
        <button aria-label={'Next '+node.title} disabled={current+1>=pages} onClick={()=>page(current+1)}>›</button>
      </div>}
    </div>
    {!!children.length&&<ul>{children.slice(start,start+size).map((child,i)=>
      <Limb key={child.record?.id??child.title+i} node={child} parentLabel={r?.label} navigate={navigate} trainingMode={trainingMode}/>)}</ul>}
  </li>
}

export function LifeMap({records=[],branches,navigate,initialRecord}:{initialRecord?:string;records?:MapRecord[];branches?:Branch[];navigate:Navigate}){
  const [scale,zoom]=useState(100)
  const [sample,showSample]=useState(false)
  const [search,filter]=useState('')
  const [focus,setFocus]=useState('')
  const [selected,select]=useState(initialRecord)
  const pinned=selected&&records.find(r=>r.id===selected)
  useEffect(()=>{
    if(!selected)return
    const button=document.getElementById('map-record-'+selected)
    button?.focus({preventScroll:true})
    button?.scrollIntoView({block:'center',inline:'nearest'})
  },[selected])
  const members=sample?training:branches
  const roots=members?family(members):personal(records)
  const query=search.trim().toLowerCase()
  function match(t:Tree):Tree[]{
    if(pinned ? t.record?.id===pinned.id : !query||[t.title,t.record?.kind].join(' ').toLowerCase().includes(query))return [t]
    const children=t.children?.flatMap(match)
    return children?.length?[{...t,children}]:[]
  }
  const shown=roots.filter((_,index)=>!focus||String(index)===focus).flatMap(match)
  const side=(i:number)=><ul className={'life-side '+(i?'east':'west')}>
    {shown.filter((n,index)=>(members?index:roots.findIndex(r=>r.title===n.title))%2===i).map((node,j)=>
      <Limb key={JSON.stringify([node.title,j,query,selected,sample,focus])} node={node} navigate={navigate} trainingMode={sample}/>)}</ul>
  return <article className="life-map panel" aria-label="Financial mind map">
    <div className="heading">
      <h3>{sample?'Training family':members?'Our financial life':'My financial life'}</h3>
      {!branches&&<button className="link" onClick={()=>{showSample(!sample);filter('');setFocus('');select(undefined)}}>{sample?'Return to my map':'Try a sample family'}</button>}
    </div>
    <p>{sample?'Fictional examples only. Nothing is saved or shared.':members?'Only shared records appear here. Shared household records count once.':'Choose a record to see its activity. Upcoming amounts cover 90 days.'}</p>
    {pinned&&<div className="map-selection">Showing {pinned.label}
      <button className="link" onClick={()=>select(undefined)}>Show full map</button>
    </div>}
    <div className="map-tools">
      <input type="search" value={search} placeholder="Find a record" aria-label="Find a record" onChange={e=>{select(undefined);filter(e.target.value)}}/>
      <select aria-label="Focus branch" value={focus} onChange={e=>{select(undefined);setFocus(e.target.value)}}>
        <option value="">All branches</option>{roots.map((n,i)=><option key={i} value={i}>{n.title}</option>)}
      </select>
      <div className="map-zoom"><button aria-label="Zoom out" disabled={scale<=70} onClick={()=>zoom(scale-10)}>−</button>
      <button aria-label="Reset zoom" onClick={()=>zoom(100)}>{scale}%</button>
      <button aria-label="Zoom in" disabled={scale>=150} onClick={()=>zoom(scale+10)}>+</button></div>
    </div>
    {shown.length?<div className="map-scroll" tabIndex={0} aria-label="Scroll financial connections">
      <div className={'life-tree'+(shown.length===1?' single-side':'')} style={{fontSize:scale+'%'}}>
        {side(0)}
        <div className="life-center"><NavIcon name={members?'family':'account'}/>{members?'Family':'You'}</div>
        {side(1)}
      </div>
    </div>:<p>No matching records. Try another search.</p>}
    <div className="map-key"><span>Assets</span><span>Events</span><span>Income</span><span>Costs & debt</span></div>
    {!members&&<div className="actions">
      <button onClick={()=>navigate('inventory')}>Manage assets & links</button>
      <button onClick={()=>navigate('plan')}>Plan an event</button>
      <button className="link" onClick={()=>navigate('forecast')}>Explore forecast →</button>
    </div>}
  </article>
}
