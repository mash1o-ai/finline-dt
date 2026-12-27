import {GuidedEntry} from './GuidedEntry'
import {mapPath} from './LifeMap'
import { TaskDialog } from './TaskDialog'
import { Pricing } from './Pricing'
import { optionalPaise as moneyValue } from './amount'
import React, { useEffect, useState } from 'react'
import { products } from './Loans'
import { AllocationForm, type Allocation } from './AllocationForm'
import { ApiError, request, SessionError, type Session } from './api'

const insuranceGroups = {
  'General': ['Insurance', 'Life insurance', 'Term insurance', 'Health insurance', 'Vehicle insurance', 'Home insurance'],
  'Investment-linked': ['ULIP', 'Endowment plan', 'Money-back plan', 'Child plan'],
  'Health': ['Family floater', 'Critical illness', 'Super top-up', 'Personal accident'],
  'Retirement': ['Pension policy', 'Annuity policy'],
  'Asset protection': ['Travel insurance', 'Jewellery insurance', 'Gadget insurance', 'Commercial property insurance'],
  'Liability protection': ['Home loan protection', 'Credit insurance', 'Professional indemnity'],
}

function insuranceOptions() {
  return Object.entries(insuranceGroups).map(([group, types]) =>
    <optgroup key={group} label={group}>
      {types.map(type => <option key={type}>{type}</option>)}
    </optgroup>)
}

const categories = {
  account: ['Bank account', 'Salary account', 'Current account', 'Savings account', 'Wallet', 'Cash'],
  investment: ['Stock', 'Bond', 'ETF', 'REIT', 'InvIT', 'Mutual fund', 'SIP holding', 'Fixed deposit', 'Recurring deposit', 'PPF', 'EPF', 'NPS', 'Gold', 'Crypto', 'Chit fund', 'Pension scheme', 'Digital asset'],
  asset: ['Property', 'Vehicle', 'Land', 'Equipment', 'Digital property'],
  liability: ['Credit card', 'Home loan', 'Car loan', 'Personal loan', 'Gold loan', 'Insurance policy loan','EMI purchase'],
  insurance: Object.values(insuranceGroups).flat(),
  bill: ['Subscription', 'OTT subscription', 'Mobile recharge', 'Gadget recharge', 'Broadband', 'Utility', 'Household expense', 'Rent paid', 'Income tax', 'Property tax', 'Shopping', 'Maintenance', 'Planned work', 'Other cost'],
  income: ['Salary', 'Bonus', 'Commission', 'Overtime', 'Invoice', 'Gig work', 'Business earnings', 'Rent',
    'Pension', 'Annuity', 'Benefits', 'Maintenance', 'Recurring gift or remittance', 'Refund', 'Dividend', 'Interest'],
  goal: ['Personal goal', 'Marriage', 'Travel', 'Education', 'Retirement', 'Emergency fund'],
  custom: ['Custom'],
} as const

const categoryLabels = {
  account: 'Accounts and cash', investment: 'Investments', asset: 'Other assets', liability: 'Liabilities',
  insurance: 'Insurance', bill: 'Bills and subscriptions', income: 'Income and receipts', goal: 'Goals', custom: 'Custom',
}

const eventKinds = {
  earned_income: 'Earned income', passive_income: 'Passive income', refund: 'Refund or reimbursement',
  other_receipt: 'Other receipt', transfer_in: 'Transfer in', loan_proceeds: 'Loan proceeds',
  asset_sale: 'Asset sale', fd_maturity: 'FD or RD maturity', chit_payout: 'Chit payout', bill: 'Bill or renewal',
  investment_contribution: 'Investment contribution or SIP', chit_instalment: 'Chit instalment',
  goal_contribution: 'Goal contribution', debt_payment: 'Debt payment', transfer_out: 'Transfer out',
}

type Category = keyof typeof categories
type EventKind = keyof typeof eventKinds
type Valuation = { observed_on: string | null; amount_paise: number | null }
type Shared = Valuation & { label: string; category: Category }
export type Instrument = Shared & {
  id: string; kind: string; notes: string; revision: number; archived: boolean
  credit_limit_paise: number | null; minimum_due_paise: number | null; rate_type: string | null
  next_reset_on: string | null; matures_on: string | null; cost_basis_paise: number | null
  related_id: string | null; target_paise: number | null; target_date: string | null
}
type Family = { id: string; name: string }
type Settlement = {
  id: string; settled_on: string; amount_paise: number; principal_paise: number | null; interest_paise: number | null
}
export type CashEvent = {
  id: string; instrument_id: string; label: string; kind: EventKind; due_on: string | null
  gross_paise: number | null; expected_interest_paise: number | null; credit_paise: number; net_paise: number | null; remaining_paise: number | null
  settled_paise: number; settlements: Settlement[]; revision: number
  direction: 'in' | 'out'; overdue: boolean; status: string
  certainty: 'estimated' | 'confirmed'; allocation_priority: number
}
export type AssetGroup={asset_id:string;part_ids:string[];debt_paise:number|null;equity_paise:number|null}
export type Summary = {
  components:AssetGroup[]
  as_of: string; assets_paise: number; liabilities_paise: number; net_worth_paise: number
  missing_assets: number; missing_liabilities: number; cash_received_paise: number
  earned_income_paise: number; passive_income_paise: number; refunds_paise: number
  returned_principal_paise: number; unknown_payout_splits: number
  goals: Array<{ id: string; label: string; target_paise: number | null; target_date: string | null; contributed_paise: number }>
}
type Funding = { remaining_paise: number; covered_paise: number; gap_paise: number }
type Commitment = { id: string; instrument_id: string; kind: EventKind; label: string; starts_on: string; frequency: string; closed_on: string | null }
type Reminder = { id: string; label: string; due_on: string; remaining_paise: number | null; overdue: boolean }
type PayrollEntry = {instrument_id:string;salary_id:string;paid_on:string;label:string;amount_paise:number}
type InventoryData = {
  payroll:PayrollEntry[]
  items: Instrument[]; events: CashEvent[]; summary: Summary; families: Family[]
  commitments: Commitment[]; reminders: Reminder[]; allocations: Allocation[]
}
const fundingIncomeKinds = new Set(['earned_income', 'passive_income', 'fd_maturity', 'chit_payout'])
type CashPreset = { kind: EventKind; choices?: EventKind[]; action: string; date?: string | null; recurring?: boolean; card?: boolean }

function cashPresets(item: Instrument): CashPreset[] {
  if (item.category === 'account') return [{
    kind: 'other_receipt', action: 'Add next deposit',
    choices: ['other_receipt', 'earned_income', 'passive_income', 'refund', 'transfer_in'],
  }]
  if (item.category === 'bill') return [{ kind: 'bill', action: 'Schedule next bill', recurring: true }]
  if (item.category === 'insurance') return [{ kind: 'bill', action: 'Schedule premium renewal', recurring: true }]
  if (item.category === 'liability') return item.kind === 'Credit card'
    ? [{ kind: 'debt_payment', action: 'Plan card payment', card: true }]
    : [{ kind: 'debt_payment', action: 'Add next EMI', recurring: true }]
  if (item.category !== 'investment') return []
  if (item.kind === 'Fixed deposit' || item.kind === 'Recurring deposit') {
    return [{ kind: 'fd_maturity', action: 'Record expected maturity', date: item.matures_on }]
  }
  if (item.kind === 'Chit fund') return [
    { kind: 'chit_instalment', action: 'Schedule chit instalment', recurring: true },
    { kind: 'chit_payout', action: 'Record expected chit payout' },
  ]
  if (item.kind === 'SIP holding' || item.kind === 'Mutual fund') {
    return [{ kind: 'investment_contribution', action: 'Schedule contribution', recurring: true }]
  }
  return []
}


