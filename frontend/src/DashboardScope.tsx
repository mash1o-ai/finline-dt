import {Advanced} from './Advanced'
import {ExportReport} from './Planning'
import {LifeMap,type Branch} from './LifeMap'
import {Explain} from './Assistant'
import {Warranties} from './DocumentPlan'
import { createPortal } from 'react-dom'
import React, { useEffect, useState } from 'react'
import { request, SessionError } from './api'
import { Chart, Dashboard, money } from './Dashboard'

type Family = { id: string; name: string; role: 'admin' | 'member' }
type Position = { label: string; category: string; amount_paise: number | null; observed_on: string | null; source: string }
type Coverage = { id: string; label: string; due_on: string; amount_paise: number; received_paise: number
  eligible_pledged_paise: number; received_gap_paise: number; projected_gap_paise: number }
type Bill = Coverage & { payer: string | null; paid_paise: number }
type Totals = { net_worth_paise: number | null; assets_paise: number | null; liabilities_paise: number | null; missing_count: number }
type Report = {
  branches:Branch[]
  family: Family; as_of: string; current: Totals; positions: Position[]; history: (Totals & { month: string })[]
  recorded_activity: { month: string; received_paise: number | null; payments_paise: number | null }[]
  bills: Bill[]; goals: Coverage[]; reminders: Bill[]
  projection: { date: string; projected_gap_paise: number }[]
  first_gap: { date: string; projected_gap_paise: number } | null
}

export function DashboardScope({ onSessionExpired, navigate, page, session }: { session: { csrf_token:string }; navigate: (next: string) => void; page: string; onSessionExpired: () => void }) {
  const [families, setFamilies] = useState<Family[]>([])
  const [scope, setScope] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    request<Family[]>('/families', { signal: controller.signal })
      .then(result => { if (!controller.signal.aborted) setFamilies(result) })
      .catch(error => { if (!controller.signal.aborted && error instanceof SessionError) onSessionExpired() })
    return () => controller.abort()
  }, [])
  if (page === 'reports') return <><Advanced csrf={session.csrf_token}/><ExportReport families={families}/><Dashboard csrf={session.csrf_token} reports navigate={navigate} onSessionExpired={onSessionExpired}/></>
  return <>
    {document.getElementById('scope') && createPortal(<select aria-label="Dashboard scope" value={scope} onChange={event => setScope(event.target.value)}>
      <option value="">Individual</option>
      {families.map(family => <option value={family.id} key={family.id}>Family · {family.name}</option>)}
    </select>, document.getElementById('scope')!)}
    {!scope && <Warranties navigate={navigate}/>}
    {scope ? <FamilyReport admin={families.find(row=>row.id===scope)?.role === 'admin'} navigate={navigate} key={scope} familyId={scope} onSessionExpired={onSessionExpired} /> :
      <Dashboard initialMap={page.split(':')[0]==='mindmap'} initialRecord={page.split(':')[1]} csrf={session.csrf_token} navigate={navigate} onSessionExpired={onSessionExpired} />}
  </>
}

