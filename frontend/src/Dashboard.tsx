import './portfolio.css'
import {HomeCanvas} from './HomeCanvas'
import {Simulation} from './Planning'
import {Weekly} from './Weekly'
import {TaskDialog as ReviewDialog} from './TaskDialog'
import {LifeMap,type MapRecord} from './LifeMap'
import {FinanceTools} from "./FinanceTools"
import {PersonalReview, type Recurring} from './PersonalReview'
import {Explain,News} from './Assistant'
import React, { useEffect, useState } from 'react'
import { request, SessionError } from './api'

type Amount = number | null
type Activity = { id: string; settled_on: string; kind: string; amount_paise: number }
type Movement = { id: string; label: string; date?: string; due_on: string; instrument_id: string; cash_paise: number; certainty: string }
type Position = { assets_paise: Amount; liabilities_paise: Amount; net_worth_paise: Amount; missing_count: number }
type Item = {
  id: string; label: string; kind: string; category: string; amount_paise: Amount; observed_on: string | null; value_status: string
  annual_percent: string | null; estimated_emi_paise: Amount; minimum_due_paise: Amount; available_credit_paise: Amount; credit_limit_paise: Amount; cost_basis_paise: Amount; unrealized_gain_paise: Amount
  next_reset_on: string | null; rate_type: string | null; matures_on: string | null
  upcoming: Movement[]; recorded_activity: Activity[]; valuations: { id: string; observed_on: string; amount_paise: Amount }[]
}
export type CashFlow = {
  month: string; income_paise: number; passive_paise: number; outflows_paise: number; surplus_paise: number
  recorded_count: number; unknown_payout_splits: number; outflow_breakdown: Record<string, number>
}
export type Report = {
  map_records:MapRecord[]
  components:{asset_id:string;part_ids:string[];equity_paise:Amount}[]
  recurring:Recurring[]
  as_of: string; current: Position; history: (Position & { month: string; observed_on: string | null })[]
  recent: {id:string; label:string; date:string; cash_paise:number}[]
  monthly_cash_flow: CashFlow[]; items: Item[]
  forecast: {
    starting_cash_paise: Amount; first_gap: { date: string; amount_paise: number } | null
    first_gap_before_estimated_receipts: { date: string; amount_paise: number } | null
    series: { date: string; available_cash_paise: Amount; events: Movement[] }[]
    missing_inputs: { label: string; code: string }[]; recorded_change_paise: number
    opening_observations: { id: string; label: string; date: string; paise: number }[]
  }
}