const rupees = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 })
const money = (paise: number | null) => paise === null ? 'Unknown' : rupees.format(paise / 100)
const amountInput = (paise: number | null) => paise === null ? '' : (paise / 100).toFixed(2)
const isoToday = () => new Date().toISOString().slice(0, 10)
const text = (data: FormData, name: string) => String(data.get(name) ?? '').trim()
const dateValue = (data: FormData, name: string) => text(data, name) || null

function paise(data: FormData, name: string): number | null {
  return moneyValue(text(data, name))
}


function Amount({ name, label, value = '', required = false }: {
  name: string; label: string; value?: string; required?: boolean
}) {
  return <label>{label}<input name={name} inputMode="decimal" defaultValue={value} required={required} /></label>
}

function ItemForm({ item, items, busy, submit, navigate, parentId }: { parentId?:string; navigate?: (page:string)=>void;
  item?: Instrument; items: Instrument[]; busy: boolean; submit: (data: FormData) => void
}) {
  const [category, setCategory] = useState<Category>(item?.category ?? 'account')
  const [assetId,setAssetId]=useState(parentId??'')
  const linkedAsset=items.find(row=>row.id===assetId)
  const options: readonly string[] = categories[category]
  const [kind, setKind] = useState<string>(item ? (options.includes(item.kind) ? item.kind : 'manual') : options[0])
  return <form aria-label={item ? "Edit inventory item" : "New inventory item"} onSubmit={event => {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    if (navigate && category === 'liability' && products.includes(kind)) {
      navigate('loans::'+kind+':'+encodeURIComponent(text(values,'label'))+'::'+text(values,'asset_id'))
      return
    }
    submit(values)
  }}>
    <p className="map-path">Map category · {mapPath(category,kind,linkedAsset?.label)}</p>
    <label>Item label<input name="label" required maxLength={80} defaultValue={item?.label} /></label>
    <label>Category<select name="category" value={category} onChange={event => {
      const value = event.target.value as Category
      setCategory(value)
      if(!item)setAssetId('')
      setKind(categories[value][0])
    }}>{Object.entries(categoryLabels).map(([value, title]) => <option key={value} value={value}>{title}</option>)}</select></label>
    <label>Type<select value={kind} onChange={event => setKind(event.target.value)} name="type">
      {category === 'insurance' ? insuranceOptions() : categories[category].map(value => <option key={value}>{value}</option>)}
      <option value="manual">Other type</option>
    </select></label>
    {kind === 'manual' && <label>Custom type<input name="custom_kind" required maxLength={80} defaultValue={item?.kind} /></label>}
    {!item && ['asset', 'investment', 'account'].includes(category) && <>
      <Amount name="initial" label="Current value in INR (optional)" />
      <label>Valuation date<input type="date" name="observed_on" required max={isoToday()} defaultValue={isoToday()} /></label>
    </>}
    <div className="item-options"><h4>Optional item details</h4>
    <label>Private notes<textarea name="notes" maxLength={2000} defaultValue={item?.notes} /></label>
    {!item&&['insurance','bill','liability','income','goal'].includes(category)&&items.some(i=>!i.archived&&['asset','investment'].includes(i.category))&&
      <label>Linked asset (optional)<select name="asset_id" value={assetId} onChange={e=>setAssetId(e.target.value)}><option value="">No asset</option>
        {items.filter(i=>!i.archived&&['asset','investment'].includes(i.category)).map(i=><option key={i.id} value={i.id}>{i.label} · {i.kind}</option>)}
      </select></label>}
    <label>Related item (reference only)<select name="related_id" defaultValue={item?.related_id ?? ''}>
      <option value="">None</option>
      {items.filter(row => row.id !== item?.id).map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
    </select></label>
    {category === 'liability' && <>
      <Amount name="credit_limit" label="Credit limit in INR" value={amountInput(item?.credit_limit_paise ?? null)} />
      <Amount name="minimum_due" label="Minimum due in INR" value={amountInput(item?.minimum_due_paise ?? null)} />
      <label>Rate type<select name="rate_type" defaultValue={item?.rate_type ?? ''}>
        <option value="">Unknown</option><option value="fixed">Fixed</option>
        <option value="floating">Floating</option><option value="hybrid">Hybrid</option>
      </select></label>
      <label>Next reset date<input name="next_reset_on" type="date" defaultValue={item?.next_reset_on ?? ''} /></label>
    </>}
    {category === 'investment' && <Amount name="cost_basis" label="Cost basis in INR" value={amountInput(item?.cost_basis_paise ?? null)} />}
    {(category === 'investment' || category === 'liability') && <label>Maturity or expected closure date
      <input name="matures_on" type="date" defaultValue={item?.matures_on ?? ''} /></label>}
    </div>
    {category === 'goal' && <>
      <Amount name="target" label="Goal target in INR" value={amountInput(item?.target_paise ?? null)} />
      <label>Goal target date<input type="date" name="target_date" defaultValue={item?.target_date ?? ''} /></label>
    </>}
    <button disabled={busy}>{item ? 'Save item changes' : category === 'liability' && products.includes(kind) ? 'Enter EMI details →' : 'Add private item'}</button>
  </form>
}

function EventForm({ event, recurring = false, preset, item, busy, submit }: {
  event?: CashEvent; recurring?: boolean; preset?: CashPreset; item?: Instrument; busy: boolean
  submit: (data: FormData, retryKey: string) => Promise<boolean> | void
}) {
  const [kind, setKind] = useState<EventKind>(event?.kind ?? preset?.kind ?? 'bill')
  const [choice, setChoice] = useState('')
  const [key, setKey] = useState(() => crypto.randomUUID())
  return <form aria-label={recurring ? "New recurring commitment" : event ? "Edit cash event" : "New cash event"}
    onSubmit={async e => {
      e.preventDefault()
      const form = e.currentTarget
      const values = new FormData(form)
      if (preset?.card && choice === 'statement') values.set('gross', text(values, 'statement'))
      if (preset?.card && choice === 'minimum' && item?.minimum_due_paise != null) {
        values.set('gross', amountInput(item.minimum_due_paise))
      }
      if (await submit(values, key) && !event) {
        form.reset()
        setChoice('')
        setKey(crypto.randomUUID())
      }
    }}>
    <label>Event label<input name="label" required maxLength={80} defaultValue={event?.label ?? (preset && item ? item.label : undefined)} /></label>
    {preset && !preset.choices ? <input type="hidden" name="kind" value={kind} /> :
      <label>Event type<select name="kind" value={kind} onChange={e => setKind(e.target.value as EventKind)}>
      {(preset?.choices ?? Object.keys(eventKinds) as EventKind[]).map(value =>
        <option key={value} value={value}>{eventKinds[value]}</option>)}
    </select></label>}
    {recurring ? <>
      <label>First due date<input type="date" name="starts_on" min={isoToday()} required /></label>
      <label>Frequency<select name="frequency" defaultValue="monthly">
        <option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="yearly">Yearly</option>
      </select></label>
    </> : <label>Expected date<input type="date" name="due_on" defaultValue={event?.due_on ?? preset?.date ?? ''} /></label>}
    {(preset || fundingIncomeKinds.has(kind) || event?.certainty === 'confirmed') &&
      <label>{fundingIncomeKinds.has(kind) ? 'Expected income certainty' : 'Schedule certainty'}<select name="certainty" defaultValue={event?.certainty ?? 'estimated'}>
      <option value="estimated">Estimated</option><option value="confirmed">Confirmed</option>
    </select></label>}
    {preset?.card && <>
      <p>Recorded minimum {money(item?.minimum_due_paise ?? null)} · Outstanding balance {money(item?.amount_paise ?? null)}</p>
      <label>Amount to schedule<select required value={choice} onChange={e => setChoice(e.target.value)}>
        <option value="">Choose payment amount</option>
        <option value="statement">Statement amount</option>
        <option value="minimum" disabled={!item?.minimum_due_paise}>Recorded minimum</option>
        <option value="custom">Another amount</option>
      </select></label>
      {choice === 'statement' && <Amount name="statement" label="Statement amount in INR" required />}
    </>}
    {(!preset?.card || choice === 'custom') &&
      <Amount name="gross" label="Expected amount in INR" required={preset?.card} value={amountInput(event?.gross_paise ?? null)} />}
    {!recurring && (kind === 'fd_maturity' || kind === 'chit_payout') &&
      <Amount name="expected_interest" label="Expected interest or income in INR" value={amountInput(event?.expected_interest_paise ?? null)} />}
    {kind === 'chit_instalment' && <Amount name="credit" label="Confirmed credit in INR" value={amountInput(event?.credit_paise ?? null)} />}
    <button disabled={busy}>{recurring ? 'Create commitment' : event ? 'Save event changes' : preset ? 'Save planned event' : 'Add cash event'}</button>
  </form>
}

function PlannedActivity({ error, item, preset, events, commitments, busy, save }: {
  error: string; item: Instrument; preset: CashPreset; events: CashEvent[]; commitments: Commitment[]; busy: boolean
  save: (values: FormData, key: string, recurring: boolean) => Promise<boolean>
}) {
  const [recurring, setRecurring] = useState(false)
  return <>
    {events.length > 0 && <ul>{events.slice(0, 5).map(event => <li key={event.id}>
      <a href={'#cash-event-' + event.id} onClick={() => {
        const target = document.getElementById('cash-event-' + event.id)
        if (target instanceof HTMLButtonElement) target.click()
      }}>Edit {event.label} · {event.due_on ?? 'Date unknown'}</a>
      {' · Remaining '}{money(event.remaining_paise)}
    </li>)}</ul>}
    <TaskDialog closeOnSave error={error} title={preset.action}>
    {commitments.length > 0 && <p>An active repeating schedule already exists for this activity.</p>}
    {preset.recurring && <label><input type="checkbox" checked={recurring}
      onChange={event => setRecurring(event.target.checked)} /> Repeat this event</label>}
    <EventForm key={String(recurring)} recurring={recurring} preset={preset} item={item} busy={busy}
      submit={(form, key) => save(form, key, recurring)} />
    </TaskDialog>
  </>
}

function SettlementForm({ event, busy, submit }: {
  event: CashEvent; busy: boolean; submit: (data: FormData, key: string) => Promise<boolean>
}) {
  const [key, setKey] = useState(() => crypto.randomUUID())
  return <form onSubmit={async e => {
    e.preventDefault()
    const form = e.currentTarget
    if (await submit(new FormData(form), key)) {
      form.reset()
      setKey(crypto.randomUUID())
    }
  }}>
    <label>Actual date<input name="settled_on" type="date" required defaultValue={isoToday()} /></label>
    <Amount name="actual" label="Actual amount in INR" required />
    {(event.kind === 'fd_maturity' || event.kind === 'chit_payout') && <>
      <Amount name="interest" label="Known interest or income in INR" />
      <Amount name="principal" label="Known returned principal in INR" />
    </>}
    <button disabled={busy}>{event.direction === 'in' ? 'Record receipt' : 'Record payment'}</button>
  </form>
}

export function Inventory({ session, onSessionExpired, page, navigate }: { page?: string; navigate: (page: string) => void; session: Session; onSessionExpired: () => void }) {
  const [data, setData] = useState<InventoryData | null>(null)
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(page?.startsWith('inventory:')?page.split(':')[1]:'')
  const [history, setHistory] = useState<Valuation[] | null>(null)
  const [category, setCategory] = useState('')
  const [familyId, setFamilyId] = useState('')
  const [shared, setShared] = useState<{ familyId: string; items: Shared[] } | null>(null)
  const [preview, setPreview] = useState<{ familyId: string; itemId: string; item: Shared } | null>(null)
  const [funding, setFunding] = useState<Funding | null>(null)
  const [search,setSearch] = useState('')
  const [filter,setFilter] = useState('all')
  const [showCancelled, setShowCancelled] = useState(false)

  function reload() {
    setShared(null)
    setHistory(null)
    setFunding(null)
    setRevision(value => value + 1)
  }

  useEffect(() => {
    window.addEventListener('focus', reload)
    window.addEventListener('records-changed', reload)
    return () => {
      window.removeEventListener('focus', reload)
      window.removeEventListener('records-changed', reload)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal }
    void request('/commitments/materialize', {
      ...options, method: 'POST', headers: { 'X-CSRF-Token': session.csrf_token },
    }).then(() => Promise.all([
      request<Instrument[]>('/instruments', options),
      request<CashEvent[]>('/occurrences', options),
      request<Summary>('/inventory/summary', options),
      request<Family[]>('/families', options),
      request<Commitment[]>('/commitments', options),
      request<Reminder[]>('/reminders', options),
      request<Allocation[]>('/income-allocations', options),
      page==='inventory'?request<PayrollEntry[]>('/documents/payroll', options):Promise.resolve([]),
    ])).then(([items, events, summary, families, commitments, reminders, allocations, payroll]) => {
      if (!controller.signal.aborted) setData({ items, events, summary, families, commitments, reminders, allocations, payroll })
    }).catch((failure: Error) => {
      if (!controller.signal.aborted) {
        if (failure instanceof SessionError) onSessionExpired()
        else setError(failure.message)
      }
    })
    return () => controller.abort()
  }, [revision, session.id])

  useEffect(() => {
    if (!familyId) return
    const controller = new AbortController()
    void request<Shared[]>('/families/' + familyId + '/shared-items', { signal: controller.signal })
      .then(items => { if (!controller.signal.aborted) setShared({ familyId, items }) })
      .catch((failure: Error) => {
        if (controller.signal.aborted) return
        if (failure instanceof SessionError) onSessionExpired()
        else if (failure instanceof ApiError && failure.status === 404) {
          setShared(null)
          setPreview(null)
          setFamilyId('')
          setError('Access to the selected family changed.')
        } else setError(failure.message)
      })
    return () => controller.abort()
  }, [familyId, revision, session.id])

  useEffect(() => {
    if (!selected) return
    const controller = new AbortController()
    void request<Valuation[]>('/instruments/' + selected + '/valuations', { signal: controller.signal })
      .then(rows => { if (!controller.signal.aborted) setHistory(rows) })
      .catch((failure: Error) => {
        if (!controller.signal.aborted) {
          if (failure instanceof SessionError) onSessionExpired()
          else setError(failure.message)
        }
      })
    return () => controller.abort()
  }, [selected, revision, session.id])

  async function action(operation: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      const dialog = document.activeElement?.closest('dialog')
      await operation()
      if (dialog?.dataset.closeOnSave) dialog.close()
      return true
    } catch (failure) {
      if (failure instanceof SessionError) onSessionExpired()
      else setError(failure instanceof Error ? failure.message : 'Inventory action failed.')
      return false
    } finally {
      setBusy(false)
    }
  }

  function write<T>(path: string, method: string, body?: object, key?: string) {
    return request<T>(path, {
      method,
      headers: { 'X-CSRF-Token': session.csrf_token, ...(body && { 'Content-Type': 'application/json' }),
        ...(key && { 'Idempotency-Key': key }) },
      body: body && JSON.stringify(body),
    })
  }

  function itemPayload(form: FormData) {
    return {
      label: text(form, 'label'), category: text(form, 'category'),
      kind: text(form, 'type') === 'manual' ? text(form, 'custom_kind') : text(form, 'type'),
      notes: text(form, 'notes'), related_id: text(form, 'related_id') || null,
      credit_limit_paise: paise(form, 'credit_limit'), minimum_due_paise: paise(form, 'minimum_due'),
      rate_type: text(form, 'rate_type') || null, next_reset_on: dateValue(form, 'next_reset_on'),
      matures_on: dateValue(form, 'matures_on'), cost_basis_paise: paise(form, 'cost_basis'),
      target_paise: paise(form, 'target'), target_date: dateValue(form, 'target_date'),
    }
  }

  const item = data?.items.find(row => row.id === selected)
  const parents = new Map(data?.summary.components.flatMap(g=>g.part_ids.map(id=>[id,g.asset_id] as const)))
  const labels = new Map(data?.items.map(i=>[i.id,i.label]))
  const group = data?.summary.components.find(g=>g.asset_id===selected)
  const parent = data?.summary.components.find(g=>g.part_ids.includes(selected))
  function openItem(id:string){
    setPreview(null)
    setHistory(null)
    setSelected(id)
    setError('')
  }
  useEffect(()=>{
    if(item) document.getElementById('asset-detail')?.scrollIntoView({block:'start'})
  },[item?.id])
  const summary = data?.summary
  const itemPath = '/instruments/' + selected
  const [shareHistory, setShareHistory] = useState(false)
  const grantPath = '/families/' + familyId + '/grants/' + selected

  const visibleEvents = data?.events.filter(event => {
    if (!showCancelled && event.status === 'cancelled') return false
    if (filter === 'open' && ['settled','cancelled'].includes(event.status)) return false
    if (filter === 'overdue' && !event.overdue) return false
    if (filter === 'settled' && event.status !== 'settled') return false
    return [event.label, event.due_on, eventKinds[event.kind]].join(' ').toLowerCase().includes(search.trim().toLowerCase())
  }) ?? []
  const loaded = Boolean(data)
  useEffect(() => {
    if (loaded && page === 'calendar') {
      document.getElementById(page)?.focus()
    }
  }, [loaded, page])
  if (page === 'shopping' || page === 'add' || page === 'balance' || page === 'plan') return <section className="inventory">
    <div className="heading"><h2>Add a record</h2><div className="actions">
      <button onClick={()=>navigate('shopping')}>Shopping</button>
      <button onClick={()=>navigate('loans')}>Loan / EMI purchase</button>
    </div></div>
    {error && <p role="alert">{error}</p>}
    {data&&page==='add'&&<TaskDialog title="Plan several entries">
      <GuidedEntry items={data.items} csrf={session.csrf_token} saved={()=>{reload();navigate('calendar')}}/>
    </TaskDialog>}
    {data ? <RecordEntry data={data} busy={busy} action={action} write={write} reload={reload}
      navigate={navigate} initial={page === 'add' ? 'actual' : page}/> : !error && <p role="status">Loading records…</p>}
  </section>
  return <section className="inventory" aria-label="My money">
    <div className="heading"><h2>{page === 'calendar' ? 'Calendar' : 'My money'}</h2><button onClick={() => navigate('add')}>＋ Add a record</button></div>
    {page !== 'calendar' && <p>Add an item to track what you own or owe. Select it to link loans, insurance or upkeep. All entries start private.</p>}
    <button type="button" className="link" onClick={reload} disabled={busy}>Refresh inventory</button>
    {error && <p role="alert">{error}</p>}
    {!data && !error && <p role="status">Loading inventory…</p>}
      {page !== 'calendar' && summary && Boolean(summary.missing_assets + summary.missing_liabilities) &&
        <p>Incomplete values: {summary.missing_assets} assets and {summary.missing_liabilities} liabilities.</p>}
    {data && <>
      {page !== 'calendar' && <>
      <TaskDialog closeOnSave error={error} title="Add an item">
        <ItemForm navigate={navigate} items={data.items} busy={busy} submit={form => void action(async () => {
          const amount = paise(form, 'initial')
          const created = await write<Instrument>('/instruments', 'POST', {
            ...itemPayload(form), asset_id:text(form,'asset_id')||null,
            initial_valuation: amount === null ? null : { observed_on: dateValue(form, 'observed_on'), amount_paise: amount },
          })
          setCategory('')
          setHistory(null)
          setSelected(created.id)
          setPreview(null)
          reload()
        })} />
      </TaskDialog>
      <button className="link" onClick={()=>navigate('mindmap')}>View mind map</button>
      <label>Filter inventory<select value={category} onChange={e => setCategory(e.target.value)}>
        <option value="">All categories</option>
        {Object.entries(categoryLabels).map(([value, title]) => <option key={value} value={value}>{title}</option>)}
      </select></label>
      <div className="data-block holdings">
        <table aria-label="My items">
          <thead><tr><th>Item</th><th>Current value</th></tr></thead>
          <tbody>{data.items.filter(row => !category || row.category === category).map(row =>
          <tr key={row.id}><td>
        <button type="button" aria-pressed={row.id === selected} onClick={() => {
          if (row.id === selected) return
          setHistory(null)
          setPreview(null)
          setSelected(row.id)
        }}>{row.label}</button>
          <small>{row.kind}{row.archived && ' · Archived'}</small></td>
          <td>{parents.has(row.id)&&<small>Part of {labels.get(parents.get(row.id)!)}</small>}{money(row.amount_paise)}<small>{row.observed_on}</small></td></tr>)}</tbody>
        </table>
      </div>
      {item && <section id="asset-detail" aria-label="Selected inventory item">
        {parent&&<button className="link" onClick={()=>openItem(parent.asset_id)}>← Back to {data.items.find(i=>i.id===parent.asset_id)?.label}</button>}
        <button className="link" onClick={()=>navigate('mindmap:'+item.id)}>Mind map › {mapPath(item.category,item.kind,parent&&labels.get(parent.asset_id))}</button>
        <h3>{item.label}</h3>
        {group&&<AssetPanel key={item.id} group={group} data={data} asset={item} open={openItem}
          navigate={navigate} busy={busy} error={error} save={(path,body)=>void action(async()=>{
            await write(path,'POST',body?.())
            reload()
          })}/>}
        {!item.archived && <TaskDialog key={item.id} closeOnSave error={error} title="Update value">
          <form onSubmit={e => {
            e.preventDefault()
            const form = new FormData(e.currentTarget)
            void action(async () => {
              await write(itemPath + '/valuations', 'POST', {
                observed_on: dateValue(form, 'observed_on'), amount_paise: paise(form, 'amount'),
              })
              setPreview(null)
              reload()
            })
          }}>
            <label>Valuation date<input name="observed_on" type="date" required defaultValue={isoToday()} /></label>
            <Amount name="amount" label="Valuation in INR (leave blank if unknown)" />
            <button disabled={busy}>Save dated valuation</button>
          </form>
        </TaskDialog>}
        {item.category==="investment" && !item.archived && ["Stock","REIT"].includes(item.kind) && <Pricing key={item.id} path={itemPath} csrf={session.csrf_token} revision={revision} reload={reload} expired={onSessionExpired}/>}
        {data?.payroll.some(r=>r.salary_id===item.id||r.instrument_id===item.id) && <article className="panel">
          <h4>Payslip history</h4>
          {data.payroll.filter(r=>r.salary_id===item.id||r.instrument_id===item.id).map((r,i)=>
            <p key={i}>{r.paid_on} · {r.label} · {money(r.amount_paise)}</p>)}
        </article>}
        <button onClick={()=>navigate('documents:'+item.id)}>View or attach documents</button>
        {item.category === 'liability' && !item.archived && <button onClick={()=>navigate('loans:'+item.id)}>Rate history &amp; EMI schedule</button>}
        {item.category === 'account' && <p>Spendable balance {money(item.amount_paise)}
          {item.observed_on && ' · ' + item.observed_on}
          {item.observed_on && Date.parse(isoToday()) - Date.parse(item.observed_on) > 90 * 86400000 && ' · Balance needs updating'}

        </p>}
        {item.category === 'liability' && <p>Outstanding {money(item.amount_paise)}
          {item.next_reset_on && ' · Next contractual reset ' + item.next_reset_on}</p>}
        {!item.archived && cashPresets(item).map(preset => {
          const matches = data.events.filter(row => row.instrument_id === item.id && (preset.choices ?? [preset.kind]).includes(row.kind) &&
            row.status !== 'cancelled' && row.remaining_paise !== 0)
          const schedules = data.commitments.filter(row => row.instrument_id === item.id &&
            row.kind === preset.kind && !row.closed_on)
          return <PlannedActivity error={error} key={item.id + ':' + preset.kind} item={item} preset={preset} busy={busy}
            events={matches} commitments={schedules} save={(form, key, recurring) => action(async () => {
              const payload = cashPayload(form)
              const starts = dateValue(form, 'starts_on')
              const due = recurring ? starts : payload.due_on
              if (matches.some(row => row.kind === payload.kind && row.due_on === due) || (recurring && schedules.some(row => row.starts_on === starts))) {
                throw new Error('A planned event already uses this date. Edit it from the list above.')
              }
              if (preset.card && !payload.gross_paise) throw new Error('Enter a positive planned payment.')
              if (recurring) await write('/commitments?prevent_duplicate=true', 'POST', {
                ...payload, instrument_id: item.id, starts_on: starts, frequency: text(form, 'frequency'),
              }, key)
              else await write(itemPath + '/events?prevent_duplicate=true', 'POST', payload, key)
              reload()
            })} />
        })}
        <TaskDialog key={item.id + ':' + item.revision} error={error} title="Edit item">
          <ItemForm parentId={parent?.asset_id} item={item} items={data.items} busy={busy} submit={form => void action(async () => {
            await write(itemPath, 'PATCH', { ...itemPayload(form), revision: item.revision, archived: item.archived })
            setPreview(null)
            reload()
          })} />
        </TaskDialog>
        <button type="button" disabled={busy} onClick={() => {
          if (item.archived || window.confirm('Archive this item and stop sharing it? Dated records will be kept.')) {
            void action(async () => {
              const { label, category, kind, notes, related_id, target_paise, target_date, revision } = item
              await write(itemPath, 'PATCH', { label, category, kind, notes, related_id, target_paise,
                target_date, revision, archived: !item.archived })
              setPreview(null)
              reload()
            })
          }
        }}>{item.archived ? 'Restore item' : 'Archive item'}</button>
        <div className="data-block" id="item-valuations"><h4>Dated valuations</h4>
          {!!history?.length && <table><thead><tr><th>Date</th><th>Value</th></tr></thead>
            <tbody>{history.map((value, index) => <tr key={index}><td>{value.observed_on}</td><td>{money(value.amount_paise)}</td></tr>)}</tbody>
          </table>}
        </div>
        {!item.archived && <TaskDialog closeOnSave error={error} title="Add cash activity">
          <EventForm key={item.id} busy={busy} submit={(form, key) => action(async () => {
            await write(itemPath + '/events', 'POST', cashPayload(form), key)
            reload()
          })} />
        </TaskDialog>}
        {!item.archived && <TaskDialog closeOnSave error={error} title="Add recurring commitment">
          <EventForm key={item.id} recurring busy={busy} submit={(form, key) => action(async () => {
            await write('/commitments', 'POST', {
              ...cashPayload(form), instrument_id: item.id, starts_on: dateValue(form, 'starts_on'), frequency: text(form, 'frequency'),
            }, key)
            reload()
          })} />
        </TaskDialog>}
        {familyId && !item.archived && <div>
          <button type="button" disabled={busy} onClick={() => void action(async () => {
            const disclosure = await request<Shared>(grantPath)
            setShareHistory(false)
            setPreview({ itemId: item.id, familyId, item: disclosure })
          })}>Preview sharing selected item</button>
          <button type="button" disabled={busy} onClick={() => {
            if (window.confirm('Stop sharing this item with the selected family?')) void action(async () => {
              await write(grantPath, 'DELETE')
              setPreview(null)
              reload()
            })
          }}>Stop sharing selected item</button>
        </div>}
        {preview && preview.itemId === item.id && preview.familyId === familyId &&
          <section aria-label="Sharing preview">
            <h4>Family disclosure preview</h4>
            <p>{preview.item.label} · {categoryLabels[preview.item.category]} · {money(preview.item.amount_paise)} · {preview.item.observed_on ?? 'No valuation date'}</p>
            <p>The family can view these fields and their updates. Previously saved copies cannot be recalled.</p>
            <label><input type="checkbox" checked={shareHistory}
              onChange={event => setShareHistory(event.target.checked)} /> Also share dated balance history</label>
            <p>With this option, family members can see recorded balance amounts and observation dates in the dashboard history. Cash activity stays private.</p>
            <button type="button" disabled={busy} onClick={() => void action(async () => {
              await write(grantPath + '?include_history=' + shareHistory, 'PUT', preview.item)
              setPreview(null)
              reload()
            })}>Confirm sharing</button>
            <button type="button" onClick={() => setPreview(null)}>Cancel sharing preview</button>
          </section>}
      </section>}
      <section aria-label="Family shared items">
        <h3>Shared items</h3>
        <label>Family for sharing<select value={familyId} onChange={e => {
          setShared(null)
          setPreview(null)
          setFamilyId(e.target.value)
        }}><option value="">Choose a family</option>
          {data.families.map(family => <option key={family.id} value={family.id}>{family.name}</option>)}
        </select></label>
        {shared && shared.familyId === familyId && (shared.items.length === 0 ? <p>No shared items yet.</p> :
          <ul>{shared.items.map((row, index) => <li key={index}>
            {row.label} · {categoryLabels[row.category]} · {money(row.amount_paise)}{row.observed_on && ' · ' + row.observed_on}
          </li>)}</ul>)}
      </section>
      </>}
    {page !== 'calendar' && summary && <div className="data-block"><h4>Balances and income</h4>
      <h3>Recorded balances as of {summary.as_of}</h3>
      <dl>
        <dt>Known assets</dt><dd>{money(summary.assets_paise)}</dd>
        <dt>Known liabilities</dt><dd>{money(summary.liabilities_paise)}</dd>
        <dt>Net worth from known values</dt><dd>{money(summary.net_worth_paise)}</dd>
      </dl>
      <h3>Recorded receipts through {summary.as_of}</h3>
      <dl>
        <dt>Cash received</dt><dd>{money(summary.cash_received_paise)}</dd>
        <dt>Earned income</dt><dd>{money(summary.earned_income_paise)}</dd>
        <dt>Passive income</dt><dd>{money(summary.passive_income_paise)}</dd>
        <dt>Refunds</dt><dd>{money(summary.refunds_paise)}</dd>
        <dt>Returned principal</dt><dd>{money(summary.returned_principal_paise)}</dd>
      </dl>
      {summary.unknown_payout_splits > 0 && <p>{summary.unknown_payout_splits} payouts have an unknown income split.</p>}
      {summary.goals.map(goal => <p key={goal.id}>{goal.label}: {money(goal.contributed_paise)} contributed toward {money(goal.target_paise)}{goal.target_date ? ' by ' + goal.target_date : ''}</p>)}
    </div>}
      <section aria-label="Dated cash calendar">
        <h3 id="calendar" tabIndex={-1}>Cash calendar</h3>
        <p>Recurring events are generated through the next 90 days. Entered events and payment history remain visible.</p>
        <section aria-label="Recurring commitments">
          <h4>Recurring commitments</h4>
          {data.commitments.length === 0 && <p>No recurring commitments.</p>}
          <ul>{data.commitments.map(commitment => <li key={commitment.id}>
            {commitment.label} · {commitment.frequency} · starts {commitment.starts_on}
            {commitment.closed_on ? ' · Closed ' + commitment.closed_on :
              <button type="button" disabled={busy} onClick={() => {
                if (window.confirm('Close this commitment and cancel unpaid future occurrences?')) {
                  void action(async () => {
                    await write('/commitments/' + commitment.id + '/close', 'POST')
                    reload()
                  })
                }
              }}>Close {commitment.label}</button>}
          </li>)}</ul>
        </section>
        <section aria-label="In-app reminders">
          <h4>Reminders</h4>
          <p>Due within seven days or overdue.</p>
          {data.reminders.length === 0 && <p>No active reminders.</p>}
          <ul>{data.reminders.map(reminder => <li key={reminder.id}>
            {reminder.label} · {reminder.due_on} · {money(reminder.remaining_paise)}{reminder.overdue && ' · Overdue'}
            <button type="button" disabled={busy} onClick={() => void action(async () => {
              await write('/reminders/' + reminder.id + '/dismiss', 'POST')
              reload()
            })}>Dismiss reminder for {reminder.label}</button>
          </li>)}</ul>
        </section>
        {page === 'calendar' && data.events.length > 0 && <div className="find-events">
          <label>Search calendar<input type="search" placeholder="Name, type or date" value={search} onChange={e=>setSearch(e.target.value)}/></label>
          <label>Payment status<select value={filter} onChange={e=>setFilter(e.target.value)}>
            <option value="all">All events</option><option value="open">Still due</option>
            <option value="overdue">Overdue</option><option value="settled">Paid or received</option>
          </select></label>
        </div>}
        <label><input type="checkbox" checked={showCancelled} onChange={e => setShowCancelled(e.target.checked)} /> Show cancelled events</label>
        {data.events.length === 0 && <p>No cash events yet.</p>}
        {data.events.length > 0 && !visibleEvents.length && <p role="status">No matching events. Try a different payment status or search.</p>}
        {visibleEvents.map(event => <TaskDialog key={event.id} id={'cash-event-' + event.id} error={error} title={<>{event.due_on ?? 'Date unknown'} · {event.label} · {money(event.net_paise)} · {event.overdue ? 'Overdue' : event.status.replaceAll('_', ' ')}</>}>
          <p>{eventKinds[event.kind]} · Gross {money(event.gross_paise)} · Credit {money(event.credit_paise)} · Recorded {money(event.settled_paise)} · Remaining {money(event.remaining_paise)}</p>
          <ul>{event.settlements.map(payment => <li key={payment.id}>
            {payment.settled_on} · {money(payment.amount_paise)}
            {payment.interest_paise !== null && ' · Income ' + money(payment.interest_paise) + ' · Principal ' + money(payment.principal_paise)}
          </li>)}</ul>
          {event.status !== 'cancelled' && <TaskDialog closeOnSave error={error} title="Edit event"><EventForm key={event.revision} event={event} busy={busy}
            submit={form => void action(async () => {
              await write('/inventory/events/' + event.id, 'PATCH', { ...cashPayload(form), revision: event.revision })
              reload()
            })} /></TaskDialog>}
          {event.remaining_paise !== 0 && <SettlementForm event={event} busy={busy} submit={(form, key) => action(async () => {
            await write('/inventory/events/' + event.id + '/settlements', 'POST', {
              revision: event.revision, settled_on: dateValue(form, 'settled_on'), amount_paise: paise(form, 'actual'),
              interest_paise: paise(form, 'interest'), principal_paise: paise(form, 'principal'),
            }, key)
            reload()
          })} />}
          {event.remaining_paise !== 0 && <button type="button" disabled={busy} onClick={() => {
            if (window.confirm('Cancel this occurrence? Recorded payments will stay in history.')) {
              void action(async () => {
                await write('/occurrences/' + event.id + '/cancel', 'POST')
                reload()
              })
            }
          }}>Cancel occurrence</button>}
          {event.direction === 'out' && event.status !== 'cancelled' && <BillAllocation
            key={event.revision}
            event={event}
            allocation={data.allocations.find(allocation => allocation.bill_id === event.id)}
            sources={data.events.filter(source => fundingIncomeKinds.has(source.kind))}
            busy={busy}
            submit={form => void action(async () => {
              const assignments = form.getAll('income_id').map((value, index) => ({
                income_id: String(value),
                requested_paise: moneyValue(String(form.getAll('requested')[index])),
              }))
              await write('/occurrences/' + event.id + '/allocations', 'PUT', {
                revision: event.revision, priority: Number(text(form, 'priority')), assignments,
              })
              reload()
            })}
          />}
        </TaskDialog>)}
      </section>
      <TaskDialog error={error} title="Preview funding for a bill">
        <form onSubmit={e => {
          e.preventDefault()
          const form = new FormData(e.currentTarget)
          setFunding(null)
          void action(async () => setFunding(await write<Funding>('/inventory/funding-preview', 'POST', {
            bill_id: text(form, 'bill'), settlement_id: text(form, 'receipt'),
          })))
        }}>
          <label>Bill<select name="bill" required><option value="">Choose a bill</option>
            {data.events.filter(e => e.direction === 'out' && e.due_on && e.remaining_paise !== null && e.remaining_paise > 0)
              .map(e => <option key={e.id} value={e.id}>{e.label} · {e.due_on}</option>)}
          </select></label>
          <label>Recorded receipt<select name="receipt" required><option value="">Choose a receipt</option>
            {data.events.filter(e => e.direction === 'in').flatMap(e => e.settlements.map(s =>
              <option key={s.id} value={s.id}>{e.label} · {s.settled_on} · {money(s.amount_paise)}</option>))}
          </select></label>
          <button disabled={busy}>Calculate funding preview</button>
        </form>
        {funding && <p role="status">Bill remaining {money(funding.remaining_paise)} · Covered {money(funding.covered_paise)} · Gap {money(funding.gap_paise)}</p>}
      </TaskDialog>
    </>}
  </section>
}

