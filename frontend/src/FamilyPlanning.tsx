import React, { useEffect, useRef, useState } from 'react'
import { request, SessionError, type Session } from './api'

type Kind = 'asset' | 'account' | 'liability' | 'bill' | 'goal'
type Member = { account_id: string; username: string }
type Interest = { account_id: string; username: string | null; share_bps: number; can_edit: boolean }
type Contribution = {
  id: string; account_id: string; username: string | null; pledged_on: string; received_on: string | null
  amount_paise: number; status: 'pledged' | 'received' | 'withdrawn'
}
type RecordView = {
  id: string; kind: Kind; label: string; revision: number; amount_paise: number | null; observed_on: string | null
  due_on: string | null; joint_record_id: string | null; payer_id: string | null; payer: string | null; paid_paise: number
  ownership: Interest[]; linked_count: number; my_links: string[]
  received_paise?: number; eligible_pledged_paise?: number; received_gap_paise?: number; projected_gap_paise?: number
  contributions?: Contribution[]
}
type Plan = {
  members: Member[]; records: RecordView[]
  joint_totals: { assets_paise: number; liabilities_paise: number; net_worth_paise: number; missing_count: number }
}
type Item = { id: string; label: string; category: string; archived: boolean }
type History = { id: number; actor: string; changed_at: number; action: string; details: Record<string, unknown> }

const kinds: Record<Kind, string> = { asset: 'Asset', account: 'Account', liability: 'Liability', bill: 'Bill', goal: 'Goal' }
const joint = (kind: string) => ['asset', 'account', 'liability'].includes(kind)
const format = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })
const money = (value: number | null | undefined) => value == null ? 'Unknown' : format.format(value / 100)
const text = (form: FormData, field: string) => String(form.get(field) ?? '').trim()
const today = () => new Date().toISOString().slice(0, 10)
function paise(value: string) {
  if (!value) return null
  if (!/^\d{1,14}(\.\d{1,2})?$/.test(value)) throw new Error('Enter an INR amount with up to two decimal places.')
  const [whole, fraction = ''] = value.split('.')
  const amount = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'))
  if (amount > 1_000_000_000_000_000n) throw new Error('Amount is too large.')
  return Number(amount)
}

type Write = (path: string, method: string, payload?: () => object) => Promise<void>