const formatter = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })
export const money = (value: Amount) => value === null ? 'Unknown' : formatter.format(value / 100)
const shortDate = (date: string) => new Date(date+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',timeZone:'UTC'})
const readable = (value: string) => value.replaceAll('_', ' ')

export function Chart({ title, labels, series }: {
  title: string; labels: string[]; series: { label: string; values: Amount[] }[]
}) {
  const minimum = Math.min(0, ...series.flatMap(line => line.values.map(value => value ?? 0)))
  const maximum = Math.max(0, ...series.flatMap(line => line.values.map(value => value ?? 0)))
  const range = maximum - minimum || 1
  return <figure className="dashboard-chart">
    <figcaption>{title} (INR)</figcaption>
    {title === 'Projected daily available cash' || title.includes('net worth') ?
      <Trend key={title + labels.length} labels={labels} values={series[0].values} step={title === 'Projected daily available cash'} gap={series[1]?.values} /> :
    <div className="dashboard-chart-scroll">
      <div className="dashboard-plot" aria-hidden="true" style={{ minWidth: Math.max(300, labels.length * 12) }}>
        <div className="dashboard-zero" style={{ bottom: (0 - minimum) / range * 100 + '%' }} />
        {labels.map((label, index) => <div className="dashboard-bars" key={index}>
          {series.map((line, lineIndex) => {
            const value = line.values[index]
            return value === null ? <span key={line.label} /> : <span className={'dashboard-bar bar-' + lineIndex}
              key={line.label} style={{ bottom: (Math.min(value, 0) - minimum) / range * 100 + '%',
                height: Math.abs(value) / range * 100 + '%', left: 100 * lineIndex / series.length + '%',
                width: 85 / series.length + '%' }} title={label + ' · ' + line.label + ' · ' + money(value)} />
          })}
        </div>)}
      </div>
    </div>}
    {series.length > 1 && <ul className="chart-legend">{series.map((line, index) => <li key={line.label}>
      <span aria-hidden="true" className={'dashboard-bar bar-' + index} />{line.label}
    </li>)}</ul>}
    {labels.length > 0 && <p className="chart-period">{labels[0]}{labels.length > 1 && ' to ' + labels.at(-1)}</p>}
    <div className="data-block"><h4>View {title.toLowerCase()} data</h4>
      <div className="forecast-table" tabIndex={0} role="region" aria-label={title+" data"}><table><caption>{title} in INR</caption>
        <thead><tr><th scope="col">Period</th>{series.map(line => <th scope="col" key={line.label}>{line.label}</th>)}</tr></thead>
        <tbody>{labels.map((label, index) => <tr key={index}><th scope="row">{label}</th>
          {series.map(line => <td key={line.label}>{line.values[index] === null ? 'Missing' : money(line.values[index])}</td>)}
        </tr>)}</tbody>
      </table></div>
    </div>
  </figure>
}

export function Dashboard({ onSessionExpired, navigate, reports, csrf, initialMap, initialRecord }: { initialMap?:boolean; initialRecord?:string; csrf:string; navigate: (next: string) => void; reports?: boolean; onSessionExpired: () => void }) {
  const [horizon, setHorizon] = useState('30')
  const [view, setView] = useState(initialMap?'map':'overview')
  const [kind, setKind] = useState('')
  const [revision,refresh] = useState(0)
  useEffect(() => {
    const reload = () => refresh(value=>value+1)
    window.addEventListener('records-changed',reload)
    return () => window.removeEventListener('records-changed',reload)
  },[])
  const days=view==='map'?'90':horizon
  const [report, setReport] = useState<Report>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setReport(undefined)
    setError('')
    request<Report>('/dashboard?horizon_days=' + days).then(data => {
      if (active) setReport(data)
    }).catch(failure => {
      if (!active) return
      if (failure instanceof SessionError) onSessionExpired()
      else setError(failure instanceof Error ? failure.message : 'Dashboard unavailable')
    })
    return () => { active = false }
  }, [days,revision])
  const items = report?.items.filter(item => item.category === view) ?? []
  const month = report?.monthly_cash_flow.at(-1)
  const forecast = report?.forecast
  const gap = forecast?.first_gap
  const gapWithoutEstimates = forecast?.first_gap_before_estimated_receipts
  const explainedGap = gap ?? gapWithoutEstimates
  const movements = forecast?.series.flatMap(row => row.events.map(event => ({ ...event, date: row.date }))) ?? []
  const forecastDays = report && forecast ? Array.from({ length: Number(horizon) + 1 }, (_, index) => {
    const base = new Date(report.as_of + 'T00:00:00Z')
    base.setUTCDate(base.getUTCDate() + index)
    return base.toISOString().slice(0, 10)
  }) : []
  const cashByDay = new Map(forecast?.series.map(row => [row.date, row.available_cash_paise]))
  let cash = forecast?.starting_cash_paise ?? null
  const cashSeries = forecastDays.map(day => {
    if (cashByDay.has(day)) cash = cashByDay.get(day) ?? null
    return cash
  })

  const minimum = cashSeries.reduce<number | null>((low, value) =>
    value !== null && (low === null || value < low) ? value : low, null)
  const prior = report?.history.at(-2)
  const latest = report?.history.at(-1)
  const change = latest?.net_worth_paise != null && prior?.net_worth_paise != null &&
    !latest.missing_count && !prior.missing_count ? latest.net_worth_paise - prior.net_worth_paise : null

  if (reports) return error ? <p role="alert">{error}</p> : report ? <MonthlyReport rows={report.monthly_cash_flow}/> : <p role="status">Loading report…</p>
  return <section className="inventory dashboard" aria-label="Individual dashboard">
    <div className="heading"><div><h2>Your month ahead</h2>
      <p><span>Individual dashboard</span>{report && ' · As of ' + report.as_of}</p></div>
      <button onClick={() => navigate('add')}>＋ Add a record</button></div>
    <div className="actions" aria-label="Dashboard views">
      {[['overview', 'Overview'], ['map','Mind map'], ['investment', 'Investments'], ['liability', 'Liabilities']].map(([value, label]) =>
        <button key={value} type="button" aria-pressed={view === value} onClick={() => { setView(value); setKind('') }}>{label}</button>)}
    </div>
    {error && <p role="alert">{error}</p>}
    {!report && !error && <p role="status">Loading dashboard…</p>}
    {report&&view==='map'&&<div className="personal-map">
      {!report.map_records.length&&<FinanceTools csrf={csrf} navigate={navigate} expired={onSessionExpired}/>}
      <div className="flow-strip">
        <div>Known net worth<strong>{money(report.current.net_worth_paise)}</strong></div>
        <div>Income this month<strong>{month?.recorded_count?money(month.income_paise):'—'}</strong></div>
        <div>Outflow this month<strong>{month?.recorded_count?money(month.outflows_paise):'—'}</strong></div>
      </div>
      <LifeMap initialRecord={initialRecord} records={report.map_records} navigate={navigate}/>
    </div>}
    {report && forecast && month && view === 'overview' && <>
      {!report.map_records.length&&<FinanceTools csrf={csrf} navigate={navigate} expired={onSessionExpired}/>}
      {report.items.some(item=>item.label.startsWith("Demo · "))&&<p className="demo-notice">Demo records are included in your balances and forecasts. <button className="link" onClick={()=>navigate("account")}>Manage demo and reset</button></p>}
      <div className="grid">
      <article className="hero">
        <small>{gap ? 'First projected shortfall' : 'Cash forecast · ' + horizon + ' days'}</small>
        <h3>{gap ? money(gap.amount_paise) + ' short on ' + shortDate(gap.date) :
          forecast.starting_cash_paise === null ? 'Plan for your next bill' :
          minimum !== null ? money(minimum) + ' lowest on ' + shortDate(forecastDays[cashSeries.indexOf(minimum)]) : 'More details needed'}</h3>
        <p>{forecast.starting_cash_paise === null ? 'Start with a spendable balance and your next payment.' :
          forecast.missing_inputs.length ? 'Partial forecast based on known amounts.' : 'Based on your scheduled payments and receipts.'}</p>
        {!explainedGap && <button onClick={() => navigate(forecast.starting_cash_paise === null ? 'balance' : 'forecast')}>
          {forecast.starting_cash_paise === null ? 'Add a balance' : 'See forecast'} →</button>}
      {forecast.missing_inputs.length > 0 && <div className="data-block missing"><h4>Partial forecast · missing inputs</h4>
        <ul>{forecast.missing_inputs.map((item, index) => <li key={index}>{item.code === 'stale_opening_balance' && 'Opening balance needs updating · '}{item.label}</li>)}</ul>
      </div>}
      {explainedGap && <div className="data-block"><h4>Why this amount?</h4>
        <p>Spendable starting cash was {money(forecast.starting_cash_paise)}. {gap ? 'The projection nets recorded and expected movements by day.'
          : 'This comparison counts confirmed receipts and all scheduled outflows.'}</p>
        <ul>{forecast.opening_observations.map(row => <li key={row.id}>{row.label} · {money(row.paise)} on {row.date}</li>)}</ul>
        <p>Recorded change since balance observations {money(forecast.recorded_change_paise)}</p>
        <ul>{movements.filter(event => event.date <= explainedGap.date &&
          (gap || event.cash_paise < 0 || event.certainty === 'confirmed')).map(event =>
          <li key={event.id}>{event.date} · {event.cash_paise < 0
            ? <a href={'#dashboard-event-' + event.id}>{event.label}</a>
            : event.label} · {money(event.cash_paise)} · {event.certainty}</li>)}</ul>
      </div>}
      </article>
      <article className="panel"><h3>Today’s balances</h3>
      <dl><dt>Cash available</dt><dd>{money(forecast.starting_cash_paise)}</dd>
        <dt>Net worth</dt><dd>{money(report.current.net_worth_paise)}</dd>
        {gapWithoutEstimates && (gap?.date !== gapWithoutEstimates.date || gap?.amount_paise !== gapWithoutEstimates.amount_paise) && <>
          <dt>Shortfall without estimated receipts</dt><dd>{money(gapWithoutEstimates.amount_paise)} on {gapWithoutEstimates.date}</dd>
        </>}
      </dl><p>Net worth includes assets you can’t spend today.</p></article>
      </div>
      <HomeCanvas report={report} cash={cashSeries} days={horizon} csrf={csrf} expired={onSessionExpired}
        navigate={navigate} investments={type=>{setKind(type);setView('investment');document.querySelector('.dashboard')?.scrollIntoView()}}/>
      <div className="grid home-outlook" id="home-outlook">
      <article className="panel cash-chart"><div className="heading"><h3>Cash forecast</h3>
        <div className="switch">{['30','90'].map(days => <button key={days} aria-pressed={days === horizon} onClick={() => setHorizon(days)}>{days} days</button>)}</div></div>
      <Chart title="Projected daily available cash" labels={forecastDays} series={[
        { label: 'Projected cash', values: cashSeries },
        { label: 'First shortfall', values: forecastDays.map(day => day === gap?.date ? -gap.amount_paise : null) },
      ]} />
      <dl><dt>Projected cash on {forecastDays.at(-1)}</dt><dd>{money(cashSeries.at(-1) ?? null)}</dd></dl></article>
      <article className="panel"><div className="heading"><h3>Coming up</h3>
        <button className="link" onClick={() => navigate('calendar')}>View calendar</button></div>
        {!movements.length && <p>No upcoming events in this window.</p>}
        {movements.slice(0,4).map(event => <div className="event" key={event.id}>
          <time dateTime={event.date}>{new Date(event.date+'T00:00:00Z').toLocaleDateString('en-GB',{day:'2-digit',month:'short',timeZone:'UTC'})}</time>
          <div><strong>{event.label}</strong><br/>{event.certainty}</div>
          <strong className={event.cash_paise < 0 ? 'negative' : 'positive'}>{money(event.cash_paise)}</strong>
        </div>)}
      {movements.some(event => event.cash_paise < 0) && <div className="data-block"><h4>Upcoming commitments</h4>
        <ul>{movements.filter(event => event.cash_paise < 0).map(event =>
          <li key={event.id} id={'dashboard-event-' + event.id}>{event.due_on} · {event.label} · {money(-event.cash_paise)} · {event.certainty}</li>)}</ul>
      </div>}
      </article></div>
      <Simulation csrf={csrf}/>
      <ReviewDialog title="Weekly review and purchase planning"><Weekly csrf={csrf} navigate={navigate}/></ReviewDialog>
      <PersonalReview months={report.monthly_cash_flow} today={report.as_of} horizon={horizon}
        plans={report.recurring} csrf={csrf} navigate={navigate} expired={onSessionExpired} reload={()=>refresh(v=>v+1)}/>
      {report.components.some(g=>g.part_ids.length||report.items.find(i=>i.id===g.asset_id)?.category==='asset')&&
        <article className="panel"><h3>Assets & linked plans</h3>
          {report.components.map(g=>{
            const root=report.items.find(i=>i.id===g.asset_id)
            if(!root||(!g.part_ids.length&&root.category!=='asset'))return null
            return <div key={g.asset_id} className="plan-row"><div><strong>{root.label}</strong>
              <small>{root.kind} · {g.part_ids.length} linked · Equity {money(g.equity_paise)}</small></div>
              <button className="link" onClick={()=>navigate('inventory:'+root.id)}>Manage {root.label}</button></div>
          })}
        </article>}
      <Explain horizon={horizon} items={report.items}/>
      {report.recent.length > 0 && <article className="panel"><div className="heading">
        <h3>Recent transactions</h3><button className="link" onClick={()=>navigate('reports')}>View report</button></div>
        {report.recent.map(row=><div className="event" key={row.id}><span>{row.date}</span>
          <div>{row.label}</div><strong className={row.cash_paise < 0 ? 'negative' : 'positive'}>{money(row.cash_paise)}</strong></div>)}
      </article>}
      <div><article className="panel">
      <h3>Current position</h3>
      <dl><dt>Net worth as of {report.as_of}</dt><dd>{money(report.current.net_worth_paise)}</dd>
        <dt>Assets</dt><dd>{money(report.current.assets_paise)}</dd>
        <dt>Liabilities</dt><dd>{money(report.current.liabilities_paise)}</dd></dl>
      {report.current.missing_count > 0 && <p>{report.current.missing_count} balances missing from the known totals.</p>}
      <div className="data-block"><h4>Balance observations</h4>
        <ul>{report.items.map(item => <li key={item.id}>{item.label} · {money(item.amount_paise)}
          {item.observed_on && ' on ' + item.observed_on} · {item.value_status}</li>)}</ul>
      </div>
      <Chart title="Current assets and liabilities" labels={['Assets', 'Liabilities']}
        series={[{ label: 'Recorded value', values: [report.current.assets_paise, report.current.liabilities_paise] }]} />
      </article></div><article className="panel"><div className="heading"><h3>How your net worth changed</h3>
        <button className="link" onClick={()=>navigate('balance')}>Add a dated balance →</button></div>
      {change !== null ? <p>Compared with {prior?.month}, net worth {change === 0 ? 'was unchanged' :
        (change > 0 ? 'rose by ' : 'fell by ') + money(Math.abs(change))}.</p> :
        <p>Two consecutive months of complete balances are needed to compare net worth.</p>}
      {report.history.some(row => row.net_worth_paise !== null) ? <Chart title="Recorded net worth" labels={report.history.map(row =>
        row.observed_on ? row.observed_on + (row.missing_count ? ' (partial)' : '') : row.month)}
        series={[{ label: 'Net worth', values: report.history.map(row => row.net_worth_paise) }]} /> : <p>No dated net-worth history.</p>}
      <Chart title="Recorded monthly cash flow" labels={report.monthly_cash_flow.map(row => row.month)}
        series={[{ label: 'Income', values: report.monthly_cash_flow.map(row => row.recorded_count ? row.income_paise : null) },
          { label: 'Outflows', values: report.monthly_cash_flow.map(row => row.recorded_count ? row.outflows_paise : null) }]} />
    </article></>}
    {report && view !== 'overview' && view !== 'map' && <>
      <div className="portfolio" key={view}>
        <div className="portfolio-head">
          <h3>{view === 'investment' ? 'Investments' : 'Liabilities'}</h3>
          <News category={view}/>
        </div>
        {!items.length ? <p>No records in this view. Add an item in My money.</p> :
          <Portfolio items={items} debt={view==='liability'} kind={kind} choose={setKind} navigate={navigate}/>}
      </div>
    </>}
  </section>
}