function BillAllocation({ event, allocation, sources, busy, submit }: {
  event: CashEvent; allocation?: Allocation; sources: CashEvent[]; busy: boolean; submit: (form: FormData) => void
}) {
  return <section aria-label="Bill funding">
    <p>Assigned coverage {money(allocation?.covered_paise ?? 0)} · Unassigned {money(allocation ? allocation.gap_paise : event.remaining_paise)}</p>
    {event.remaining_paise !== 0 && <AllocationForm allocation={allocation} sources={sources}
      priority={event.allocation_priority} busy={busy} submit={submit} showMoney={money} />}
  </section>
}

function cashPayload(form: FormData) {
  return { label: text(form, 'label'), kind: text(form, 'kind'), due_on: dateValue(form, 'due_on'),
    gross_paise: paise(form, 'gross'), credit_paise: paise(form, 'credit') ?? 0,
    certainty: text(form, 'certainty') || 'estimated', expected_interest_paise: paise(form, 'expected_interest') }
}

const inflows = new Set<EventKind>(['earned_income','passive_income','refund','other_receipt','transfer_in','loan_proceeds','asset_sale','fd_maturity','chit_payout'])
type Write = <T>(path: string, method: string, body: object, key?: string) => Promise<T>

function RecordEntry({ data, busy, action, write, reload, navigate, initial }: {
  data: InventoryData; busy: boolean; action: (operation: () => Promise<void>) => Promise<boolean>
  write: Write; reload: () => void; navigate: (page: string) => void; initial: string
}) {
  const shopping = initial === 'shopping'
  const [mode, setMode] = useState(shopping ? 'actual' : initial)
  const [direction, setDirection] = useState(shopping ? 'out' : 'in')
  const [kind, setKind] = useState<EventKind>(shopping ? 'bill' : 'earned_income')
  const [amount, setAmount] = useState('')
  const [date, setDate] = useState(isoToday)
  const [label, setLabel] = useState('')
  const [category, setCategory] = useState<Category>(shopping ? 'bill' : 'account')
  const [entryType,setEntryType]=useState(shopping?'Shopping':'')
  const [entryParent,setEntryParent]=useState('')
  const [itemId, setItemId] = useState(!shopping && data.items.some(item => !item.archived) ? 'choose' : '')
  const [created, setCreated] = useState<Instrument>()
  const [matchId, setMatchId] = useState('')
  const [frequency, setFrequency] = useState('once')
  const [saved, setSaved] = useState('')
  const [key, setKey] = useState(() => crypto.randomUUID())
  const balance = mode === 'balance'
  const planned = mode === 'plan'
  const recurring = planned && frequency !== 'once'
  const items = data.items.filter(item => !item.archived)
  if (created && !data.items.some(item => item.id === created.id)) items.push(created)
  const item = items.find(row => row.id === itemId)
  const parentId=item?data.summary.components.find(g=>g.part_ids.includes(item.id))?.asset_id:entryParent
  const mapParent=items.find(i=>i.id===parentId)
  const branch=mapPath(item?.category??category,item?.kind??(entryType||categories[category][0]),mapParent?.label)
  const options = data.events.filter(row => row.instrument_id === itemId && row.direction === direction &&
    !['settled','cancelled'].includes(row.status))
  const match = mode === 'actual' ? options.find(row => row.id === matchId) : undefined
  const eventKind = match?.kind ?? kind
  const payout = ['fd_maturity','chit_payout'].includes(eventKind)
  const types = (Object.keys(eventKinds) as EventKind[]).filter(value => inflows.has(value) === (direction === 'in'))
  let value: number | null = null
  let invalid = ''
  try { value = moneyValue(amount) } catch (error) { invalid = (error as Error).message }

  async function save(form: FormData) {
    if (invalid || value === null || (!balance && !value)) throw new Error(invalid || 'Enter a positive amount.')
    if (itemId === 'choose') throw new Error('Choose a record or create a new one under Link to.')
    if (matchId && !match) throw new Error('This event changed. Choose another event or a new entry.')
    if (match && match.remaining_paise !== null && value > match.remaining_paise) throw new Error('Amount exceeds the remaining payment.')
    const interest = paise(form, 'interest')
    if (interest !== null && interest > value) throw new Error('Income cannot exceed the total received.')
    const name = item?.label ?? text(form, 'newName')
    if (!name || (itemId && !item)) throw new Error('Choose an active record or enter a new name.')
    let target = item
    if (!target) {
      target = await write<Instrument>('/instruments', 'POST', { label: name, category, kind: text(form,'type'), asset_id:text(form,'asset_id')||null })
      setCreated(target)
      setItemId(target.id)
      reload()
    }
    const path = '/instruments/' + target.id
    if (balance) {
      await write(path + '/valuations', 'POST', { observed_on: date, amount_paise: value })
    } else if (match) {
      await write('/inventory/events/' + match.id + '/settlements', 'POST', {
        revision: match.revision, settled_on: date, amount_paise: value,
        interest_paise: interest, principal_paise: interest === null ? null : value - interest,
      }, key)
    } else {
      const event = { kind, label: label.trim() || name, gross_paise: value,
        certainty: planned ? text(form,'certainty') : 'confirmed' }
      if (recurring) {
        await write('/commitments', 'POST', { ...event, instrument_id: target.id, starts_on: date, frequency }, key)
      } else {
        await write(path + '/events' + (planned ? '' : '?record_now=true'), 'POST',
          { ...event, due_on: date, expected_interest_paise: interest }, key)
      }
    }
    setSaved([balance ? 'Balance saved' : planned ? 'Scheduled' : direction === 'in' ? 'Received' : 'Paid',
      money(value), name, balance ? '' : match?.label ?? label.trim(), date].filter(Boolean).join(' · '))
    setCreated(undefined)
    setKey(crypto.randomUUID())
    setAmount('')
    setMatchId('')
    setLabel('')
    reload()
  }

  return <form className="entry" aria-label="Record entry" onSubmit={e => {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    void action(() => save(form))
  }} onChange={() => setSaved('')}>
    <fieldset disabled={busy}>
      <legend>What are you recording?</legend>
      {itemId!=='choose'&&<p className="map-path">Map category · {branch}</p>}
      <div className="actions">
        {Object.entries({actual:'Received or paid', plan:'Event / forecast', balance:'Balance'}).map(([id,title]) =>
          <button type="button" key={id} aria-pressed={mode === id} onClick={() => {
            setMode(id); setMatchId(''); setSaved(''); setDate(isoToday())
          }}>{title}</button>)}
      </div>
      <div className="fields">
        {!balance && <label>Direction<select value={direction} onChange={e => {
          setDirection(e.target.value); setKind(e.target.value === 'in' ? 'earned_income' : 'bill'); setMatchId('')
        }}><option value="in">Credit · Money in</option><option value="out">Debit · Money out</option></select></label>}
        <label>{planned ? 'Expected amount' : balance ? 'Balance' : 'Amount'} in INR
          <input inputMode="decimal" placeholder="0.00" required value={amount} onChange={e => setAmount(e.target.value)}/>
        </label>
        <label>{planned ? 'First due date' : balance ? 'As of' : 'Transaction date'}
          <input required type="date" min={planned ? isoToday() : undefined} max={planned ? undefined : isoToday()}
            value={date} onChange={e => setDate(e.target.value)}/></label>
        <label>Link to<select value={itemId} onChange={e => { setItemId(e.target.value); setMatchId(''); setEntryType(''); setEntryParent('') }}>
          <option value="choose" disabled>Choose a record</option>
          <option value="">＋ Create a private record</option>
          {items.map(row => <option key={row.id} value={row.id}>{row.label} · {row.kind}</option>)}
        </select></label>
        {!itemId && <>
          <label>Record name<input name="newName" required maxLength={80} placeholder="e.g. Savings account"/></label>
          <label>Category<select value={category} onChange={e => {
            const next = e.target.value as Category
            setCategory(next);setEntryType('');setEntryParent('')
            if (['bill','liability','insurance'].includes(next)) {
              setDirection('out'); setKind(next === 'liability' ? 'debt_payment' : 'bill')
            } else if (next === 'income') { setDirection('in'); setKind('earned_income') }
          }}>
            {Object.entries(categoryLabels).map(([id,title]) => <option value={id} key={id}>{title}</option>)}
          </select></label>
          {['income','liability','bill','insurance','goal'].includes(category)&&items.some(i=>['asset','investment'].includes(i.category))&&
            <label>Linked asset (optional)<select name="asset_id" value={entryParent} onChange={e=>setEntryParent(e.target.value)}><option value="">No asset</option>
              {items.filter(i=>['asset','investment'].includes(i.category)).map(i=><option key={i.id} value={i.id}>{i.label} · {i.kind}</option>)}
            </select></label>}
          <label>Record type<select key={category} name="type" defaultValue={shopping && category === 'bill' ? 'Shopping' : undefined} onChange={e=>{
            setEntryType(e.target.value)
            if(category==='income')setKind(['Rent','Dividend','Interest','Pension','Annuity'].includes(e.target.value)?'passive_income':'earned_income')
            if (category === 'liability' && products.includes(e.target.value)) {
              const form = new FormData(e.currentTarget.form!)
              navigate('loans::'+e.target.value+':'+encodeURIComponent(text(form,'newName')) +':'+(value ?? '')+':'+text(form,'asset_id'))
            }
          }}>{category === 'insurance' ? insuranceOptions() : categories[category].map(type => <option key={type}>{type}</option>)}</select></label>
        </>}
        {mode === 'actual' && (options.length > 0 || matchId) && <label>Apply to<select value={matchId} onChange={e => {
          setMatchId(e.target.value)
          const row = options.find(event => event.id === e.target.value)
          if (row && !amount) setAmount(amountInput(row.remaining_paise))
        }}>
          <option value="">New transaction</option>
          {options.map(row => <option value={row.id} key={row.id}>{row.label} · {row.due_on} · {money(row.remaining_paise)} remaining</option>)}
        </select></label>}
        {!balance && !match && <>
          <label>Activity<select value={kind} onChange={e => setKind(e.target.value as EventKind)}>
            {types.map(id => <option key={id} value={id}>{eventKinds[id]}</option>)}</select></label>
          <label>Description (optional)<input maxLength={80} placeholder="Defaults to record name" value={label} onChange={e => setLabel(e.target.value)}/></label>
        </>}
        {planned && <>
          <label>Repeat<select value={frequency} onChange={e => setFrequency(e.target.value)}>
            <option value="once">Once</option><option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option><option value="yearly">Yearly</option>
          </select></label>
          <label>Certainty<select name="certainty"><option value="estimated">Estimated</option><option value="confirmed">Confirmed</option></select></label>
        </>}
        {!balance && payout && !recurring && <Amount key={key} name="interest" label="Income within payout in INR (optional)"/>}
      </div>
      {invalid && <p role="alert">{invalid}</p>}
      {balance && !['account','investment','asset','liability'].includes(item?.category ?? category) &&
        <p>This category’s balance does not count toward net worth.</p>}
      {created && <p>Record created separately · {created.label}. Check the selected record before retrying.</p>}
      <div className="preview">
        <strong>{value !== null && money(value)} {balance ? 'Balance' : direction === 'in' ? 'money in' : 'money out'} · {item?.label ?? (itemId ? 'Choose a record' : 'New record')}</strong>
        <p>{balance ? 'Updates the dated value without recording a payment.' : planned ? 'Added to the calendar and forecast. No payment is recorded.' :
          match ? 'Applies to ' + match.label + '. Remaining before payment: ' + money(match.remaining_paise) :
          'Records a completed transaction. Account balance snapshots stay unchanged.'}</p>
      </div>
      <div className="actions">
        <button disabled={!!invalid}>{busy ? 'Saving…' : balance ? 'Save balance' : planned ? 'Schedule event' : match ? 'Apply payment' : 'Save transaction'}</button>
        <button className="link" type="button" onClick={() => navigate('dashboard')}>Back to Home</button>
      </div>
      {saved && <div className="preview"><p role="status">{saved}</p>
        <div className="actions">{[['mindmap:'+itemId,'See mind map'],['inventory','View records'],['calendar','Open calendar'],['forecast','See forecast'],['reports','View report']].map(([page,title])=>
          <button type="button" className="link" key={page} onClick={()=>navigate(page)}>{title}</button>)}</div></div>}
    </fieldset>
  </form>
}

