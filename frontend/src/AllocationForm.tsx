import React, { useState } from 'react'

export type Assignment = {
  income_id: string
  requested_paise: number
  covered_paise: number
  reason: string
}

export type Allocation = {
  bill_id: string
  covered_paise: number
  gap_paise: number | null
  assignments: Assignment[]
}

type IncomeOption = { id: string; label: string; due_on: string | null }

const reasons: Record<string, string> = {
  bill_closed: 'Bill closed',
  bill_details_missing: 'Bill due date or amount missing',
  covered: 'Covered',
  bill_fully_funded: 'Bill funded',
  income_cancelled: 'Expected income cancelled',
  income_date_unknown: 'Income date unknown',
  income_split_unconfirmed: 'Income component unconfirmed',
  income_late: 'Income arrives after the bill',
  income_amount_unknown: 'Income amount unknown',
  income_estimated: 'Income is estimated',
  income_unavailable: 'Income unavailable by the bill date',
  insufficient_or_reserved: 'Income insufficient or reserved for another bill',
}

export function AllocationForm({ allocation, sources, priority, busy, submit, showMoney }: {
  allocation?: Allocation
  sources: IncomeOption[]
  priority: number
  busy: boolean
  submit: (data: FormData) => void
  showMoney: (paise: number | null) => string
}) {
  const [rows, setRows] = useState(() => (allocation?.assignments ?? []).map(a => ({
    key: a.income_id, income: a.income_id, amount: (a.requested_paise / 100).toFixed(2),
  })))

  return <details>
    <summary>Assign income</summary>
    <p>Lower priority numbers are funded first. At the same priority, the earlier bill is funded first.</p>
    <form aria-label="Income assignments" onSubmit={e => {
      e.preventDefault()
      submit(new FormData(e.currentTarget))
    }}>
      <label>Bill priority<input type="number" name="priority" min={1} max={999} defaultValue={priority} required /></label>
      {rows.map((row, index) => <fieldset key={row.key}>
        <legend>Income assignment {index + 1}</legend>
        <label>Income source<select name="income_id" defaultValue={row.income} required>
          <option value="">Choose income</option>
          {sources.map(source => <option key={source.id} value={source.id}>
            {source.label} · {source.due_on ?? 'Date unknown'}
          </option>)}
        </select></label>
        <label>Requested amount in INR<input name="requested" defaultValue={row.amount} inputMode="decimal" required /></label>
        <button type="button" disabled={busy} onClick={() => setRows(items => items.filter(item => item.key !== row.key))}>
          Remove assignment {index + 1}
        </button>
      </fieldset>)}
      <button type="button" disabled={busy || rows.length >= 50} onClick={() => setRows(items => [
        ...items, { key: crypto.randomUUID(), income: '', amount: '' },
      ])}>Add income source</button>
      <button disabled={busy}>Save allocations</button>
    </form>
    {allocation && <ul>{allocation.assignments.map(assignment => <li key={assignment.income_id}>
      {sources.find(source => source.id === assignment.income_id)?.label ?? 'Income'} · Requested {showMoney(assignment.requested_paise)}
      {' · Covered ' + showMoney(assignment.covered_paise) + ' · ' + reasons[assignment.reason]}
    </li>)}</ul>}
  </details>
}
