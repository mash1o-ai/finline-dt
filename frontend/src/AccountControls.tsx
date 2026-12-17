import React, { useEffect, useState } from 'react'
import { request, SessionError, type Session } from './api'

type Deletion = { status: 'not_requested' | 'pending_policy_review'; requested_at: number | null }
type Export = { id: string; expires_at: number }

export function AccountControls({ session, onSessionExpired }: { session: Session; onSessionExpired: () => void }) {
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
    {error && <p role="alert">{error}</p>}
    <h3>Download records</h3>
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
    <h3>Account deletion request</h3>
    <p>Requests stay pending until the retention and shared-record policy is approved.</p>
    {deletion?.status === 'pending_policy_review' ? <>
      <p role="status">Deletion request pending review.</p>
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
  </section>
}
