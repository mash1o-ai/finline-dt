import React,{useState,useEffect} from 'react'
import {TaskDialog} from './TaskDialog'
import {request} from './api'

function submit<T>(csrf:string,path:string,data:object){
  return request<T>('/planning/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(data)})
}
const rupees=(value:number|string)=>'₹'+BigInt(value).toLocaleString('en-IN')
type Tax={version:string;missing?:string[];results:{name:string;taxable:number;tax:number;balance:number}[]}
type Row={year:number;name:string;nominal:string;real:string}
export function Advanced({csrf}:{csrf:string}){
  return <div className="actions">
    <TaskDialog title="Compare tax regimes"><TaxForm csrf={csrf}/></TaskDialog>
    <TaskDialog title="Long-term outlook"><Outlook csrf={csrf}/></TaskDialog>
    <TaskDialog title="Emergency checklist"><Checklist csrf={csrf}/></TaskDialog>
  </div>
}

function TaxForm({csrf}:{csrf:string}){
  const [docs,files]=useState<{id:string;name:string;state:string}[]>([])
  const [pay,load]=useState<{paid_on:string;label:string;amount_paise:number}[]>([])
  useEffect(()=>{
    request<typeof docs>('/documents').then(files).catch(()=>files([]))
    request<typeof pay>('/documents/payroll').then(rows=>load(rows.filter(r=>r.paid_on>='2025-04-01'&&r.paid_on<'2026-04-01'))).catch(()=>load([]))
  },[])
  const total=(label:string)=>pay.filter(r=>r.label===label).reduce((sum,r)=>sum+r.amount_paise,0)/100
  const [tax,set]=useState<Tax>()
  const [busy,wait]=useState(false)
  return <form onChange={()=>set(undefined)} onSubmit={async e=>{
    e.preventDefault()
    const data=new FormData(e.currentTarget)
    wait(true)
    try{set(await submit<Tax>(csrf,'tax-preview',{...Object.fromEntries(data),proof:data.has('proof'),eligible:data.has('eligible')}))}
    catch{set({missing:['Check the amounts and try again.'],version:'',results:[]})}finally{wait(false)}
  }}>
    <p>Illustration only · Whole rupees. Use the same annual salary before standard deduction in both sources. TDS is credited once.</p>
    <fieldset disabled={busy}>
      <label>Financial year<select name="year"><option>2025-26</option><option>2026-27</option></select></label>
      {!!pay.length&&<p>Imported FY 2025–26 payslips · Gross ₹{total('Gross pay').toLocaleString('en-IN')} · Income tax ₹{total('Income tax').toLocaleString('en-IN')}. Check missing periods before entering annual amounts.</p>}
      {Object.entries({payroll:'Payroll salary',form16:'Form 16 salary',tds:'Payroll TDS',certificate_tds:'Form 16 TDS',deduction:'Eligible 80C deduction (up to ₹1,50,000)'}).map(([key,title])=>
        <label key={key}>{title}<input name={key} type="number" required min="0" max={key==='deduction'?150000:100000000}/></label>)}
      <label>80C proof document<select name="evidence"><option value="">No document</option>
        {docs.filter(d=>d.state!=='rejected').map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
      <label><input type="checkbox" name="proof" />I checked the deduction proof</label>
      <label><input type="checkbox" name="eligible"/>Resident under 60, salary only up to ₹50 lakh, no other reliefs</label>
      <button>Compare estimates</button>
    </fieldset>
    {tax&&(tax.missing?<p role="alert">{tax.missing.join(' · ')}</p>:<>
      <p>{tax.version} · Standard deduction ₹50,000 old / ₹75,000 new. Includes rebate, applicable marginal relief and 4% cess. Negative balance indicates possible refund.</p>
      {tax.results.map(r=><p key={r.name}><strong>{r.name}</strong> · Taxable {rupees(r.taxable)} · Tax {rupees(r.tax)} · Balance {rupees(r.balance)}</p>)}
      <a download="salary-estimate.json" href={'data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify(tax))}>Save private estimate with inputs</a>
    </>)}
  </form>
}

function Outlook({csrf}:{csrf:string}){
  const [rows,set]=useState<Row[]>([])
  const [busy,wait]=useState(false)
  const [error,fail]=useState(false)
  const cases=['low','central','high']
  const rates=['inflation','growth','returns']
  return <form onChange={()=>{set([]);fail(false)}} onSubmit={async e=>{
    e.preventDefault()
    const data=new FormData(e.currentTarget)
    wait(true)
    const assumptions=Object.fromEntries(cases.map(name=>[name,Object.fromEntries(rates.map(rate=>[rate,Math.round(Number(data.get(name+rate))*100)]))]))
    try{set(await submit<Row[]>(csrf,'range-preview',{...assumptions,opening:data.get('opening'),income:data.get('income'),expense:data.get('expense')}))}
    catch{fail(true)}finally{wait(false)}
  }}>
    <p>Enter whole rupees. Returns apply to positive opening balances, then income and expenses settle at year end. Expenses follow inflation. Negative balances accrue no interest.</p>
    <fieldset disabled={busy}>
      {Object.entries({opening:'Starting balance',income:'Annual income',expense:'Annual expenses'}).map(([k,v])=><label key={k}>{v}<input required type="number" min={k==='opening'?undefined:0} name={k}/></label>)}
      {cases.map((name,i)=><fieldset key={name}><legend>{name} · annual %</legend>
        {rates.map((r,j)=><label key={r}>{['Inflation','Income growth','Return'][j]}<input required type="number" step=".01" min={j?-50:-10} max={j?50:30} name={name+r} defaultValue={[7-i,2+i,4+i*2][j]}/></label>)}
      </fieldset>)}
      <button>Compare 1 to 30 years</button>
    </fieldset>
    {error&&<p role="alert">Check all assumptions and retry.</p>}
    {!!rows.length&&<div className="forecast-table"><table><caption>Illustrative balances · user assumptions, no guarantees</caption><thead><tr><th>Case</th><th>Years</th><th>Nominal</th><th>Today’s money</th></tr></thead>
      <tbody>{rows.map(r=><tr key={r.name+r.year}><td>{r.name}</td><td>{r.year}</td><td>{rupees(r.nominal)}</td><td>{rupees(r.real)}</td></tr>)}</tbody></table></div>}
  </form>
}

type List={items:{id:string;label:string;nominee:number;verified:string;instruction:string;recipient:string}[];received:{username:string;instruction:string}[]}
type Check={revoke_only?:boolean;instrument:string;instruction:string;recipient:string;nominee:boolean}
function Checklist({csrf}:{csrf:string}){
  const [list,set]=useState<List>()
  const [draft,preview]=useState<Check>()
  const [error,fail]=useState(false)
  const [busy,wait]=useState(false)
  async function load(){
    set(await request<List>('/planning/emergency'))
  }
  useEffect(()=>{load().catch(()=>fail(true))},[])
  async function save(body:Check){
    wait(true);fail(false)
    try{await submit(csrf,'emergency',body);preview(undefined);set(undefined);await load()}
    catch{fail(true)}finally{wait(false)}
  }
  return <>
    <p>Private by default. This does not create legal rights or change nominations. Never include passwords. Saving replaces any previous sharing for this item.</p>
    {error&&<p role="alert">Check the recipient and reopen the checklist to verify access.</p>}
    {list?.received.map((r,i)=><p key={i}>From {r.username} · {r.instruction}</p>)}
    {list&&!list.items.length&&<p>Add a financial record to start your checklist.</p>}
    {list?.items.map(i=><form key={i.id} onChange={()=>preview(undefined)} onSubmit={e=>{
      e.preventDefault()
      const data=new FormData(e.currentTarget)
      preview({instrument:i.id,instruction:String(data.get('instruction')).trim(),recipient:String(data.get('recipient')).trim(),nominee:data.has('nominee')})
    }}>
      <fieldset disabled={busy}><legend>{i.label}</legend>
        <p>{i.verified?'Last checked '+i.verified:'Unchecked'} · {i.nominee?'Nominee verified':'Nominee unchecked'} · {i.instruction?'Instructions recorded':'Missing instructions'}</p>
        <label><input type="checkbox" name="nominee" defaultChecked={!!i.nominee}/>Nominee details checked</label>
        <label>Emergency instructions<textarea maxLength={500} name="instruction" defaultValue={i.instruction||''}/></label>
        <label>Recipient username (blank for private)<input name="recipient" autoComplete="off"/></label>
        {i.recipient&&<button type="button" onClick={()=>save({revoke_only:true,instrument:i.id,instruction:i.instruction,recipient:'',nominee:!!i.nominee})}>Revoke access for {i.recipient}</button>}
        <button>Preview instructions</button>
        {draft?.instrument===i.id&&<>
          <p>{draft.recipient?'Only your username and this text go to '+draft.recipient:'Private'} · {draft.instruction||'No instructions'}</p>
          <button type="button" onClick={()=>save(draft)}>{draft.recipient?'Confirm sharing':'Save privately'}</button>
        </>}
      </fieldset>
    </form>)}
  </>
}
