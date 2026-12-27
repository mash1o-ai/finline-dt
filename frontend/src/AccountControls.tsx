import {FinanceTools} from "./FinanceTools"
import { TaskDialog } from './TaskDialog'
import {ModelSettings} from './ModelSettings'
import React, { useEffect, useState } from 'react'
import { ApiError, request, SessionError, type Session } from './api'

type Deletion = { status: 'not_requested' | 'pending_policy_review' | 'ready_to_confirm'; requested_at: number | null }
type Export = { id: string; expires_at: number }

export function AccountControls({ session, onSessionExpired, navigate }: { navigate:(page:string)=>void; session: Session; onSessionExpired: () => void }) {
  const [families, setFamilies] = useState<{ id: string; name: string }[]>([])
  const [deletion, setDeletion] = useState<Deletion>()
  const [exportRequest, setExport] = useState<Export>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function fail(reason: unknown) {
    if (reason instanceof SessionError) onSessionExpired()
    else setError(reason instanceof Error ? reason.message : 'Request failed')
  }

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      request<typeof families>('/families', { signal: controller.signal }),
      request<Deletion>('/me/deletion-request', { signal: controller.signal }),
    ]).then(([groups, status]) => {
      if (!controller.signal.aborted) { setFamilies(groups); setDeletion(status) }
    }).catch(error => { if (!controller.signal.aborted) fail(error) })
    return () => controller.abort()
  }, [])

  function write<T>(path: string, method: string, body?: object) {
    return request<T>(path, {
      method, headers: { 'X-CSRF-Token': session.csrf_token, 'Content-Type': 'application/json' },
      body: body && JSON.stringify(body),
    })
  }

  async function submit(operation: () => Promise<void>) {
    setBusy(true)
    setError('')
    try { await operation() }
    catch (reason) { fail(reason) }
    finally { setBusy(false) }
  }

  return <section className="inventory" aria-label="Account and data controls">
    <h2>Account and data</h2>
    <button onClick={()=>navigate("support")}>Help and Support</button>
    <ModelSettings csrf={session.csrf_token} expired={onSessionExpired}/>
    {error && <p role="alert">{error}</p>}
    <FinanceTools account csrf={session.csrf_token} navigate={navigate} expired={onSessionExpired}/>
    <h3>Download records</h3>
    <p>Choose whose records to include. Keep the downloaded file private.</p>
    <form onSubmit={event => {
      event.preventDefault()
      const form = event.currentTarget
      const values = new FormData(form)
      form.reset()
      setExport(undefined)
      void submit(async () => setExport(await write<Export>('/me/exports', 'POST', {
        password: values.get('password'), family_id: values.get('family') || null,
      })))
    }}>
      <label>Export scope<select name="family"><option value="">Individual records</option>
        {families.map(family => <option key={family.id} value={family.id}>Family · {family.name}</option>)}</select></label>
      <label>Confirm passphrase<input name="password" type="password" autoComplete="current-password" required /></label>
      <button disabled={busy}>Request export</button>
    </form>
    {exportRequest && <p><a href={'/api/v1/me/exports/' + exportRequest.id} download="finlife-export.json">Download JSON export</a>
      {' · expires '}{new Date(exportRequest.expires_at * 1000).toLocaleTimeString()}</p>}
    <TaskDialog id="delete-account" error={error} title="Delete my account">
      <p>Download a copy first if you want to keep your records. You can withdraw the request before final confirmation.</p>
    {deletion && deletion.status !== 'not_requested' ? <>
      {deletion.status === 'pending_policy_review' ? <p role="status">Deletion request pending hosted policy review.</p> :
        <form onSubmit={event => {
          event.preventDefault()
          const form = event.currentTarget
          const password = new FormData(form).get('password')
          if (!window.confirm('Permanently delete this account and its personal records?')) return
          form.reset()
          void submit(async () => {
            try {
              await write('/me/deletion-request/execute', 'POST', { password })
              onSessionExpired()
            } catch (error) {
              if (error instanceof ApiError && error.status === 409) {
                throw new Error('Transfer administration for each family you administer before deleting this account.')
              }
              throw error
            }
          })
        }}>
          <p>This ends all sessions and permanently removes your personal records from the active database. Shared records remain under a former-member ID. Personal documents, saved AI credentials and reset versions are removed.</p>
          <label>Confirm passphrase to delete account<input name="password" type="password" autoComplete="current-password" required /></label>
          <button className="danger" disabled={busy}>Delete account</button>
        </form>}
      <button disabled={busy} onClick={() => void submit(async () => {
        await write('/me/deletion-request', 'DELETE')
        setDeletion({ status: 'not_requested', requested_at: null })
      })}>Withdraw request</button>
    </> : deletion && <form onSubmit={event => {
      event.preventDefault()
      const form = event.currentTarget
      const values = new FormData(form)
      form.reset()
      void submit(async () => setDeletion(await write<Deletion>('/me/deletion-request', 'PUT', { password: values.get('password') })))
    }}>
      <label>Confirm passphrase for deletion request<input name="password" type="password" autoComplete="current-password" required /></label>
      <button disabled={busy}>Request account deletion</button>
    </form>}
    </TaskDialog>
  </section>
}