const colors=['#25bc9b','#ffce75','#85b4ff','#ed9293','#caafff','#90c955','#38a9ca']
function Portfolio({items,debt,kind,choose,navigate}:{
  items:Item[];debt:boolean;kind:string;choose:(kind:string)=>void;navigate:(page:string)=>void
}){
  const [search,find]=useState('')
  const groups=new Map<string,Amount>()
  let total=0, missing=0
  for(const item of items){
    if(!groups.has(item.kind))groups.set(item.kind,null)
    if(item.amount_paise===null){missing++;continue}
    total+=item.amount_paise
    groups.set(item.kind,(groups.get(item.kind)??0)+item.amount_paise)
  }
  const sorted=[...groups].sort((a,b)=>(b[1]??-1)-(a[1]??-1))
  const canChart=total>0 && sorted.every(([,amount])=>(amount??0)>=0)
  let offset=0
  const slices=sorted.map(([name,amount],i)=>{
    const share=canChart && amount!==null ? amount/total*100 : null
    const start=offset
    offset+=share??0
    return {name,amount,share,start,color:colors[i%colors.length]}
  })
  const visible=items.filter(item=>(!kind||item.kind===kind)&&
    (item.label+' '+item.kind).toLowerCase().includes(search.trim().toLowerCase()))
  return <>
    <div className="allocation">
      <div className="portfolio-total">
        <div><span>{debt?'Known outstanding balance':'Known holding value'}</span>
          <strong>{money(missing===items.length?null:total)}</strong>
          <span>{items.length} {items.length===1?'record':'records'} · {missing?missing+' without a value':'All valued'}</span>
        </div>
        <svg viewBox="0 0 120 120" aria-hidden="true">
          <circle cx="60" cy="60" r="50" fill="none" stroke="#376566" strokeWidth="14"/>
          {slices.map(s=>s.share ? <circle key={s.name} cx="60" cy="60" r="50" pathLength="100"
            transform="rotate(-90 60 60)" fill="none" stroke={s.color} strokeWidth="14"
            strokeDasharray={s.share+' 100'} strokeDashoffset={-s.start}/> : null)}
          <text x="60" y="61" textAnchor="middle" fill="white" fontSize="26" fontWeight="700">{groups.size}</text>
          <text x="60" y="79" textAnchor="middle" fill="#ccede7" fontSize="12">{groups.size===1?'type':'types'}</text>
        </svg>
      </div>
      <div className="allocation-key">
        <h4>{debt?'Debt by type':'Allocation by investment type'} · All records</h4>
        {slices.map(s=><button key={s.name} aria-pressed={kind===s.name} onClick={()=>choose(kind===s.name?'':s.name)}>
          <i style={{background:s.color}}/>{s.name}<b>{money(s.amount)}</b>
          <span>{s.share===null?'—':s.share.toFixed(1)+'%'}</span>
        </button>)}
      </div>
    </div>
    <div className="hold-tools">
      <h4>{debt?'Debts':'Holdings'} ({visible.length})</h4>
      <label>Search<input type="search" placeholder="Name or type" value={search} onChange={e=>find(e.target.value)}/></label>
      <label>Filter by type<select value={kind} onChange={e=>choose(e.target.value)}>
        <option value="">All types</option>
        {[...groups.keys()].sort().map(value=><option key={value}>{value}</option>)}
      </select></label>
    </div>
    {!visible.length&&<p>No matching records. <button onClick={()=>{find('');choose('')}}>Clear filters</button></p>}
    <div className="holding-list">
      {visible.map(item=><ReviewDialog key={item.id} title={<span className="holding-row">
        <span className="holding-name"><b>{item.label}</b><small>{item.kind}</small></span>
        <span className="holding-date">{item.observed_on??'No date'} <em className={'quality '+item.value_status}>{item.value_status}</em></span>
        <span className="holding-price">{money(item.amount_paise)}
          <small>{debt?'Outstanding':'Holding value'}</small></span><span aria-hidden="true">›</span>
      </span>}>
        <dl><dt>Balance observation</dt><dd>{item.observed_on ?? 'Unknown'}</dd>
          {item.matures_on && <><dt>Maturity or closure</dt><dd>{item.matures_on}</dd></>}
          {debt && <>
            {item.annual_percent != null && <><dt>Current annual interest</dt><dd>{item.annual_percent}%</dd></>}
            <dt>Rate type</dt><dd>{item.rate_type ?? 'Unknown'}</dd><dt>Next reset</dt><dd>{item.next_reset_on ?? 'Unknown'}</dd>
            <dt>Minimum due</dt><dd>{money(item.minimum_due_paise)}</dd><dt>Credit limit</dt><dd>{money(item.credit_limit_paise)}</dd>
            <dt>Unused credit</dt><dd>{money(item.available_credit_paise)}</dd>
            {item.estimated_emi_paise !== null && <><dt>Estimated EMI</dt><dd>{money(item.estimated_emi_paise)}</dd></>}
          </>}
          {!debt && <><dt>Cost basis</dt><dd>{money(item.cost_basis_paise)}</dd>
            <dt>Unrealized gain or loss</dt><dd>{money(item.unrealized_gain_paise)}</dd></>}
        </dl>
        {debt && <button onClick={()=>navigate('loans:'+item.id)}>Rate history &amp; EMI schedule</button>}
        {item.upcoming.length > 0 && <><h4>Upcoming cash activity</h4><ul>{item.upcoming.map(row =>
          <li key={row.id}>{row.due_on} · {row.label} · {money(row.cash_paise)} · {row.certainty}</li>)}</ul></>}
        {item.valuations.length > 0 && <><h4>Recorded balances</h4><ul>{item.valuations.map(row =>
          <li key={row.id}>{row.observed_on} · {money(row.amount_paise)}</li>)}</ul></>}
        {item.recorded_activity.length > 0 && <><h4>Recorded cash activity</h4><ul>{item.recorded_activity.map(row =>
          <li key={row.id}>{row.settled_on} · {readable(row.kind)} · {money(row.amount_paise)}</li>)}</ul></>}
        <button onClick={()=>navigate('inventory:'+item.id)}>Open record</button>
      </ReviewDialog>)}
    </div>
  </>
}