function AssetPanel({asset,group,data,open,navigate,save,busy,error}:{
  asset:Instrument;group:AssetGroup;data:InventoryData;open:(id:string)=>void;navigate:(page:string)=>void
  save:(path:string,body?:()=>object)=>void;busy:boolean;error:string
}){
  const ids=new Set(group.part_ids)
  const parts=data.items.filter(i=>ids.has(i.id))
  const taken=new Set(data.summary.components.flatMap(g=>g.part_ids))
  const available=data.items.filter(i=>!i.archived&&!taken.has(i.id)&&['insurance','liability','bill','income','goal'].includes(i.category))
  const path='/assets/'+asset.id
  const vehicle=asset.kind==='Vehicle'
  const loan=vehicle?'Car loan':asset.kind==='Property'?'Home loan':'Personal loan'
  const payments=data.events.filter(e=>(ids.has(e.instrument_id)||e.instrument_id===asset.id)&&e.remaining_paise!==0)
    .sort((a,b)=>(a.due_on??'9999').localeCompare(b.due_on??'9999'))
  const schedules=data.commitments.filter(c=>!c.closed_on&&(ids.has(c.instrument_id)||c.instrument_id===asset.id))
  return <article className="panel asset-panel" aria-label="Asset overview">
    <h4>Value, debt &amp; linked plans</h4>
    <div className="flow-strip">
      <div>Current value<strong>{money(asset.amount_paise)}</strong></div>
      <div>Linked debt<strong>{money(group.debt_paise)}</strong></div>
      <div>Your equity<strong>{money(group.equity_paise)}</strong></div>
    </div>
    <p>Equity uses recorded balances. Insurance and upkeep affect your cash plan. Sharing this asset keeps its linked records private unless shared separately.</p>
    <div className="asset-actions">
      <button onClick={()=>navigate('loans::'+loan+':'+encodeURIComponent(asset.label.slice(0,75)+' loan')+'::'+asset.id)}>Add linked loan</button>
      <TaskDialog closeOnSave error={error} title="Plan insurance or upkeep">
        <form onSubmit={e=>{
          e.preventDefault()
          const f=new FormData(e.currentTarget)
          save(path+'/expenses',()=>({label:text(f,'label'),kind:text(f,'kind'),amount_paise:paise(f,'amount'),
            starts_on:text(f,'date'),frequency:text(f,'frequency'),estimated:text(f,'certainty')==='estimate'}))
        }}>
          <p>For {asset.label} · creates a linked record and calendar entry.</p>
          <label>Cost type<select name="kind" defaultValue={vehicle?'Vehicle insurance':asset.kind==='Property'?'Home insurance':'Maintenance'}>
            {insuranceOptions()}
            {['Maintenance','Planned work','Other cost'].map(k=><option key={k}>{k}</option>)}
          </select></label>
          <label>Cost name<input name="label" required maxLength={80} placeholder={vehicle?'Annual service':'Painting'}/></label>
          <Amount name="amount" label="Amount per payment in INR" required/>
          <label>First payment date<input type="date" required name="date" min={data.summary.as_of}/></label>
          <label>Repeat<select name="frequency"><option value="once">Once</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="yearly">Yearly</option></select></label>
          <label>Amount status<select name="certainty"><option value="estimate">Estimated</option><option value="confirmed">Confirmed</option></select></label>
          <button disabled={busy}>Save linked cost</button>
        </form>
      </TaskDialog>
      <TaskDialog closeOnSave error={error} title="Link existing record">
        {available.length?<form onSubmit={e=>{
          e.preventDefault()
          save(path+'/parts/'+text(new FormData(e.currentTarget),'part'))
        }}>
          <label>Record to link<select name="part" required>{available.map(i=><option key={i.id} value={i.id}>{i.label} · {i.kind}</option>)}</select></label>
          <button disabled={busy}>Link to {asset.label}</button>
        </form>:<p>No unlinked loans, policies, bills, income or goals available.</p>}
      </TaskDialog>
    </div>
    {parts.map(p=>{
      const next=payments.find(e=>e.instrument_id===p.id)
      return <div key={p.id} className="plan-row">
        <div><button className="link" onClick={()=>open(p.id)}>{p.label}</button>
          <small>{p.kind}{p.category==='liability'?' · Outstanding '+money(p.amount_paise):''}</small>
          {schedules.filter(c=>c.instrument_id===p.id).map(c=><small key={c.id}>{c.frequency} from {c.starts_on}</small>)}
          {next&&<small>{next.direction==='in'?'Expected':'Due'} {next.due_on??'date pending'} · {money(next.remaining_paise)} · {next.certainty}</small>}
        </div>
        <button className="link" disabled={busy} onClick={()=>{
          if(window.confirm('Unlink '+p.label+'? Its record and payments will remain.'))save(path+'/parts/'+p.id+'?remove=true')
        }}>Unlink</button>
      </div>
    })}
    {payments.length>0&&<TaskDialog title="View payment timeline">
      {payments.map(e=><div key={e.id} className="plan-row"><div>{e.label}<small>{e.due_on??'Undated'} · {e.certainty}</small></div>
        <strong>{e.direction==='in'?'+':'−'}{money(e.remaining_paise)}</strong></div>)}
      <button onClick={()=>navigate('calendar')}>Manage in calendar</button>
    </TaskDialog>}
  </article>
}
