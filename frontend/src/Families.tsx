import React, { useEffect, useRef, useState } from 'react'

import { FamilyPlanning } from "./FamilyPlanning"
import { ApiError, request, SessionError, type Session } from './api'

type Family = { id: string; name: string; role: 'admin' | 'member' }
type Invitation = { id: string; family_id: string; family_name: string; expires_at: number }
type AdminInvitation = Invitation & { username: string }
type Member = { account_id: string; username: string; role: Family['role'] }

type Details = { family: Family; members: Member[]; invitations: AdminInvitation[] }
type View = { families: Family[]; inbox: Invitation[]; details: Details | null }
const expiryDate = (timestamp: number) => new Date(timestamp * 1000).toLocaleString()

export function Families({ session, onSessionExpired }: { session: Session; onSessionExpired: () => void }) {
  const [selected, setSelected] = useState<string | null>(null)
  const [view, setView] = useState<View | null>(null)
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const pendingWrite = useRef<AbortController | null>(null)
  const sessionExpired = useRef(onSessionExpired)
  sessionExpired.current = onSessionExpired

  useEffect(() => () => pendingWrite.current?.abort(), [])

  function reload() {
    setView(null)
    setRevision(current => current + 1)
  }

  useEffect(() => {
    function revalidate() {
      if (!pendingWrite.current) reload()
    }
    window.addEventListener('focus', revalidate)
    return () => window.removeEventListener('focus', revalidate)
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal }
    async function load() {
      const [families, inbox] = await Promise.all([
        request<Family[]>('/families', options),
        request<Invitation[]>('/invitations', options),
      ])
      const family = families.find(item => item.id === selected)
      let details: Details | null = null
      if (family) {
        const current = await request<Family>('/families/' + family.id, options)
        const [members, invitations] = current.role === 'admin'
          ? await Promise.all([
              request<Member[]>('/families/' + current.id + '/members', options),
              request<AdminInvitation[]>('/families/' + current.id + '/invitations', options),
            ])
          : [[], []]
        details = { family: current, members, invitations }
      }
      if (controller.signal.aborted) return
      if (selected && !details) setSelected(null)
      setView({ families, inbox, details })
    }

    void load().catch((error: Error) => {
      if (controller.signal.aborted) return
      if (error instanceof SessionError) sessionExpired.current()
      else if (selected && error instanceof ApiError && [403, 404].includes(error.status)) {
        setSelected(null)
        setProblem('Family access changed. Choose an available family.')
      } else {
        setProblem(error.message)
      }
    })
    return () => controller.abort()
  }, [selected, revision])

  async function write(
    path: string, method: 'POST' | 'DELETE', body?: Record<string, string>, onSuccess?: () => void,
  ) {
    if (pendingWrite.current) return
    const controller = new AbortController()
    pendingWrite.current = controller
    setBusy(true)
    setProblem('')
    try {
      await request(path, {
        method,
        signal: controller.signal,
        headers: { 'X-CSRF-Token': session.csrf_token, ...(body && { 'Content-Type': 'application/json' }) },
        body: body && JSON.stringify(body),
      })
      if (!controller.signal.aborted) onSuccess?.()
    } catch (error) {
      if (controller.signal.aborted) return
      if (error instanceof SessionError) sessionExpired.current()
      else setProblem(error instanceof Error ? error.message : 'Family action failed')
    } finally {
      pendingWrite.current = null
      if (!controller.signal.aborted) {
        setBusy(false)
        reload()
      }
    }
  }

  const details = view?.details
  const path = details ? '/families/' + details.family.id : ''

  return <section aria-label="Families" className="families">
    <h2>Families</h2>
    <p>Your personal records stay private when you join a family.</p>
    <form onSubmit={event => {
      event.preventDefault()
      const name = String(new FormData(event.currentTarget).get('name'))
      void write('/families', 'POST', { name })
    }}>
      <label>Family name<input name="name" required maxLength={80} /></label>
      <button disabled={busy}>Create family</button>
    </form>
    <button type="button" disabled={busy} onClick={() => { setProblem(''); reload() }}>Refresh families</button>
    {problem && <p role="alert">{problem}</p>}
    {!view && !problem && <p role="status">Loading family information…</p>}
    {view && <>
      <h3>My families</h3>
      {view.families.length === 0 && <p>You haven’t joined a family yet.</p>}
      {view.families.map(family => <button key={family.id} type="button" disabled={busy}
        aria-pressed={selected === family.id} onClick={() => {
          if (selected === family.id) return
          setProblem('')
          setView(null)
          setSelected(family.id)
        }}>{family.name}</button>)}
      <h3>Invitations</h3>
      {view.inbox.length === 0 && <p>No pending invitations.</p>}
      <ul>{view.inbox.map(invite => <li key={invite.id}>
        {invite.family_name} · expires {expiryDate(invite.expires_at)}
        <button disabled={busy} onClick={() => void write('/invitations/' + invite.id + '/accept', 'POST',
          undefined, () => setSelected(invite.family_id))}>Accept invitation to {invite.family_name}</button>
      </li>)}</ul>
    </>}
    {details && <section aria-label="Selected family">
      <h3>{details.family.name}</h3>
      <p>Your role is {details.family.role === 'admin' ? 'administrator' : 'member'}.</p>
      <FamilyPlanning key={details.family.id} familyId={details.family.id} isAdmin={details.family.role === "admin"}
        session={session} onSessionExpired={onSessionExpired} />
      {details.family.role === 'admin' ? <>
        <h4>Invite a local account</h4>
        <form onSubmit={event => {
          event.preventDefault()
          const username = String(new FormData(event.currentTarget).get('username')).trim()
          const alreadyInvited = details.invitations.some(invite => invite.username.toLowerCase() === username.toLowerCase())
          if (!alreadyInvited || window.confirm('Replace this pending invitation?')) {
            void write(path + '/invitations', 'POST', { username })
          }
        }}>
          <label>Local username<input name="username" required maxLength={80} /></label>
          <button disabled={busy}>Send invitation</button>
        </form>
        <h4>Pending invitations</h4>
        <ul>{details.invitations.map(invite => <li key={invite.id}>
          {invite.username} · expires {expiryDate(invite.expires_at)}
          <button disabled={busy} onClick={() => {
            if (window.confirm('Revoke this invitation?')) void write('/invitations/' + invite.id, 'DELETE')
          }}>Revoke invitation for {invite.username}</button>
          <button disabled={busy} onClick={() => {
            if (window.confirm('Replace this pending invitation?')) {
              void write(path + '/invitations', 'POST', { username: invite.username })
            }
          }}>Resend invitation to {invite.username}</button>
        </li>)}</ul>
        <h4>Members</h4>
        <ul>{details.members.map(member => <li key={member.account_id}>
          {member.username} · {member.role}
          {member.role === 'member' && <>
            <button disabled={busy} onClick={() => {
              if (window.confirm('Transfer administration to ' + member.username + '?')) {
                void write(path + '/admin-transfer', 'POST', { account_id: member.account_id })
              }
            }}>Make {member.username} admin</button>
            <button disabled={busy} onClick={() => {
              if (window.confirm('Remove ' + member.username + ' from this family?')) {
                void write(path + '/members/' + member.account_id, 'DELETE')
              }
            }}>Remove {member.username}</button>
          </>}
        </li>)}</ul>
        <p>Transfer administration to another member before leaving.</p>
      </> : <button disabled={busy} onClick={() => {
        if (window.confirm('Leave this family?')) {
          void write(path + '/members/' + session.id, 'DELETE', undefined, () => setSelected(null))
        }
      }}>Leave family</button>}
    </section>}
  </section>
}