export function FamilyPlanning({ familyId, isAdmin, session, onSessionExpired }: {
  familyId: string; isAdmin: boolean; session: Session; onSessionExpired: () => void
}) {
  const [data, setData] = useState<{ plan: Plan; items: Item[] }>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const pending = useRef<AbortController | null>(null)
  const path = '/families/' + familyId + '/planning'

  function failure(reason: unknown) {
    if (reason instanceof SessionError) onSessionExpired()
    else setError(reason instanceof Error ? reason.message : 'Family planning request failed')
  }
  async function load(signal: AbortSignal) {
    const [plan, items] = await Promise.all([
      request<Plan>(path, { signal }), request<Item[]>('/instruments', { signal }),
    ])
    if (!signal.aborted) setData({ plan, items })
  }
  useEffect(() => {
    const controller = new AbortController()
    void load(controller.signal).catch(reason => { if (!controller.signal.aborted) failure(reason) })
    return () => { controller.abort(); pending.current?.abort() }
  }, [familyId])

  const write: Write = async (subpath, method, buildPayload) => {
    if (pending.current) return
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    try {
      await request(path + subpath, { method, signal: controller.signal,
        headers: { 'X-CSRF-Token': session.csrf_token, 'Content-Type': 'application/json' },
        body: buildPayload && JSON.stringify(buildPayload()),
      })
      await load(controller.signal)
    } catch (reason) {
      if (!controller.signal.aborted) {
        if (reason instanceof Error && 'status' in reason && reason.status === 404) setData(undefined)
        failure(reason)
      }
    } finally {
      pending.current = null
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return <section aria-label="Family planning" className="inventory family-planning">
    <h4>Family planning</h4>
    {error && <p role="alert">{error}</p>}
    {!data && !error && <p role="status">Loading shared plan…</p>}
    {data && <>
      <dl><dt>Known joint assets</dt><dd>{money(data.plan.joint_totals.assets_paise)}</dd>
        <dt>Known joint liabilities</dt><dd>{money(data.plan.joint_totals.liabilities_paise)}</dd>
        <dt>Known joint net worth</dt><dd>{money(data.plan.joint_totals.net_worth_paise)}</dd></dl>
      {data.plan.joint_totals.missing_count > 0 && <p>{data.plan.joint_totals.missing_count} joint balances are unknown.</p>}
      {isAdmin && <details><summary>Add a shared record</summary>
        <RecordForm records={data.plan.records} members={data.plan.members} busy={busy} write={write} />
      </details>}
      {!data.plan.records.length && <p>No shared records yet.</p>}
      {data.plan.records.map(record => <RecordPanel key={record.id}
        record={record} records={data.plan.records} planPath={path} members={data.plan.members} items={data.items}
        session={session} isAdmin={isAdmin} busy={busy} write={write} onFailure={failure} />)}
    </>}
  </section>
}

function RecordForm({ records, members, busy, write, record }: {
  records: RecordView[]; members: Member[]; busy: boolean; write: Write; record?: RecordView
}) {
  const [kind, setKind] = useState<Kind>(record?.kind ?? 'bill')
  return <form aria-label={record ? 'Edit shared record' : 'New shared record'} onSubmit={event => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void write(record ? '/records/' + record.id : '/records', record ? 'PATCH' : 'POST', () => ({
      kind, label: text(form, 'label'), amount_paise: paise(text(form, 'amount')),
      observed_on: text(form, 'observed_on') || null, due_on: text(form, 'due_on') || null,
      joint_record_id: text(form, 'joint_record_id') || null, payer_id: text(form, 'payer_id') || null, ...(record ? { revision: record.revision } : {}),
    }))
  }}>
    {!record && <label>Record type<select value={kind} onChange={event => setKind(event.target.value as Kind)}>
      {Object.entries(kinds).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </select></label>}
    <label>Shared label<input name="label" defaultValue={record?.label} required maxLength={80} /></label>
    <label>Amount in INR<input name="amount" inputMode="decimal" required={!joint(kind)}
      defaultValue={record?.amount_paise == null ? '' : (record.amount_paise / 100).toFixed(2)} /></label>
    {joint(kind) ? <label>Balance observed on<input name="observed_on" type="date" max={today()} defaultValue={record?.observed_on ?? ''} /></label>
      : <label>Due or target date<input name="due_on" type="date" required defaultValue={record?.due_on ?? ''} /></label>}
    {kind === 'bill' && <label>Assigned payer<select name="payer_id" defaultValue={record?.payer_id ?? ''}>
      <option value="">Unassigned</option>{members.map(row => <option key={row.account_id} value={row.account_id}>{row.username}</option>)}
    </select></label>}
    {kind === 'bill' && <label>Related joint record<select name="joint_record_id" defaultValue={record?.joint_record_id ?? ''}>
      <option value="">None</option>{records.filter(row => joint(row.kind)).map(row =>
        <option key={row.id} value={row.id}>{row.label}</option>)}
    </select></label>}
    <button disabled={busy}>{record ? 'Save shared changes' : 'Create shared record'}</button>
  </form>
}

function RecordPanel({ record, records, planPath, members, items, session, isAdmin, busy, write, onFailure }: {
  record: RecordView; records: RecordView[]; planPath: string; members: Member[]; items: Item[]; session: Session
  isAdmin: boolean; busy: boolean; write: Write; onFailure: (reason: unknown) => void
}) {
  const [history, setHistory] = useState<History[] | null>(null)
  const path = '/records/' + record.id
  const mayEdit = isAdmin || record.ownership.some(row => row.account_id === session.id && row.can_edit)
  const mayReceive = isAdmin || record.payer_id === session.id
  const options = items.filter(item => !item.archived && item.category === record.kind)
  const pledgeKey = useRef(crypto.randomUUID())
  const lastPledge = useRef('')
  const [preview, setPreview] = useState('')
  return <details>
    <summary>{record.label} · {kinds[record.kind]} · {money(record.amount_paise)}</summary>
    {joint(record.kind) ? <>
      <p>{record.observed_on ? 'Balance observed ' + record.observed_on : 'No dated balance'} · {record.linked_count} confirmed links</p>
      <ul>{record.ownership.map(row => <li key={row.account_id}>{row.username ?? 'Former member'} · {row.share_bps / 100}% ownership
        {row.can_edit && ' · Can edit'}</li>)}</ul>
      {isAdmin && <form aria-label="Set joint ownership" onSubmit={event => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        void write(path + '/ownership/' + text(form, 'member'), 'PUT', () => ({
          share_bps: Math.round(Number(text(form, 'percentage')) * 100), can_edit: form.has('can_edit'),
        }))
      }}>
        <label>Owner<select name="member" required><option value="">Select member</option>
          {members.map(row => <option key={row.account_id} value={row.account_id}>{row.username}</option>)}
          {record.ownership.filter(row => !row.username && row.share_bps > 0).map((row, index) =>
            <option key={row.account_id} value={row.account_id}>Former member {index + 1} ({row.share_bps / 100}%)</option>)}
        </select></label>
        <label>Ownership percentage<input name="percentage" type="number" min="0" max="100" step="0.01" required /></label>
        <label><input type="checkbox" name="can_edit" /> Allow shared edits</label>
        <button disabled={busy}>Save ownership</button>
      </form>}
      {options.length > 0 && <form aria-label="Confirm link to joint record" onSubmit={event => {
        event.preventDefault()
        const id = text(new FormData(event.currentTarget), 'item')
        if (record.my_links.includes(id)) void write(path + '/link/' + id, 'DELETE')
        else void write(path + '/link', 'PUT', () => ({ instrument_id: id }))
      }}>
        <label>Your matching item<select name="item" required><option value="">Select your item</option>
          {options.map(item => <option key={item.id} value={item.id}>{item.label}
            {record.my_links.includes(item.id) ? ' (linked)' : ''}</option>)}</select></label>
        <p>Confirm only if both records describe the same item. The private balance and activity stay with your account.</p>
        <button disabled={busy}>Link or unlink selected item</button>
      </form>}
    </> : <>
      <p>{record.kind === 'bill' ? 'Due ' : 'Target date '}{record.due_on}
        {record.kind === 'bill' && ' · Payer ' + (record.payer ?? 'unassigned')}
        {record.joint_record_id && ' · ' + records.find(row => row.id === record.joint_record_id)?.label}</p>
      <dl><dt>Received</dt><dd>{money(record.received_paise)}</dd>
        <dt>Eligible pledges</dt><dd>{money(record.eligible_pledged_paise)}</dd>
        <dt>Gap on received funds</dt><dd>{money(record.received_gap_paise)}</dd>
        <dt>Projected gap</dt><dd>{money(record.projected_gap_paise)}</dd>
        {record.kind === 'bill' && <><dt>Payments recorded</dt><dd>{money(record.paid_paise)}</dd></>}</dl>
      <form aria-label="Pledge a contribution" onChange={event => {
        const draft = new FormData(event.currentTarget)
        try {
          const amount = paise(text(draft, 'amount'))
          const date = text(draft, 'promised')
          setPreview(amount && date ? session.username + ' promises ' + money(amount) + ' by ' + date : '')
        } catch { setPreview('') }
      }} onSubmit={event => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        const signature = JSON.stringify([text(form, 'amount'), text(form, 'promised')])
        if (lastPledge.current !== signature) {
          lastPledge.current = signature
          pledgeKey.current = crypto.randomUUID()
        }
        void write(path + '/contributions/' + pledgeKey.current, 'PUT', () => ({
          amount_paise: paise(text(form, 'amount')), pledged_on: text(form, 'promised'),
        }))
      }}>
        <label>Contribution in INR<input name="amount" inputMode="decimal" required /></label>
        <label>Expected contribution date<input name="promised" type="date" required min={today()} defaultValue={today()} /></label>
        <aside className="preview" aria-live="polite"><strong>What your family will see</strong>
          <p>{preview || 'Enter an amount and date to preview your promise.'}</p>
          Your bank details stay private. Saving a pledge does not transfer money.
        </aside>
        <button disabled={busy}>Save pledge</button>
      </form>
      <ul>{record.contributions?.map(row => {
        const contribution = path + '/contributions/' + row.account_id + '/' + row.id
        return <li key={row.account_id + row.id}>{row.username ?? 'Former member'} · {money(row.amount_paise)}
          {' · '}{row.status} · {row.received_on ?? row.pledged_on}
          {row.status === 'pledged' && mayReceive && <button disabled={busy}
            onClick={() => void write(contribution + '/receive', 'POST')}>Mark received</button>}
          {row.status === 'pledged' && row.account_id === session.id && <button disabled={busy}
            onClick={() => void write(contribution + '/withdraw', 'POST')}>Withdraw pledge</button>}
        </li>
      })}</ul>
      {record.kind === 'bill' && mayReceive && record.paid_paise < (record.amount_paise ?? 0) &&
        <form aria-label="Record a shared bill payment" onSubmit={event => {
          event.preventDefault()
          const form = new FormData(event.currentTarget)
          void write(path + '/payments', 'POST', () => ({
            revision: record.revision, amount_paise: paise(text(form, 'payment')),
          }))
        }}>
          <label>Paid amount in INR<input name="payment" inputMode="decimal" required /></label>
          <button disabled={busy}>Record shared payment</button>
        </form>}
    </>}
    {mayEdit && <details><summary>Edit shared record</summary>
      <RecordForm key={record.revision} records={records} members={members} busy={busy} record={record} write={write} />
    </details>}
    <details onToggle={event => {
      if (!event.currentTarget.open) return
      setHistory(null)
      void request<History[]>(planPath + path + '/history').then(setHistory).catch(onFailure)
    }}>
      <summary>Change history</summary>
      {history ? <ul>{history.map(row => <li key={row.id}>{row.actor} · {new Date(row.changed_at * 1000).toLocaleString()}
        {' · '}{row.action.replaceAll('_', ' ')}
        {row.action === 'updated' && <pre>{JSON.stringify(row.details, null, 2)}</pre>}</li>)}</ul> : <p>Loading changes…</p>}
    </details>
  </details>
}
