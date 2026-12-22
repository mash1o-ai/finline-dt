import { Chart } from './Dashboard'
import React, { useEffect, useState } from 'react'
import { request, SessionError, type Session } from './api'

type Movement = {
  id: string; label: string; due_on: string; cash_paise: number
  income_paise: number | null; returned_principal_paise: number | null; certainty: string
}
type Rule = {
  product: string; jurisdiction: string; version: string; annual_percent: string; starts_on: string
  ends_before: string | null; source_url: string; reviewed_on: string
}
type Report = {
  as_of: string; starting_cash_paise: number | null
  opening_observations: { id: string; label: string; date: string; paise: number }[]
  series: { date: string; cash_change_paise: number; available_cash_paise: number | null; events: Movement[] }[]
  first_gap: { date: string; amount_paise: number } | null
  first_gap_before_estimated_receipts: { date: string; amount_paise: number } | null
  missing_inputs: { label: string; code: string }[]
  rule_versions: Rule[]
}
type Instalment = {
  id: string; instrument_id: string; label: string; due_on: string | null; gross_paise: number | null
  kind: string; status: string; settled_paise: number; revision: number
}
type Loan = { id: string; label: string; category: string; archived: boolean }
type Accrual = { interest_paise: number | null; missing_rule_on: string | null; segments: { rule: Rule }[] }
type Rate = {
  annual_percent: string; status: string; rule?: Rule | null
  repayment?: { status: string; emi_paise?: number; final_emi_paise?: number; interest_paise?: number; months?: number } | null
}

const currency = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })
const money = (paise: number | null) => paise === null ? 'Unknown' : currency.format(paise / 100)
const input = (form: FormData, key: string) => String(form.get(key) ?? '').trim()
function paise(value: string) {
  if (!/^\d{1,14}(\.\d{1,2})?$/.test(value)) throw new Error('Enter an INR amount with up to two decimal places.')
  const [whole, fraction = ''] = value.split('.')
  const result = Number(whole) * 100 + Number(fraction.padEnd(2, '0'))
  if (!Number.isSafeInteger(result) || result > 1_000_000_000_000_000) throw new Error('Amount is too large.')
  return result
}

const flagLabels: Record<string, string> = {
  stale_opening_balance: 'Opening balance needs updating',
  opening_balance: 'Cash balance missing', missing_date: 'Expected date missing', missing_amount: 'Amount missing',
  missing_inflow: 'Inflow missing', overdue_inflow: 'Overdue receipt needs a new date',
  unreconciled_settlement: 'Settlement needs a matching cash balance', missing_payout_split: 'Payout split missing',
  inconsistent_payout_split: 'Check payout split', unconfirmed_loan_revision: 'Lender terms need confirmation',
  incomplete_loan_rate: 'Modeled loan rate is incomplete', loan_model_difference: 'Lender amount differs from modeled EMI',
}
const today = () => new Date().toISOString().slice(0, 10)

