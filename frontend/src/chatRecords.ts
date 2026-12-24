import type {CashEvent, Instrument, Summary} from './Inventory'
import {money} from './Dashboard'
import {paise} from './amount'

export type Row = Instrument | CashEvent
export type Snapshot = {items:Instrument[]; events:CashEvent[]; summary:Summary}
export type Edit = {path:string; method:string; body:object; description:string}
export const isItem = (row:Row):row is Instrument => 'category' in row
export const keyOf = (row:Row) => (isItem(row)?'item:':'event:')+row.id
export const describe = (r:Row) => isItem(r)
  ? r.label+' · '+r.kind+' · '+money(r.amount_paise)+(r.observed_on?' on '+r.observed_on:'')
  : r.label+' · '+(r.due_on??'Undated')+' · '+money(r.gross_paise)+' · '+r.status+' · Remaining '+money(r.remaining_paise)

const fields:Record<string,string> = {
  label:'Name', amount_paise:'Current value', notes:'Private notes', target_paise:'Goal target',
  target_date:'Goal date', cost_basis_paise:'Cost basis', matures_on:'Maturity date',
  credit_limit_paise:'Credit limit', minimum_due_paise:'Minimum due', next_reset_on:'Next rate reset',
  gross_paise:'Expected amount', due_on:'Due date', credit_paise:'Chit credit',
  expected_interest_paise:'Expected interest', certainty:'Certainty'
}
export function options(r:Row){
  const keys=['label']
  if(isItem(r)){
    if(['asset','account','investment','liability'].includes(r.category))keys.unshift('amount_paise')
    if(r.category==='investment')keys.push('cost_basis_paise','matures_on')
    if(r.category==='liability')keys.push('credit_limit_paise','minimum_due_paise','next_reset_on','matures_on')
    if(r.category==='goal')keys.push('target_paise','target_date')
    keys.push('notes')
  }else{
    if(!r.settlements.length)keys.push('gross_paise','due_on','certainty')
    if(r.kind==='chit_instalment')keys.push('credit_paise')
    if(['fd_maturity','chit_payout'].includes(r.kind))keys.push('expected_interest_paise')
  }
  return keys.map(key=>({key,title:fields[key]}))
}
export function propose(row:Row, field:string, input:string, day:string):Edit{
  const allowed=options(row)
  if(!allowed.some(f=>f.key===field))throw Error('Choose an editable field for this record.')
  const text=input.trim()
  if(!text)throw Error('Enter a replacement value.')
  const amount=field.endsWith('_paise')
  const value=amount?paise(text):text
  if((field.endsWith('_on')||field.endsWith('_date')) &&
     (!/^\d{4}-\d{2}-\d{2}$/.test(text)||!Number.isFinite(Date.parse(text))||new Date(text).toISOString().slice(0,10)!==text))
    throw Error('Use a valid date in YYYY-MM-DD format.')
  if(field==='certainty'&&!['confirmed','estimated'].includes(text))throw Error('Choose confirmed or estimated.')
  const old=Reflect.get(row,field)
  if(old===value)throw Error('That value is already recorded.')
  const display=(v:string|number|null)=>v===null?'Unknown':typeof v==='number'?money(v):v
  const description=describe(row)+'\n'+fields[field]+': '+display(old)+' → '+display(value)
  if(isItem(row)&&field==='amount_paise'){
    return {path:'/instruments/'+row.id+'/valuations',method:'POST',description:description+' on '+day,
      body:{observed_on:day,amount_paise:value,expected_revision:row.revision,
        expected:row.observed_on?{observed_on:row.observed_on,amount_paise:row.amount_paise}:null}}
  }
  if(isItem(row)){
    const {id,amount_paise,observed_on,...body}=row
    return {path:'/instruments/'+id,method:'PATCH',body:{...body,[field]:value},description}
  }
  const {label,kind,due_on,gross_paise,credit_paise,expected_interest_paise,certainty,revision}=row
  return {path:'/inventory/events/'+row.id,method:'PATCH',description,
    body:{label,kind,due_on,gross_paise,credit_paise,expected_interest_paise,certainty,revision,[field]:value}}
}

export function answer(question:string,data:Snapshot,selected?:Row){
  const q=question.toLowerCase()
  const s=data.summary
  const records=[...data.items,...data.events]
  const named=records.filter(row=>q.includes(row.label.toLowerCase()))
  const format=(rows:Row[])=>rows.length?rows.slice(0,30).map(describe).join('\n')+
    (rows.length>30?'\nShowing the first 30. Narrow your search.':''):'No matching personal records.'
  if(/net worth|total assets|total liabilities|financial position/.test(q))
    return 'Net worth '+money(s.net_worth_paise)+' on '+s.as_of+'\nAssets '+money(s.assets_paise)+' · Liabilities '+money(s.liabilities_paise)+
      (s.missing_assets+s.missing_liabilities?'\nIncomplete values. Check My money.':'')
  if(/income|cash received/.test(q)&&!named.length)
    return 'Recorded through '+s.as_of+'\nEarned '+money(s.earned_income_paise)+' · Passive '+money(s.passive_income_paise)+' · Cash received '+money(s.cash_received_paise)
  if(/overdue|upcoming|bills|due soon|payments/.test(q))
    return format(data.events.filter(e=>e.direction==='out'&&e.remaining_paise!==0&&
      (!/overdue/.test(q)||e.overdue)&&(!/upcoming/.test(q)||!!e.due_on&&e.due_on>=s.as_of)))
  if(named.length===1)selected=named[0]
  if(named.length>1)return format(named)
  if(selected)return describe(selected)+'\n'+options(selected).filter(f=>f.key!=='notes').map(f=>{
    const v=Reflect.get(selected,f.key)
    return f.title+' · '+(typeof v==='number'?money(v):v??'Unknown')
  }).join('\n')
  if(/all records|my money/.test(q))return format(data.items)
  if(/loans|debts|liabilities/.test(q))return format(data.items.filter(i=>i.category==='liability'))
  if(/expenses|spending|spent/.test(q))return format(data.events.filter(e=>e.direction==='out'&&e.settled_paise>0))
  const matches=records.filter(row=>[isItem(row)?row.category:'',row.kind.replaceAll('_',' '),row.label].some(
    word=>word&&q.includes(word.toLowerCase())))
  if(matches.length)return format(matches)
  return 'I couldn’t match that locally. Select a record, try “Net worth” or ask the configured AI. For a document, open Documents.'
}
