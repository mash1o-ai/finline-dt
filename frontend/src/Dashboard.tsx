import React, { useEffect, useState } from 'react'
import { request, SessionError } from './api'

type Amount = number | null
type Activity = { id: string; settled_on: string; kind: string; amount_paise: number }
type Movement = { id: string; label: string; date?: string; due_on: string; instrument_id: string; cash_paise: number; certainty: string }
type Position = { assets_paise: Amount; liabilities_paise: Amount; net_worth_paise: Amount; missing_count: number }
type Item = {
  id: string; label: string; kind: string; category: string; amount_paise: Amount; observed_on: string | null; value_status: string
  estimated_emi_paise: Amount; minimum_due_paise: Amount; available_credit_paise: Amount; credit_limit_paise: Amount; cost_basis_paise: Amount; unrealized_gain_paise: Amount
  next_reset_on: string | null; rate_type: string | null; matures_on: string | null
  upcoming: Movement[]; recorded_activity: Activity[]; valuations: { id: string; observed_on: string; amount_paise: Amount }[]
}
type CashFlow = {
  month: string; income_paise: number; passive_paise: number; outflows_paise: number; surplus_paise: number
  recorded_count: number; unknown_payout_splits: number; outflow_breakdown: Record<string, number>
}
type Report = {
  as_of: string; current: Position; history: (Position & { month: string; observed_on: string | null })[]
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
const readable = (value: string) => value.replaceAll('_', ' ')

export function Chart({ title, labels, series }: {
  title: string; labels: string[]; series: { label: string; values: Amount[] }[]
}) {
  const minimum = Math.min(0, ...series.flatMap(line => line.values.map(value => value ?? 0)))
  const maximum = Math.max(0, ...series.flatMap(line => line.values.map(value => value ?? 0)))
  const range = maximum - minimum || 1
  return <figure className="dashboard-chart">
    <figcaption>{title} (INR)</figcaption>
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
    </div>
    {series.length > 1 && <ul className="chart-legend">{series.map((line, index) => <li key={line.label}>
      <span aria-hidden="true" className={'dashboard-bar bar-' + index} />{line.label}
    </li>)}</ul>}
    {labels.length > 0 && <p className="chart-period">{labels[0]}{labels.length > 1 && ' to ' + labels.at(-1)}</p>}
    <details><summary>View {title.toLowerCase()} data</summary>
      <div className="forecast-table"><table><caption>{title} in INR</caption>
        <thead><tr><th scope="col">Period</th>{series.map(line => <th scope="col" key={line.label}>{line.label}</th>)}</tr></thead>
        <tbody>{labels.map((label, index) => <tr key={index}><th scope="row">{label}</th>
          {series.map(line => <td key={line.label}>{line.values[index] === null ? 'Missing' : money(line.values[index])}</td>)}
        </tr>)}</tbody>
      </table></div>
    </details>
  </figure>
}

export function Dashboard({ onSessionExpired, load = request }: {
  onSessionExpired: () => void; load?: typeof request
}) {
  const [horizon, setHorizon] = useState('30')
  const [commitmentsOpen, setCommitmentsOpen] = useState(false)
  const [view, setView] = useState('overview')
  const [kind, setKind] = useState('')
  const [report, setReport] = useState<Report>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setReport(undefined)
    setError('')
    load<Report>('/dashboard?horizon_days=' + horizon).then(data => {
      if (active) setReport(data)
    }).catch(failure => {
      if (!active) return
      if (failure instanceof SessionError) onSessionExpired()
      else setError(failure instanceof Error ? failure.message : 'Dashboard unavailable')
    })
    return () => { active = false }
  }, [horizon])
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

  return <section className="inventory dashboard" aria-label="Individual dashboard">
    <h2>Individual dashboard</h2>
    <div className="actions" aria-label="Dashboard views">
      {[['overview', 'Overview'], ['investment', 'Investments'], ['liability', 'Liabilities']].map(([value, label]) =>
        <button key={value} type="button" aria-pressed={view === value} onClick={() => { setView(value); setKind('') }}>{label}</button>)}
    </div>
    {error && <p role="alert">{error}</p>}
    {!report && !error && <p role="status">Loading dashboard…</p>}
    {report && forecast && month && view === 'overview' && <>
      <h3>Cash outlook</h3>
      <label>Projection window<select value={horizon} onChange={event => setHorizon(event.target.value)}>
        <option value="30">Next 30 days</option><option value="90">Next 90 days</option>
      </select></label>
      <dl><dt>Available cash on {report.as_of}</dt><dd>{money(forecast.starting_cash_paise)}</dd>
        <dt>First projected shortfall</dt><dd>{gap ? money(gap.amount_paise) + ' on ' + gap.date
          : forecast.starting_cash_paise === null ? 'Unknown' : 'None in this window'}</dd>
        {gapWithoutEstimates && (gap?.date !== gapWithoutEstimates.date || gap?.amount_paise !== gapWithoutEstimates.amount_paise) && <>
          <dt>Shortfall without estimated receipts</dt><dd>{money(gapWithoutEstimates.amount_paise)} on {gapWithoutEstimates.date}</dd>
        </>}
      </dl>
      {forecast.missing_inputs.length > 0 && <details><summary>Partial forecast · missing inputs</summary>
        <ul>{forecast.missing_inputs.map((item, index) => <li key={index}>{item.code === 'stale_opening_balance' && 'Opening balance needs updating · '}{item.label}</li>)}</ul>
      </details>}
      {explainedGap && <details><summary>Why this amount?</summary>
        <p>Spendable starting cash was {money(forecast.starting_cash_paise)}. {gap ? 'The projection nets recorded and expected movements by day.'
          : 'This comparison counts confirmed receipts and all scheduled outflows.'}</p>
        <ul>{forecast.opening_observations.map(row => <li key={row.id}>{row.label} · {money(row.paise)} on {row.date}</li>)}</ul>
        <p>Recorded change since balance observations {money(forecast.recorded_change_paise)}</p>
        <ul>{movements.filter(event => event.date <= explainedGap.date &&
          (gap || event.cash_paise < 0 || event.certainty === 'confirmed')).map(event =>
          <li key={event.id}>{event.date} · {event.cash_paise < 0
            ? <a href={'#dashboard-event-' + event.id} onClick={() => setCommitmentsOpen(true)}>{event.label}</a>
            : event.label} · {money(event.cash_paise)} · {event.certainty}</li>)}</ul>
      </details>}
      {movements.some(event => event.cash_paise < 0) && <details open={commitmentsOpen} onToggle={event => setCommitmentsOpen(event.currentTarget.open)}><summary>Upcoming commitments</summary>
        <ul>{movements.filter(event => event.cash_paise < 0).map(event =>
          <li key={event.id} id={'dashboard-event-' + event.id}>{event.due_on} · {event.label} · {money(-event.cash_paise)} · {event.certainty}</li>)}</ul>
      </details>}
      <Chart title="Projected daily available cash" labels={forecastDays} series={[
        { label: 'Projected cash', values: cashSeries },
        { label: 'First shortfall', values: forecastDays.map(day => day === gap?.date ? -gap.amount_paise : null) },
      ]} />
      <h3>Current position</h3>
      <dl><dt>Net worth as of {report.as_of}</dt><dd>{money(report.current.net_worth_paise)}</dd>
        <dt>Assets</dt><dd>{money(report.current.assets_paise)}</dd>
        <dt>Liabilities</dt><dd>{money(report.current.liabilities_paise)}</dd></dl>
      {report.current.missing_count > 0 && <p>{report.current.missing_count} balances missing from the known totals.</p>}
      <details><summary>Balance observations</summary>
        <ul>{report.items.map(item => <li key={item.id}>{item.label} · {money(item.amount_paise)}
          {item.observed_on && ' on ' + item.observed_on} · {item.value_status}</li>)}</ul>
      </details>
      <Chart title="Current assets and liabilities" labels={['Assets', 'Liabilities']}
        series={[{ label: 'Recorded value', values: [report.current.assets_paise, report.current.liabilities_paise] }]} />
      <h3>Recorded cash flow · {month.month}</h3>
      {month.recorded_count ? <dl><dt>Income</dt><dd>{money(month.income_paise)}</dd><dt>Passive income within total</dt><dd>{money(month.passive_paise)}</dd>
        <dt>Outflows</dt><dd>{money(month.outflows_paise)}</dd><dt>Surplus</dt><dd>{money(month.surplus_paise)}</dd>
        {Object.entries(month.outflow_breakdown).map(([label, amount]) => <React.Fragment key={label}>
          <dt>{readable(label)}</dt><dd>{money(amount)}</dd></React.Fragment>)}</dl> : <p>No recorded cash activity this month.</p>}
      {month.unknown_payout_splits > 0 && <p>Income excludes unclassified payout components.</p>}
      <h3>Recorded history</h3>
      {report.history.some(row => row.net_worth_paise !== null) ? <Chart title="Recorded net worth" labels={report.history.map(row =>
        row.observed_on ? row.observed_on + (row.missing_count ? ' (partial)' : '') : row.month)}
        series={[{ label: 'Net worth', values: report.history.map(row => row.net_worth_paise) }]} /> : <p>No dated net-worth history.</p>}
      <Chart title="Recorded monthly cash flow" labels={report.monthly_cash_flow.map(row => row.month)}
        series={[{ label: 'Income', values: report.monthly_cash_flow.map(row => row.recorded_count ? row.income_paise : null) },
          { label: 'Outflows', values: report.monthly_cash_flow.map(row => row.recorded_count ? row.outflows_paise : null) }]} />
    </>}
    {report && view !== 'overview' && <>
      <h3>{view === 'investment' ? 'Investments' : 'Liabilities'}</h3>
      <label>Filter by type<select value={kind} onChange={event => setKind(event.target.value)}>
        <option value="">All types</option>
        {[...new Set(items.map(item => item.kind))].sort().map(value => <option key={value}>{value}</option>)}
      </select></label>
      {!items.length && <p>No records in this view. Add an item in My money.</p>}
      {view === 'investment' && items.length > 0 && <InvestmentAllocation items={items} />}
      {items.filter(item => !kind || kind === item.kind).map(item => <details key={item.id}>
        <summary>{item.label} · {item.kind} · {money(item.amount_paise)} · {item.value_status}</summary>
        <dl><dt>Balance observation</dt><dd>{item.observed_on ?? 'Unknown'}</dd>
          {item.matures_on && <><dt>Maturity or closure</dt><dd>{item.matures_on}</dd></>}
          {view === 'liability' && <>
            <dt>Rate type</dt><dd>{item.rate_type ?? 'Unknown'}</dd><dt>Next reset</dt><dd>{item.next_reset_on ?? 'Unknown'}</dd>
            <dt>Minimum due</dt><dd>{money(item.minimum_due_paise)}</dd><dt>Credit limit</dt><dd>{money(item.credit_limit_paise)}</dd>
            <dt>Unused credit</dt><dd>{money(item.available_credit_paise)}</dd>
            {item.estimated_emi_paise !== null && <><dt>Estimated EMI</dt><dd>{money(item.estimated_emi_paise)}</dd></>}
          </>}
          {view === 'investment' && <><dt>Cost basis</dt><dd>{money(item.cost_basis_paise)}</dd>
            <dt>Unrealized gain or loss</dt><dd>{money(item.unrealized_gain_paise)}</dd></>}
        </dl>
        {item.upcoming.length > 0 && <><h4>Upcoming cash activity</h4><ul>{item.upcoming.map(row =>
          <li key={row.id}>{row.due_on} · {row.label} · {money(row.cash_paise)} · {row.certainty}</li>)}</ul></>}
        {item.valuations.length > 0 && <><h4>Recorded balances</h4><ul>{item.valuations.map(row =>
          <li key={row.id}>{row.observed_on} · {money(row.amount_paise)}</li>)}</ul></>}
        {item.recorded_activity.length > 0 && <><h4>Recorded cash activity</h4><ul>{item.recorded_activity.map(row =>
          <li key={row.id}>{row.settled_on} · {readable(row.kind)} · {money(row.amount_paise)}</li>)}</ul></>}
      </details>)}
    </>}
  </section>
}

function InvestmentAllocation({ items }: { items: Item[] }) {
  const groups = new Map<string, number>()
  for (const item of items) {
    if (item.amount_paise !== null) groups.set(item.kind, (groups.get(item.kind) ?? 0) + item.amount_paise)
  }
  return <details><summary>Allocation by investment type</summary>
    <p>Known holding value {groups.size ? money([...groups.values()].reduce((sum, amount) => sum + amount, 0)) : 'Unknown'}</p>
    <p>{items.filter(item => item.amount_paise === null).length} holdings without a value</p>
    <ul>{[...groups].map(([name, amount]) => <li key={name}>{name} · {money(amount)}</li>)}</ul>
  </details>
}
