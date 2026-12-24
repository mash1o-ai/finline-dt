import React,{useState} from 'react'
import {ApiError,request,SessionError} from './api'
import {paise} from './amount'

type Item = {id:string;kind:string;label:string;archived:boolean;category:string}
type Review = {digest:string;paid_on:string|null;rows:{label:string;amount_paise:number|null;page:number|null;source:string}[]}
const deductions = ['EPF','NPS','Insurance','Health insurance','Life insurance','Income tax','Professional tax','Other deductions']
const fields = ['Net pay','Gross pay',...deductions,'Employer EPF','Employer NPS','Basic pay','HRA','Bonus']
const destinations = ['Salary','EPF','NPS','Insurance','Health insurance','Life insurance']

export function Payslip({items,csrf,saved,expired,documentId}:{items:Item[];csrf:string;saved:()=>void;expired:()=>void;documentId?:string}){
  const [review,setReview] = useState<Review>()
  const [values,setValues] = useState<Record<string,string>>({})
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const [more,setMore] = useState(false)
  const active = destinations.filter(k=>k==='Salary'||values[k]||values['Employer '+k])
  async function submit(form:HTMLFormElement){
    setBusy(true);setError('')
    try{
      const source = new FormData(form)
      const data = new FormData()
      if(documentId) data.set('document_id',documentId)
      else data.set('file',source.get('file')!)
      if(review){
        const amounts:Record<string,number> = {}
        for(const [label,value] of Object.entries(values)) if(value.trim()) amounts[label]=paise(value)
        if(!amounts['Net pay']) throw new Error('Enter the take-home amount you received.')
        const difference = amounts['Gross pay']-amounts['Net pay']-deductions.reduce((n,k)=>n+(amounts[k]||0),0)
        if(difference) throw new Error('Gross pay minus employee deductions must equal net pay. Check the difference of ₹'+(Math.abs(difference)/100).toFixed(2)+'.')
        const targets = Object.fromEntries(active.map(k=>[k,source.get(k)]).filter(([,v])=>v && v!=='new'))
        data.set('approval',JSON.stringify({digest:review.digest,paid_on:source.get('date'),targets,amounts}))
      }
      const result = await request<Review>('/documents/payroll',{method:'POST',headers:{'X-CSRF-Token':csrf},body:data})
      if(review){form.reset();setReview(undefined);setMore(false);saved();return}
      setReview(result)
      setValues(Object.fromEntries(result.rows.map(r=>[r.label,r.amount_paise===null?'':(r.amount_paise/100).toFixed(2)])))
    }catch(e){
      if(e instanceof SessionError) return expired()
      setError(e instanceof ApiError ? e.status===409?'A salary or payslip may already exist. Check My money and the selected records.':
        'Check the file, payment date and selected records. Use a readable payslip with positive net pay.':
        e instanceof Error?e.message:'Try again.')
    }finally{setBusy(false)}
  }
  return <details className="panel">
    <summary>{documentId?'Use this file as a payslip':'Import a salary slip'}</summary>
    <p>Review salary, retirement contributions, insurance and tax together. Only net pay counts as cash received.</p>
    <form className="payslip-form" onSubmit={e=>{e.preventDefault();void submit(e.currentTarget)}}>
      <fieldset disabled={busy}>
        {!documentId && <label>Payslip file · searchable PDF or UTF-8 text, no password, up to 2 MB and 30 pages
          <input type="file" name="file" accept=".pdf,.txt" required onChange={()=>{setReview(undefined);setError('');setMore(false)}}/>
        </label>}
        {review && <>
          <h3>Review amounts in INR</h3>
          <p>Check each figure against this pay period. Add missing amounts or clear a field to exclude it. Employer contributions are separate.</p>
          {!review.rows.length && <p role="alert">No labelled amounts found. Enter the amounts manually.</p>}
          <label>Date salary was received<input type="date" name="date" required defaultValue={review.paid_on??''} max={new Date().toISOString().slice(0,10)}/></label>
          <div className="payslip-fields">{fields.map(label=>{
            const row = review.rows.find(r=>r.label===label)
            if(!more && !row && label!=='Net pay' && label!=='Gross pay')return null
            return <div key={label}>
              <label>{label}<input inputMode="decimal" required={label==='Net pay'} value={values[label]??''}
                onChange={e=>setValues({...values,[label]:e.target.value})}/></label>
              {row && <small>{row.page && 'Page '+row.page+' · '}{row.source}</small>}
            </div>
          })}</div>
          {!more && <button type="button" className="link" onClick={()=>setMore(true)}>Add missing components</button>}
          <h3>Where to record these amounts</h3>
          <div className="payslip-fields">{active.map(k=>{
            const options = items.filter(i=>!i.archived && (k==='Insurance'?i.category==='insurance':i.kind===k))
            return <label key={k}>{k} record<select name={k} required defaultValue={options.length===1?options[0].id:options.length?'':'new'}>
              <option value="">Choose a record</option>
              {options.map(i=><option key={i.id} value={i.id}>{i.label} · {i.kind}</option>)}
              <option value="new">Create new · {k}</option>
            </select></label>
          })}
          </div>
          <p>Matching salary receipts on the same date are reused. Contributions do not replace account balances. New records are private.</p>
          <label><input type="checkbox" required/> I checked the amounts and received this pay.</label>
        </>}
        {error && <p role="alert">{error}</p>}
        <button>{busy?'Working…':review?'Confirm salary entries':'Analyze payslip'}</button>
        {review && <button type="button" className="link" onClick={()=>{setReview(undefined);setError('')}}>Cancel review</button>}
      </fieldset>
    </form>
  </details>
}