function FamilyReport({ admin, familyId, onSessionExpired,navigate }: { admin:boolean; navigate:(page:string)=>void; familyId: string; onSessionExpired: () => void }) {
  const [map,setMap]=useState(false)
  const [report, setReport] = useState<Report>()
  const [failure, setFailure] = useState('')
  const [horizon, setHorizon] = useState('30')
  const [revision, setRevision] = useState(0)
  function refresh() {
    setReport(undefined)
    setRevision(value => value + 1)
  }
  useEffect(() => {
    window.addEventListener('focus', refresh)
    window.addEventListener('records-changed', refresh)
    return () => {
      window.removeEventListener('focus', refresh)
      window.removeEventListener('records-changed', refresh)
    }
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    setReport(undefined)
    setFailure('')
    request<Report>('/families/' + familyId + '/dashboard?horizon_days=' + horizon, { signal: controller.signal })
      .then(value => { if (!controller.signal.aborted) setReport(value) })
      .catch(error => {
        if (controller.signal.aborted) return
        if (error instanceof SessionError) onSessionExpired()
        else setFailure(error.status === 404 ? 'Family access changed. Switch to an available view.' : error.message)
      })
    return () => controller.abort()
  }, [familyId, horizon, revision])

  return <section className="inventory dashboard" aria-label="Family dashboard">
    <div className="heading">
      <div><h2>Family dashboard{report && ' · ' + report.family.name}</h2>
        <p>Only shared items and contributions appear here.</p>
      </div>
      <button onClick={()=>navigate('family')}>{admin?'Manage members':'View family'}</button>
    </div>
    <div className="actions">
      <button aria-pressed={!map} onClick={()=>setMap(false)}>Overview</button>
      <button aria-pressed={map} onClick={()=>setMap(true)}>Mind map</button>
      <button type="button" onClick={refresh}>Refresh family dashboard</button>
    </div>
    {!map&&<label>Family projection window<select value={horizon} onChange={event => {
      setReport(undefined)
      setHorizon(event.target.value)
    }}>
      <option value="30">Next 30 days</option><option value="90">Next 90 days</option>
    </select></label>}
    {failure && <p role="alert">{failure}</p>}
    {!report && !failure && <p role="status">Loading family dashboard…</p>}
    {report&&map&&<LifeMap branches={report.branches} navigate={navigate}/>}
    {report && !map && <>
      <Explain family={familyId} horizon={horizon}/>
      <div className="grid"><article className="panel">
        <h3>Shared bills</h3>
        {report.bills.length === 0 && <p>No upcoming shared bills.</p>}
        {report.bills.map(bill => <section key={bill.id}>
          <strong>{bill.label} · due {bill.due_on}</strong>
          <div className="meter" aria-hidden="true">
            <i style={{width: 100 * bill.received_paise / bill.amount_paise + '%'}}/>
            <i style={{width: 100 * bill.eligible_pledged_paise / bill.amount_paise + '%'}}/>
          </div>
          <dl><dt>Received</dt><dd>{money(bill.received_paise)}</dd>
          <dt>Promised by due date</dt><dd>{money(bill.eligible_pledged_paise)}</dd>
          <dt>Gap after promises</dt><dd>{money(bill.projected_gap_paise)}</dd></dl>
        </section>)}
      </article><article className="panel"><h3>Shared financial position</h3>
      <dl><dt>Known net worth on {report.as_of}</dt><dd>{money(report.current.net_worth_paise)}</dd>
        <dt>Shared assets</dt><dd>{money(report.current.assets_paise)}</dd>
        <dt>Shared liabilities</dt><dd>{money(report.current.liabilities_paise)}</dd></dl>
      {report.current.missing_count > 0 && <p>{report.current.missing_count} shared balances are unknown.</p>}
      <div className="data-block"><h4>Included shared balances</h4>
        <ul>{report.positions.map((item, index) => <li key={index}>{item.label} · {item.source} · {money(item.amount_paise)}
          {item.observed_on && ' on ' + item.observed_on}</li>)}</ul>
      </div>
      </article></div>
      <Chart title="Current shared position" labels={['Assets', 'Liabilities']}
        series={[{ label: 'Known value', values: [report.current.assets_paise, report.current.liabilities_paise] }]} />
      <Chart title="Recorded shared net worth" labels={report.history.map(row => row.month + (row.missing_count && row.net_worth_paise !== null ? ' (partial)' : ''))}
        series={[{ label: 'Authorized recorded balances', values: report.history.map(row => row.net_worth_paise) }]} />
      <Chart title="Recorded shared activity" labels={report.recorded_activity.map(row => row.month)}
        series={[{ label: 'Received', values: report.recorded_activity.map(row => row.received_paise) },
          { label: 'Payments', values: report.recorded_activity.map(row => row.payments_paise) }]} />
      <h3>Shared bills</h3>
      <p>Bill coverage uses confirmed contributions, recorded payments and eligible pledges. Shared balances contribute to net worth.</p>
      <p>First projected gap {report.first_gap
        ? money(report.first_gap.projected_gap_paise) + ' on ' + report.first_gap.date : 'none in this window'}</p>
      <Chart title="Projected shared bill gaps" labels={report.projection.map(row => row.date)}
        series={[{ label: 'Projected gap', values: report.projection.map(row => row.projected_gap_paise) }]} />
      {report.reminders.length > 0 && <div className="data-block"><h4>Shared reminders</h4>
        <ul>{report.reminders.map(bill => <li key={bill.id}>{bill.label} · due {bill.due_on}
          {' · projected gap '}{money(bill.projected_gap_paise)}</li>)}</ul>
      </div>}
      {report.bills.length > 0 && <Chart title="Current shared bill funding" labels={report.bills.map(row => row.label + ' · ' + row.due_on)}
        series={[{ label: 'Received', values: report.bills.map(row => row.received_paise) },
          { label: 'Eligible pledges', values: report.bills.map(row => row.eligible_pledged_paise) }]} />}
      {report.bills.length ? <CoverageTable rows={report.bills} title="Shared bills" /> : <p>No unpaid shared bills in this window.</p>}
      {report.goals.length > 0 && <CoverageTable rows={report.goals} title="Shared goals" />}
    </>}
  </section>
}

function CoverageTable({ rows, title }: { rows: (Coverage | Bill)[]; title: string }) {
  return <div className="forecast-table"><table><caption>{title} in INR</caption>
    <thead><tr>{['Item and date', 'Target', 'Received', 'Eligible pledges', 'Gap on received funds', 'Projected gap'].map(label =>
      <th scope="col" key={label}>{label}</th>)}</tr></thead>
    <tbody>{rows.map(row => <tr key={row.id}><th scope="row">{row.label} · {row.due_on}
      {'payer' in row && ' · payer ' + (row.payer ?? 'unassigned')}</th>
      <td>{money(row.amount_paise)}</td><td>{money(row.received_paise)}</td><td>{money(row.eligible_pledged_paise)}</td>
      <td>{money(row.received_gap_paise)}</td><td>{money(row.projected_gap_paise)}</td>
    </tr>)}</tbody>
  </table></div>
}
