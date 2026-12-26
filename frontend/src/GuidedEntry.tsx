import React,{useState} from 'react'
import {request,ApiError} from './api'
import {money} from './Dashboard'
import {paise} from './amount'

type Item={id:string;label:string;category:string;kind:string;archived:boolean}
type Props={csrf:string;items:Item[];saved:()=>void}
type Draft={kind:string;label:string;amount:string;frequency:string;months:string;percent:string}
type Preview={approval:string;opening:number|null;closing:number|null;gap:{date:string;amount_paise:number}|null
  loans:{label:string;families:string[];effective:string;principal:number;schedule:{due_on:string;amount_paise:number;action:string}[]}[]}

export function post<T>(path:string,csrf:string,body:object){
  return request<T>('/guidance/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)})
}

type Recognition={
  lang:string;processLocally:boolean;start:()=>void;abort:()=>void
  onresult:(e:{results:{transcript:string;confidence:number}[][]})=>void
  onerror:()=>void;onend:()=>void
}
function Voice({accept}:{accept:(text:string)=>void}){
  const [lang,choose]=useState('en-IN')
  const [message,say]=useState('')
  const current=React.useRef<Recognition|null>(null)
  React.useEffect(()=>()=>{current.current?.abort()},[])
  function listen(){
    const device=window as Window & {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition}
    const Speech=device.SpeechRecognition||device.webkitSpeechRecognition
    const unavailable=()=>say('Local dictation unavailable. Type your entry below.')
    try{
      if(!Speech)return unavailable()
      const mic=new Speech()
      if(!('processLocally' in mic))return unavailable()
      current.current?.abort()
      current.current=mic
      mic.processLocally=true
      mic.lang=lang
      mic.onerror=unavailable
      mic.onend=()=>say(old=>old==='Listening…'?'Please repeat or type your entry.':old)
      mic.onresult=e=>{
        const result=e.results[0][0]
        if(result.confidence<0.65){say('Unclear amount or frequency. Please repeat or type it.');return}
        accept(result.transcript)
        say('Check the transcript, amount and frequency before continuing.')
      }
      mic.start()
      say('Listening…')
    }catch{unavailable()}
  }
  return <>
    <label>Dictation language<select value={lang} onChange={e=>choose(e.target.value)}><option value="en-IN">English (India)</option><option value="hi-IN">हिन्दी</option></select></label>
    <button type="button" onClick={listen}>Dictate on device</button>
    <p role="status">{message||'Include the item, amount and frequency. Example · वेतन डेढ़ लाख सालाना'}</p>
  </>
}
const scales:Record<string,number>={
  thousand:1000,thousands:1000,lakh:100000,lakhs:100000,lac:100000,lacs:100000,
  million:1000000,millions:1000000,crore:10000000,crores:10000000,billion:1000000000
}
function parse(line:string):Draft {
  line=line.replace(/[०-९]/g,d=>String(d.charCodeAt(0)-2406)).replace(/डेढ़|डेढ|one (?:and a half|point five)/gi,"1.5").replace(/लाख/g," lakh").replace(/करोड़/g," crore").replace(/हजार|हज़ार/g," thousand").replace(/सालाना|वार्षिक/g," annual").replace(/मासिक/g," monthly").replace(/वेतन|सैलरी/g,"Salary").replace(/बीमा/g,"Insurance").replace(/एसआईपी/g,"SIP")
  if(/weekly|daily|quarterly/i.test(line)||(/annual|yearly/i.test(line)&&/monthly/i.test(line)))throw Error("Clarify the amount and choose monthly or annual frequency.")
  const kind=['Salary','Home loan','SIP','Insurance'].find(k=>line.toLowerCase().includes(k.toLowerCase()))
  const value=line.match(/(?:₹|INR)?\s*([\d,]+(?:\.\d+)?)/i)
  if(!kind||!value||/-\s*(?:₹|INR)?\s*\d/.test(line))throw Error('Use a supported item and an INR amount on each line.')
  const suffix=line.slice((value.index??0)+value[0].length).trim().toLowerCase()
  const unit=suffix.match(/^[a-z]+/)?.[0]??''
  const factor=Object.hasOwn(scales,unit)?scales[unit]:1
  const rest=factor===1?suffix:suffix.slice(unit.length).trim()
  if(rest&&!/^(?:monthly|annual(?:ly)?|yearly|per (?:month|year)|salary|insurance|sip|home loan|at|for|inr|rupees?)\b|^रुप|^@/i.test(rest)
    || (kind!=='Home loan'&&/\d/.test(rest)))
    throw Error('Clarify the amount. Use digits or one scale such as lakh, crore or million.')
  const scaled=paise(value[1])*factor
  if(!Number.isSafeInteger(scaled)||scaled>1e15)throw Error('Amount is too large.')
  const amount=scaled/100
  const term=line.match(/(\d+)\s*(year|month)s?\b/i)
  return {kind,label:kind,amount:String(amount),frequency:/annual|yearly|per year/i.test(line)?'yearly':'monthly',
    months:term?String(Number(term[1])*(term[2].toLowerCase()==='year'?12:1)):'',
    percent:line.match(/([\d.]+)\s*%/)?.[1]??''}
}

export function GuidedEntry({items,csrf,saved}:Props){
  const [rows,set]=useState<Draft[]>([])
  const [description,describe]=useState('')
  const [preview,show]=useState<Preview>()
  const [key,reset]=useState('')
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const loans=items.filter(i=>!i.archived&&i.kind==='Home loan')
  async function submit(form:FormData){
    fail('')
    try{
      if(!rows.length){
        set(String(form.get('description')).trim().split(/\n|;|,\s+|\s+and\s+/i).filter(Boolean).map(parse))
        reset(crypto.randomUUID())
        return
      }
      const drafts=rows.map(({kind},i)=>{
        const field=(name:string)=>String(form.get(name+i)??'')
        const loan=loans.find(l=>l.id===field('loan'))
        return {kind,label:loan?.label??field('label'),amount:paise(field('amount')),frequency:field('frequency'),
          start:field('start'),...(kind==='Home loan'?{loan_id:loan?.id,effective:field('effective'),
            months:Number(field('months')),percent:field('percent')}:{})}
      })
      wait(true)
      const result=await post<Preview>('entries',csrf,{key,rows:drafts,approval:preview?.approval})
      if(preview){set([]);show(undefined);saved()}else show(result)
    }catch(e){
      show(undefined)
      fail(e instanceof ApiError?'Check dates and current loan details. Review again before saving.':String(e))
    }finally{wait(false)}
  }
  return <form onChange={()=>show(undefined)} onSubmit={e=>{e.preventDefault();void submit(new FormData(e.currentTarget))}}>
    {!rows.length&&<Voice accept={text=>describe(old=>old?old+"\n"+text:text)}/>}
    {!rows.length&&<label>One item per line · salary, home loan, SIP or insurance
      <textarea name="description" value={description} onChange={e=>describe(e.target.value)} required rows={6} placeholder={'₹95,000 monthly salary\n₹35 lakh home loan at 8.25% for 20 years\n₹10,000 monthly SIP\n₹24,000 annual insurance'}/></label>}
    {rows.map((r,i)=><fieldset key={i} disabled={busy}>
      <legend>{r.kind}</legend>
      <p>Draft · {money(paise(r.amount))} · {r.frequency==="yearly"?"Annual":"Monthly"}</p>
      <label>Name<input name={'label'+i} defaultValue={r.label} required/></label>
      <label>Amount in INR<input name={'amount'+i} required defaultValue={r.amount} inputMode="decimal"/></label>
      <label>Frequency<select name={'frequency'+i} defaultValue={r.frequency}><option value="monthly">Monthly</option>
        {r.kind!=='Home loan'&&<option value="yearly">Annual</option>}</select></label>
      <label>First due date<input type="date" required name={'start'+i}/></label>
      {r.kind==='Home loan'&&<>
        <label>Loan to update<select name={'loan'+i} required defaultValue={loans.length?'':'new'}>
          {loans.length>0&&<option value="">Choose loan</option>}<option value="new">New floating loan</option>
          {loans.map(l=><option key={l.id} value={l.id}>{l.label}</option>)}</select></label>
        <label>Annual rate (%)<input required type="number" min="0" max="100" step="0.00001" name={'percent'+i} defaultValue={r.percent}/></label>
        <label>Remaining months<input required type="number" min="1" max="600" name={'months'+i} defaultValue={r.months}/></label>
        <label>Effective date<input type="date" required name={'effective'+i}/></label>
      </>}
    </fieldset>)}
    {preview&&<section aria-live="polite">
      <h3>Projected cash after 90 days</h3>
      <p>Before {money(preview.opening)} · After {money(preview.closing)}</p>
      {preview.gap&&<p>First gap {money(preview.gap.amount_paise)} on {preview.gap.date}</p>}
      {preview.loans.map((loan,i)=><article key={i}>
        <p>{loan.label} · {money(loan.principal)} from {loan.effective} · {loan.families.length?'Updated balance shared with '+loan.families.join(', '):'Private balance'}.</p>
        <div className="data-block" tabIndex={0}><table><caption>Future EMIs</caption><thead><tr><th>Date</th><th>Action</th><th>Amount</th></tr></thead>
          <tbody>{loan.schedule.map((r,j)=><tr key={j}><td>{r.due_on}</td><td>{r.action}</td><td>{money(r.amount_paise)}</td></tr>)}</tbody></table></div>
      </article>)}
    </section>}
    {error&&<p role="alert">{error}</p>}
    <button disabled={busy}>{!rows.length?'Create drafts':preview?'Confirm entries':'Review entries'}</button>
    {!!rows.length&&<button type="button" disabled={busy} onClick={()=>{set([]);show(undefined);fail('')}}>Edit description</button>}
    {!!rows.length&&<button type="button" disabled={busy} onClick={()=>{set([]);describe('');show(undefined);fail('')}}>Cancel drafts</button>}
  </form>
}

type Credit={row:number;day:string;amount:number;reference:string;description:string;error?:string;saved?:string;approval:string
  matches:{id:string;label:string;payroll:boolean;credited:boolean}[]}

export function BankCredits({items,csrf,saved}:Props){
  const [rows,set]=useState<Credit[]>([])
  const [input,store]=useState({account:'',csv:''})
  const [error,fail]=useState('')
  const [busy,wait]=useState(false)
  async function run(form:FormData,row?:Credit){
    wait(true);fail('')
    try{
      let body=input
      if(!row){
        const file=form.get('file') as File
        if(file.size>500000)throw Error()
        body={account:String(form.get('account')),csv:new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())}
        store(body)
      }
      set(await post<Credit[]>('credits',csrf,{...body,row:row?.row,approval:row?.approval,
        match:form.get('match')||null,classification:form.get('classification')}))
      if(row)saved()
    }catch{fail('Check the CSV format, account and salary match. Reload the file if records changed.')}
    finally{wait(false)}
  }
  return <>
    <p>UTF-8 CSV · up to 500 KB and 500 credits. Use the header Date,Description,Credit,Reference and a unique bank reference per credit. Example</p>
    <code>2026-12-15,Salary,80000.00,ABC123</code>
    <form onChange={()=>set([])} onSubmit={e=>{e.preventDefault();void run(new FormData(e.currentTarget))}}>
      <label>Receiving account<select disabled={busy} required name="account"><option value="">Select account</option>
        {items.filter(i=>i.category==='account'&&!i.archived).map(i=><option value={i.id} key={i.id}>{i.label}</option>)}</select></label>
      <label>Bank export<input disabled={busy} type="file" required name="file" accept=".csv"/></label>
      <button disabled={busy}>Review credits</button>
    </form>
    {error&&<p role="alert">{error}</p>}
    {rows.map(r=><article className="panel" key={r.row}>
      <strong>Row {r.row} · {r.error||r.description}</strong>
      {!r.error&&<><p>{r.day} · {money(r.amount)} · {r.reference}</p>
        {r.saved?<p>Matched · {r.saved}</p>:<form onSubmit={e=>{e.preventDefault();void run(new FormData(e.currentTarget),r)}}>
          <label>Classify credit<select required name="classification"><option value="">Choose</option>
            <option>Salary</option><option value="Transfer">Internal transfer · exclude from income</option></select></label>
          {!!r.matches.length&&<label>Salary match<select name="match"><option value="">Select for salary</option>
            {r.matches.map(m=><option disabled={m.credited} key={m.id} value={m.id}>{m.credited?'Already matched · ':''}{m.label} · {m.payroll?'Payslip':'Ledger'} · {m.id.slice(-6)}</option>)}</select></label>}
          <button disabled={busy}>Confirm credit</button>
        </form>}</>}
    </article>)}
  </>
}