function Trend({ labels, values, step, gap }: {labels: string[]; values: Amount[]; step: boolean; gap?: Amount[]}) {
  const [selected, select] = useState(0)
  const known = values.filter((value): value is number => value !== null)
  if (!known.length) return <p>No dated balances available for this period.</p>
  const low = Math.min(...known, 0)
  const high = Math.max(...known, 0)
  const x = (index: number) => 148 + index * 438 / Math.max(1, labels.length - 1)
  const y = (amount: number) => 158 - (amount - low) * 140 / (high - low || 1)
  const index = Math.min(selected, labels.length - 1)
  const value = values[index]
  const readout = labels[index] + ' · ' + money(value)
  function inspect(event: React.PointerEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect()
    const fraction = ((event.clientX - rect.left) / rect.width * 600 - 148) / 438
    select(Math.round(Math.max(0, Math.min(1, fraction)) * (labels.length - 1)))
  }
  return <>
    <div className="chart-value"><span>{labels[index]}</span><strong>{money(value)}</strong></div>
    <div className="dashboard-chart-scroll">
    <svg className="trend" viewBox="0 0 600 200" aria-hidden="true"
      onPointerDown={inspect} onPointerMove={event => { if (event.pointerType === 'mouse') inspect(event) }}>
    {low < 0 && high > 0 && <path d={'M148 '+y(0)+' H586'} stroke="#496565" strokeWidth="1.5"/>}
    {(low === high ? [low] : [high, (low+high)/2, low]).map(tick => <g key={tick}>
      <text x="139" textAnchor="end" y={y(tick)+5}>{money(Math.round(tick))}</text>
      <path d={'M148 '+y(tick)+' H586'} stroke="#b9d3cc"/>
    </g>)}
    {values.map((value,i) => {
      const prev = values[i-1]
      return <g key={i}>
        {value !== null && <>
          {prev != null && <path d={`M${x(i-1)} ${y(prev)} ${step ? 'H'+x(i)+' V' : 'L'+x(i)+' '}${y(value)}`} fill="none" stroke="#007369" strokeWidth="2.5" strokeDasharray={step ? '5 3' : undefined}/>}
          {(!step || value !== prev || gap?.[i] != null || i === values.length-1) && <circle cx={x(i)} cy={y(value)} r="5" fill={gap?.[i] != null ? '#bb391e' : '#00685f'}>
            <title>{labels[i]} · {money(value)}</title></circle>}
        </>}
        {i % Math.ceil(labels.length/5) === 0 && <text x={x(i)} y="188" textAnchor="middle">{step ? shortDate(labels[i]) : labels[i].slice(0,7)}</text>}
      </g>
    })}
    <path d={'M'+x(index)+' 10V160'} stroke="#247d74" strokeDasharray="4 3"/>
    {value !== null && <circle cx={x(index)} cy={y(value)} r="7" fill={value < 0 ? '#b23719' : '#007568'} stroke="white" strokeWidth="3"/>}
    </svg></div>
    {labels.length > 1 && <input className="chart-slider" type="range" min="0" max={labels.length-1}
      aria-label={step ? 'Explore projected cash by date' : 'Explore net worth by date'}
      aria-valuetext={readout} value={index} onChange={event=>select(event.currentTarget.valueAsNumber)}/>}
  </>
}

