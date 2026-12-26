import {Chat} from './Chat'
import {AIProvider} from "./DocumentAI"
import {Support} from './Support'
import {Warranties} from './DocumentPlan'
import React, { useEffect, useState } from 'react'

import { request, recordChanges, sessionChanges, SessionError, type Session } from './api'
import { AccountControls } from './AccountControls'
import { DashboardScope } from './DashboardScope'
import { Forecast } from './Forecast'
import { Families } from './Families'
import { Loans } from './Loans'
import { NavIcon } from './NavIcon'
import { Documents } from './Documents'
import { Inventory } from './Inventory'

type Activity = { request_id: string; operation: string; status: number }

export function App() {
  const [session, setSession] = useState<Session | null | undefined>(undefined)
  const [record, setRecord] = useState('')
  const [error, setError] = useState('')
  const [activity, setActivity] = useState<Activity[] | null>(null)
  const [page, setPage] = useState('dashboard')
  const [reveal, setReveal] = useState(false)
  const [hidden, setHidden] = useState(false)
  const [revision, setRevision] = useState(0)
  function navigate(next: string) {
    setPage(next)
    setRevision(value => value + 1)
    setActivity(null)
    setRecord('')
    window.scrollTo(0, 0)
  }
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    let initial = true
    function clearOtherSession() {
      initial = false
      setSession(null)
      setHidden(false)
      setError('')
      navigate('dashboard')
    }
    sessionChanges?.addEventListener('message', clearOtherSession)
    request<Session>('/me').then(user => { if (initial) setSession(user) })
      .catch(() => { if (initial) setSession(null) })
    return () => {
      initial = false
      sessionChanges?.removeEventListener('message', clearOtherSession)
    }
  }, [])

  useEffect(()=>{
    if(!session)return
    const controller=new AbortController()
    const refresh=()=>{
      if(document.hidden)return
      request<{updated:number}>('/quotes/refresh',{method:'POST',signal:controller.signal,
        headers:{'X-CSRF-Token':session.csrf_token}}).then(({updated})=>{
          if(updated && !controller.signal.aborted){
            window.dispatchEvent(new Event('records-changed'))
            recordChanges?.postMessage('refresh')
          }
        }).catch(()=>{ /* Keep dated values available while offline. */ })
    }
    refresh()
    const timer=setInterval(refresh,900000)
    return ()=>{controller.abort();clearInterval(timer)}
  },[session])

  async function act(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    try { await action() }
    catch (failure) {
      if (failure instanceof SessionError) {
        setSession(null)
        navigate('dashboard')
        setRecord('')
        setActivity(null)
      }
      setError(failure instanceof Error ? failure.message : 'Request failed')
    }
    finally { setBusy(false) }
  }

  useEffect(() => {
    if (!session) return
    let dirty = false
    const reload = () => {
      if (!document.hidden && (dirty || ['dashboard','mindmap','reports','forecast'].includes(page.split(':')[0]))) {
        dirty = false
        window.dispatchEvent(new Event('records-changed'))
      }
    }
    const changed = (event:MessageEvent) => {
      if(event.data==='ledger-reset'){navigate('dashboard');return}
      dirty = true; reload()
    }
    recordChanges?.addEventListener('message', changed)
    document.addEventListener('visibilitychange', reload)
    return () => { recordChanges?.removeEventListener('message', changed); document.removeEventListener('visibilitychange', reload) }
  }, [page, session])

  useEffect(() => {
    if (session) document.getElementById('page-start')?.focus({ preventScroll: true })
    else setReveal(false)
  }, [session, revision])

  const [unread,setUnread]=useState(0)
  useEffect(()=>{
    setUnread(0)
    if(!session)return
    const controller=new AbortController()
    const check=()=>{
      if(!document.hidden)request<string[]>('/support/notifications',{signal:controller.signal})
        .then(ids=>{if(!controller.signal.aborted)setUnread(ids.length)}).catch(()=>{})
    }
    check()
    const timer=setInterval(check,60000)
    window.addEventListener('support-updated',check)
    window.addEventListener('focus',check)
    return ()=>{controller.abort();clearInterval(timer);window.removeEventListener('support-updated',check);window.removeEventListener('focus',check)}
  },[session])
  const brand = <strong className="brand"><svg viewBox="0 0 40 40" width="36" aria-hidden="true">
    <circle cx="20" cy="20" r="20" fill="#006e63"/><circle cx="15" cy="12" r="4" fill="#ffd37c"/>
    <path d="M9 29Q8 18 31 11Q29 30 9 29" fill="white"/><path d="M8 30L23 20" stroke="#006e63" strokeWidth="3"/>
  </svg>FinLife</strong>
  return <main className={session ? 'workspace' : 'login'}>
    {!session && <div className="welcome">{brand}
      <div><h2>Your money,<br/>month by month.</h2>
      <p>See what’s coming in, what’s due and how much you’ll have left.</p></div>
    </div>}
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
        <h1>Sign in</h1><p>Open your personal dashboard.</p>
        <label>Username<input name="username" required autoComplete="username" /></label>
        <label>Passphrase<input name="password" type={reveal ? 'text' : 'password'} required autoComplete="current-password" /></label>
        <label className="check"><input type="checkbox" checked={reveal} onChange={e=>setReveal(e.target.checked)}/> Show password</label>
        <button disabled={busy}>Sign in</button>
      </form> :
      <AIProvider key={session.id} session={session}><section>
        <header><div className="top">
          <a className="skip" href="#page-start">Skip to content</a>
          {brand}
          <nav aria-label="Main" hidden={hidden}>
            {Object.entries({ dashboard: 'Home', calendar: 'Calendar', inventory: 'My money', loans: 'Loans', reports: 'Reports', forecast: 'Forecast', family: 'Family', documents: 'Documents', chat: 'Chat', add: '＋ Entry' }).map(([key,label]) =>
              <button key={key} aria-label={label} aria-pressed={page.split(':')[0] === key || (key==='dashboard'&&page.split(':')[0] === 'mindmap') || key === 'add' && ['balance','plan','shopping'].includes(page)}
                onClick={() => navigate(key)}><NavIcon name={key}/>{key === 'add' ? 'Entry' : label}</button>)}
          </nav>
          <button aria-label={hidden ? "Show amounts" : "Hide amounts"} className="privacy" aria-pressed={hidden} onClick={() => setHidden(!hidden)}>
            <svg width="20" viewBox="0 0 24 16" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d="M1 8Q12 -6 23 8Q12 22 1 8Z"/><circle cx="12" cy="8" r="3"/></svg>
            {hidden ? 'Show amounts' : 'Hide amounts'}</button>
          <div id="scope" hidden={hidden}/>
          <button hidden={hidden} className="avatar" title="Account and data" aria-label="Account and data" onClick={() => navigate('account')}><NavIcon name="account"/>Account</button>
        </div></header>
        {hidden && <p className="panel">Your financial details are hidden. Select Show amounts to resume.</p>}
        <div id="page-start" tabIndex={-1} className="content" hidden={hidden}>
        <h1 className="sr">Signed in as {session.username}</h1>
        {!!unread && page!=='support' && <button className="link" onClick={()=>navigate('support')}>Support updates ({unread})</button>}
        {page === "calendar" && <Warranties navigate={navigate} all/>}
        {React.createElement<{session: Session; navigate: (next:string) => void; page: string; onSessionExpired: () => void}>(page==='chat'?Chat:page==='support'?Support:page.startsWith('documents') ? Documents : page.startsWith('loans') ? Loans : page === 'forecast' ? Forecast : page === 'dashboard' || page.split(':')[0] === 'mindmap' || page === 'reports' ? DashboardScope : page === 'account' ? AccountControls : page === 'family' ? Families : Inventory, { key: session.id + revision, session, navigate, page, onSessionExpired: () => {
          setSession(null)
          navigate('dashboard')
        } })}
        <div className="data-block"><h4>Technical tools</h4>
        <div className="actions">
          <button disabled={busy} onClick={() => void act(async () => {
            setRecord((await request<{ label: string }>('/synthetic/' + session.id)).label)
          })}>Open sample record</button>
          <button disabled={busy} onClick={() => void act(async () => {
            setActivity(await request<Activity[]>('/me/activity'))
          })}>Diagnostics</button>
        </div>
        {record && <p role="status">{record}</p>}
        {activity && <section aria-label="Diagnostics">
          <h2>Recent activity</h2>
          {activity.length ? <ul>{activity.map(item =>
            <li key={item.request_id}>{item.operation} · {item.status} · {item.request_id}</li>
          )}</ul> : <p>No activity yet.</p>}
        </section>}
        </div>
        </div>
        <footer className="actions">
          <span>{hidden ? 'FinLife' : 'Signed in as ' + session.username}</span>
          <button disabled={busy} onClick={() => void act(async () => {
            await request('/auth/session', { method: 'DELETE', headers: { 'X-CSRF-Token': session.csrf_token } })
            setRecord('')
            setActivity(null)
            setSession(null)
            setHidden(false)
            navigate('dashboard')
          })}>Sign out</button>
        </footer>
      </section></AIProvider>}
    {error && <p role="alert">{error}</p>}
  </main>
}