export function Forecast({ session, onSessionExpired, navigate }: { navigate: (page: string) => void; session: Session; onSessionExpired: () => void }) {
  const [horizon, setHorizon] = useState('90')
  const [report, setReport] = useState<Report>()
  const [rules, setRules] = useState<Rule[]>([])
  const [loans, setLoans] = useState<Loan[]>([])
  const [occurrences, setOccurrences] = useState<Instalment[]>([])
  const [loan, setLoan] = useState('')
  const [instalment, setInstalment] = useState('')
  const [revisionAction, setRevisionAction] = useState('replace')
  const [accrual, setAccrual] = useState<Accrual>()
  const [rate, setRate] = useState<Rate>()
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  function handleError(failure: unknown) {
    if (failure instanceof SessionError) onSessionExpired()
    else setError(failure instanceof Error ? failure.message : 'Request failed')
  }

  function refresh() {
    return Promise.all([
      request<Report>('/forecast?horizon_days=' + horizon),
      request<Rule[]>('/calculation-rules'),
      request<Loan[]>('/instruments'),
      request<Instalment[]>('/occurrences'),
    ])
  }

  function accept([result, catalog, items, events]: Awaited<ReturnType<typeof refresh>>) {
    setReport(result)
    setRules(catalog)
    setLoans(items.filter(item => item.category === 'liability' && !item.archived))
    setOccurrences(events)
  }

  const [revision, invalidate] = useState(0)
  useEffect(()=>{
    const reload = () => invalidate(n=>n+1)
    window.addEventListener('records-changed',reload)
    return ()=>window.removeEventListener('records-changed',reload)
  },[])
  useEffect(() => {
    let current = true
    setReport(undefined)
    refresh().then(result => { if (current) accept(result) })
      .catch(failure => { if (current) handleError(failure) })
    return () => { current = false }
  }, [horizon,revision])

  function post<T>(path: string, body: object, key?: string) {
    return request<T>(path, { method: 'POST', body: JSON.stringify(body),
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': session.csrf_token, ...(key ? { 'Idempotency-Key': key } : {}) } })
  }

  async function submit(operation: () => Promise<void>) {
    setBusy(true)
    setError('')
    setNotice('')
    try { await operation() }
    catch (failure) { handleError(failure) }
    finally { setBusy(false) }
  }

  const upcoming = occurrences.filter(event => event.instrument_id === loan && event.kind === 'debt_payment' &&
    event.due_on && event.due_on >= (report?.as_of ?? today()) && event.status !== 'cancelled' &&
    event.status !== 'settled' && !event.settled_paise)
  const selected = upcoming.find(event => event.id === instalment)

  return <section className="inventory forecast" aria-label="Personal cash forecast">
    <div className="heading"><h2>Personal cash forecast</h2><button onClick={() => navigate('plan')}>＋ Schedule event</button></div>
    <label>Forecast window<select value={horizon} disabled={busy} onChange={event => setHorizon(event.target.value)}>
      <option value="30">Next 30 days</option><option value="90">Next 90 days</option>
    </select></label>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!report ? <p>{error ? 'Forecast unavailable' : 'Loading forecast…'}</p> : <>
      <dl>
        <dt>Starting cash on {report.as_of}</dt><dd>{money(report.starting_cash_paise)}</dd>
        <dt>First projected shortfall on known inputs</dt><dd>{report.first_gap
          ? money(report.first_gap.amount_paise) + ' on ' + report.first_gap.date
          : report.starting_cash_paise === null ? 'Unknown' : 'None in this window'}</dd>
        {report.first_gap_before_estimated_receipts &&
          (report.first_gap?.date !== report.first_gap_before_estimated_receipts.date ||
            report.first_gap?.amount_paise !== report.first_gap_before_estimated_receipts.amount_paise) && <>
          <dt>Shortfall without estimated receipts</dt><dd>{money(report.first_gap_before_estimated_receipts.amount_paise)}
            {' on '}{report.first_gap_before_estimated_receipts.date}</dd>
        </>}
      </dl>
      {report.opening_observations.length > 0 && <details><summary>Opening cash balances</summary>
        <ul>{report.opening_observations.map(row => <li key={row.id}>{row.label} · {money(row.paise)} on {row.date}</li>)}</ul>
      </details>}
      {report.missing_inputs.length > 0 && <details open><summary>Missing inputs and items to review</summary>
        <ul>{report.missing_inputs.map((row, index) => <li key={index}>{flagLabels[row.code] ?? row.code} · {row.label}</li>)}</ul>
      </details>}
      <button onClick={()=>navigate('loans')}>Manage rates and EMIs</button>
      {report.series.length > 0 && <Chart title="Projected daily available cash" labels={report.series.map(row=>row.date)}
        series={[{label:'Projected cash',values:report.series.map(row=>row.available_cash_paise)}]}/>}
      {report.series.length ? <div className="forecast-table"><table>
        <caption>Dated cash projection</caption>
        <thead><tr><th scope="col">Date and events</th><th scope="col">Change</th><th scope="col">Available cash</th></tr></thead>
        <tbody>{report.series.map(row => <tr key={row.date}><td>{row.date}<ul>
          {row.events.map(event => <li key={event.id}>{event.label} · {money(event.cash_paise)} · {event.certainty}
            {event.due_on < row.date && ' · overdue'}
            {event.returned_principal_paise ? ' · Principal ' + money(event.returned_principal_paise) : ''}
            {event.income_paise ? ' · Income ' + money(event.income_paise) : ''}</li>)}
        </ul></td><td>{money(row.cash_change_paise)}</td><td>{money(row.available_cash_paise)}</td></tr>)}</tbody>
      </table></div> : <p>No dated cash movements in this window.</p>}
      {report.rule_versions.length > 0 && <p>Applied loan rules {report.rule_versions.map(rule => rule.version).join(', ')}</p>}
    </>}
    <details><summary>Calculation rules</summary>
      <p>Enter illustrative or verified inputs. Source links are recorded for review.</p>
      {rules.length > 0 && <ul>{rules.map(rule => <li key={JSON.stringify([rule.product, rule.jurisdiction, rule.version])}>
        {rule.product} · {rule.jurisdiction} · {rule.version} · {rule.annual_percent}% from {rule.starts_on}
        {rule.ends_before ? ' until ' + rule.ends_before + ' (exclusive)' : ''}
      </li>)}</ul>}
      <form onSubmit={event => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        void submit(async () => {
          await post('/calculation-rules?close_previous=' + String(form.has('close_previous')), {
            product: input(form, 'product'), jurisdiction: input(form, 'jurisdiction'), version: input(form, 'version'),
            annual_percent: input(form, 'rate'), starts_on: input(form, 'start'), ends_before: input(form, 'end') || null,
            reviewed_on: input(form, 'review'), source_url: input(form, 'source'),
          })
          setRules(await request<Rule[]>('/calculation-rules'))
          setNotice('Calculation rule saved.')
        })
      }}>
        <RuleFields />
        <label>Version<input name="version" required maxLength={80} /></label>
        <label>Annual rate (%)<input name="rate" type="number" min="0" max="100" step="0.00001" required /></label>
        <label>Effective from<input name="start" type="date" required /></label>
        <label>Effective end (exclusive)<input name="end" type="date" /></label>
        <label>Source URL<input name="source" type="url" required /></label>
        <label>Reviewed on<input name="review" type="date" defaultValue={today()} required /></label>
        <label className="forecast-check"><input type="checkbox" name="close_previous" /> End the preceding open version on this start date</label>
        <button disabled={busy}>Save rule version</button>
      </form>
    </details>
    <details><summary>Interest preview</summary>
      <form onSubmit={event => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        void submit(async () => {
          setAccrual(undefined)
          setAccrual(await post<Accrual>('/calculation-rules/accrual', {
            product: input(form, 'product'), jurisdiction: input(form, 'jurisdiction'),
            principal_paise: paise(input(form, 'principal')), starts_on: input(form, 'start'),
            ends_before: input(form, 'end'), opening_on: input(form, 'opening') || null,
          }))
        })
      }}>
        <RuleFields />
        <label>Principal in INR<input name="principal" required inputMode="decimal" /></label>
        <label>Accrual from<input name="start" type="date" required /></label>
        <label>Accrual end (exclusive)<input name="end" type="date" required /></label>
        <label>Opening date for a fixed-at-opening rate<input name="opening" type="date" /></label>
        <button disabled={busy}>Preview interest</button>
      </form>
      {accrual && <p role="status">{accrual.missing_rule_on ? 'Missing rule on ' + accrual.missing_rule_on
        : money(accrual.interest_paise) + ' · ' + accrual.segments.map(segment => segment.rule.version).join(', ')}</p>}
    </details>
    <details><summary>Loan rate preview</summary>
      <form onSubmit={event => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        void submit(async () => {
          setRate(undefined)
          setRate(await post<Rate>('/loan-rates/preview', {
            product: input(form, 'product'), jurisdiction: input(form, 'jurisdiction'),
            contracted_percent: input(form, 'rate'), spread_percent: input(form, 'spread') || '0',
            as_of: input(form, 'as_of'), mode: input(form, 'mode'), reset_on: input(form, 'reset') || null,
            fixed_until: input(form, 'fixed_until') || null, floor_percent: input(form, 'floor') || '0',
            cap_percent: input(form, 'cap') || '100',
            outstanding_paise: input(form, 'balance') ? paise(input(form, 'balance')) : null,
            remaining_months: input(form, 'months') ? Number(input(form, 'months')) : null,
            contracted_emi_paise: input(form, 'emi') ? paise(input(form, 'emi')) : null,
            repayment_treatment: input(form, 'treatment') || null,
          }))
        })
      }}>
        <RuleFields />
        <label>Rate type<select name="mode"><option value="fixed">Fixed</option>
          <option value="floating">Floating</option><option value="hybrid">Hybrid</option></select></label>
        <label>Contracted rate (%)<input name="rate" type="number" min="0" max="100" step="0.00001" required /></label>
        <label>Spread (%)<input name="spread" type="number" step="0.00001" /></label>
        <label>Rate floor (%)<input name="floor" type="number" min="0" max="100" step="0.00001" /></label>
        <label>Rate cap (%)<input name="cap" type="number" min="0" max="100" step="0.00001" /></label>
        <label>Evaluate on<input name="as_of" type="date" defaultValue={today()} required /></label>
        <label>Contractual reset date<input name="reset" type="date" /></label>
        <label>Fixed period ends on<input name="fixed_until" type="date" /></label>
        <label>Outstanding balance in INR<input name="balance" inputMode="decimal" /></label>
        <label>Remaining term in months<input name="months" type="number" min="1" max="600" /></label>
        <label>Contracted EMI in INR<input name="emi" inputMode="decimal" /></label>
        <label>Modeled repayment treatment<select name="treatment"><option value="">Rate only</option>
          <option value="emi">Recalculate EMI for remaining term</option>
          <option value="tenure">Keep EMI and recalculate term</option>
          <option value="both">Calculate EMI for revised term</option></select></label>
        <button disabled={busy}>Preview loan rate</button>
      </form>
      {rate && <p role="status">{rate.annual_percent}% · {rate.status === 'missing_rule' ? 'Missing benchmark rule'
        : rate.status === 'missing_contract_terms' ? 'Missing contract terms'
        : rate.rule ? 'Modeled using ' + rate.rule.version : 'Contracted rate'}</p>}
      {rate?.repayment?.status === 'illustrative' && <p>Modeled EMI {money(rate.repayment.emi_paise ?? null)}
        {' · '}{rate.repayment.months} months · Total interest {money(rate.repayment.interest_paise ?? null)}
        {' · Final payment '}{money(rate.repayment.final_emi_paise ?? null)}</p>}
      {rate?.repayment?.status === 'payment_does_not_cover_interest' && <p>Contracted EMI does not cover the interest.</p>}
      {rate?.repayment?.status === 'beyond_600_months' && <p>The modeled term exceeds 600 months.</p>}
    </details>
    <details><summary>Lender schedule revision</summary>
      <form onSubmit={event => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        void submit(async () => {
          const due = input(form, 'due')
          const amount = input(form, 'amount')
          const changes = []
          if (revisionAction === 'add' && due && amount) {
            changes.push({ action: 'add', due_on: due, amount_paise: paise(amount) })
          } else if (selected && revisionAction === 'cancel') {
            changes.push({ action: 'cancel', event_id: selected.id, revision: selected.revision })
          } else if (selected && due && amount) {
            changes.push({ action: 'replace', event_id: selected.id, revision: selected.revision,
              due_on: due, amount_paise: paise(amount) })
          }
          const result = await post<{ status: string }>(`/instruments/${loan}/loan-revisions`, {
            source: input(form, 'source'), verified: form.has('verified'),
            effective_on: input(form, 'effective') || null, reset_on: input(form, 'reset') || null,
            treatment: input(form, 'treatment') || null, instalments: changes,
          }, crypto.randomUUID())
          accept(await refresh())
          setNotice(result.status === 'confirmed' ? 'Confirmed instalment updated.' : 'Pending review. Current dues remain visible.')
        })
      }}>
        <label>Liability<select required value={loan} onChange={event => { setLoan(event.target.value); setInstalment('') }}>
          <option value="">Choose liability</option>
          {loans.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
        </select></label>
        <label>Instalment action<select value={revisionAction} onChange={event => setRevisionAction(event.target.value)}>
          <option value="replace">Replace future instalment</option>
          <option value="add">Add lender-confirmed instalment</option>
          <option value="cancel">Cancel future instalment</option>
        </select></label>
        {revisionAction !== 'add' && <label>Unpaid instalment<select value={instalment} onChange={event => setInstalment(event.target.value)}>
          <option value="">Choose instalment</option>
          {upcoming.map(item => <option key={item.id} value={item.id}>{item.due_on} · {item.label} · {money(item.gross_paise)}</option>)}
        </select></label>}
        <label>Lender notice reference<input name="source" maxLength={80} required /></label>
        <label>Schedule effective from<input type="date" name="effective" /></label>
        <label>Contractual reset or repayment change date<input type="date" name="reset" /></label>
        <label>Repayment treatment<select name="treatment"><option value="">Unknown</option>
          <option value="emi">Change EMI</option><option value="tenure">Change tenure</option>
          <option value="both">Change EMI and tenure</option></select></label>
        {(revisionAction === 'add' || (selected && revisionAction === 'replace')) &&
          <div key={revisionAction + (selected?.id ?? '')}>
          <label>Revised due date<input name="due" type="date" defaultValue={selected?.due_on ?? ''} required /></label>
          <label>Revised EMI in INR<input name="amount" inputMode="decimal" required
            defaultValue={selected?.gross_paise == null ? '' : (selected.gross_paise / 100).toFixed(2)} /></label>
        </div>}
        <label className="forecast-check"><input type="checkbox" name="verified" /> I verified the figures against the lender notice</label>
        <button disabled={busy}>Save lender revision</button>
      </form>
    </details>
  </section>
}

function RuleFields() {
  return <>
    <label>Product or benchmark<input name="product" required maxLength={80} /></label>
    <label>Jurisdiction<input name="jurisdiction" defaultValue="IN" required maxLength={80} /></label>
  </>
}
