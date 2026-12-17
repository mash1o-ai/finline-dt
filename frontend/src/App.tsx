import React, { useEffect, useState } from 'react'

import { request, SessionError, type Session } from './api'
import { AccountControls } from './AccountControls'
import { DashboardScope } from './DashboardScope'
import { Forecast } from './Forecast'
import { Families } from './Families'
import { Inventory } from './Inventory'

type Activity = { request_id: string; operation: string; status: number }

export function App() {
  const [session, setSession] = useState<Session | null | undefined>(undefined)
  const [record, setRecord] = useState('')
  const [error, setError] = useState('')
  const [activity, setActivity] = useState<Activity[] | null>(null)
  const [page, setPage] = useState<'family' | 'inventory' | 'forecast' | 'dashboard' | 'account'>('family')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    request<Session>('/me').then(setSession).catch(() => setSession(null))
  }, [])

  async function act(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    try { await action() }
    catch (failure) {
      if (failure instanceof SessionError) {
        setSession(null)
        setRecord('')
        setActivity(null)
      }
      setError(failure instanceof Error ? failure.message : 'Request failed')
    }
    finally { setBusy(false) }
  }

  return <main>
    <header>FinLife</header>
    <p className="scope">Local foundation · Synthetic data</p>
    {session === undefined ? <p role="status">Checking session…</p> : session === null ?
      <form onSubmit={event => {
        event.preventDefault()
        const input = new FormData(event.currentTarget)
        void act(async () => {
          await request<Session>('/auth/session', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: input.get('username'), password: input.get('password') }),
          })
          setSession(await request<Session>('/me'))
        })
      }}>
        <h1>Sign in</h1>
        <label>Username<input name="username" required autoComplete="username" /></label>
        <label>Passphrase<input name="password" type="password" required autoComplete="current-password" /></label>
        <button disabled={busy}>Sign in</button>
      </form> :
      <section>
        <h1>Signed in as {session.username}</h1>
        <p>This workspace verifies local sign-in and record isolation.</p>
        <div className="actions">
          <button disabled={busy} onClick={() => void act(async () => {
            setRecord((await request<{ label: string }>('/synthetic/' + session.id)).label)
          })}>Open sample record</button>
          <button disabled={busy} onClick={() => void act(async () => {
            setActivity(await request<Activity[]>('/me/activity'))
          })}>Diagnostics</button>
          <button type="button" onClick={() => setPage(page === 'dashboard' ? 'family' : 'dashboard')}
            aria-pressed={page === 'dashboard'}>Dashboard</button>
          <button type="button" onClick={() => setPage(page === 'inventory' ? 'family' : 'inventory')} aria-pressed={page === 'inventory'}>My money</button>
          <button type="button" onClick={() => setPage(page === 'forecast' ? 'family' : 'forecast')}
            aria-pressed={page === 'forecast'}>Forecast</button>
          <button type="button" onClick={() => setPage(page === 'account' ? 'family' : 'account')}
            aria-pressed={page === 'account'}>Account and data</button>
          <button disabled={busy} onClick={() => void act(async () => {
            await request('/auth/session', { method: 'DELETE', headers: { 'X-CSRF-Token': session.csrf_token } })
            setRecord('')
            setActivity(null)
            setSession(null)
            setPage('family')
          })}>Sign out</button>
        </div>
        {React.createElement(page === 'inventory' ? Inventory : page === 'forecast' ? Forecast : page === 'dashboard' ? DashboardScope : page === 'account' ? AccountControls : Families, { key: session.id, session, onSessionExpired: () => {
          setSession(null)
          setRecord('')
          setActivity(null)
          setPage('family')
        } })}
        {record && <p role="status">{record}</p>}
        {activity && <section aria-label="Diagnostics">
          <h2>Recent activity</h2>
          {activity.length ? <ul>{activity.map(item =>
            <li key={item.request_id}>{item.operation} · {item.status} · {item.request_id}</li>
          )}</ul> : <p>No activity yet.</p>}
        </section>}
      </section>}
    {error && <p role="alert">{error}</p>}
  </main>
}