export function cashFlowCsv(lines: [string,number][]) {
  return ['Category,INR', ...lines.map(([label,value]) => {
    const name = readable(label).replace(/^\s*[=+@-]/, "'$&").replaceAll('"','""')
    return '"' + name + '",' + (value/100).toFixed(2)
  })].join('\r\n')
}

function MonthlyReport({ rows }: { rows: CashFlow[] }) {
  const [index,setIndex] = useState(rows.length-1)
  const [compare,setCompare] = useState(false)
  const previous = rows[index-1]
  const [breakdown,setBreakdown] = useState(true)
  const row = rows[index]
  if (!row) return <p>No recorded periods.</p>
  const groups = breakdown ? Object.entries(row.outflow_breakdown).sort((a,b)=>b[1]-a[1]) : []
  const lines: [string,number][] = [['Total income', row.income_paise], ['Total outflows',row.outflows_paise], ['Monthly surplus',row.surplus_paise]]
  if (compare && previous?.recorded_count) lines.push(['Surplus in ' + previous.month, previous.surplus_paise])
  const csv = cashFlowCsv([...lines,...groups])
  return <><h2>Create a report</h2><p>Individual · Review the figures before saving a copy.</p>
    <div className="builder"><aside className="panel">
      <h3>Choose the report period</h3>
      <label>Period<select value={index} onChange={event => setIndex(Number(event.target.value))}>
        {rows.map((r,i) => <option key={r.month} value={i}>{r.month}</option>)}</select></label>
      {!!previous?.recorded_count && <label><input type="checkbox" checked={compare} onChange={e => setCompare(e.target.checked)}/> Compare with {previous.month}</label>}
      <label><input type="checkbox" checked={breakdown} onChange={e => setBreakdown(e.target.checked)}/> Include breakdown</label>
      {!!row.recorded_count && <div className="actions"><button onClick={() => window.print()}>Print / Save PDF</button>
        <a download={'cash-flow-'+row.month+'.csv'} href={'data:text/csv;charset=utf-8,'+encodeURIComponent(csv)}>Export CSV</a></div>}
      <p>Downloaded copies cannot be recalled. Keep them private.</p>
    </aside>
    <article className="paper"><small>FinLife / Individual / Recorded · INR · Generated {new Date().toLocaleDateString("en-GB")}</small><h2>{row.month} cash flow</h2>
      {!row.recorded_count ? <p>No recorded cash activity this month.</p> : <>
      <div className="metrics">{lines.map(([label,value]) => <div key={label}>{label}<strong>{money(value)}</strong></div>)}</div>
      {breakdown && <h3>Where the money went</h3>}
      {groups.map(([key,value]) => <div className="event" key={key}>{readable(key)}
        <progress value={value} max={row.outflows_paise || 1}/><strong>{money(value)}</strong></div>)}
      {row.unknown_payout_splits > 0 && <p>Income excludes unclassified payout components.</p>}
      </>}
    </article></div></>
}
