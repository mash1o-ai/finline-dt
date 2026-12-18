import React, { useEffect, useState } from 'react'
import type { request } from './api'
import { DashboardScope } from './DashboardScope'

export function DemoApp() {
  const [sample, setSample] = useState<Record<string, unknown>>()
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    fetch('/sample-demo.json', { signal: controller.signal })
      .then(async response => {
        if (!response.ok) throw new Error('Sample records could not be loaded. Refresh the page to try again.')
        setSample(await response.json())
      })
      .catch(() => {
        if (!controller.signal.aborted) setError('Sample records could not be loaded. Refresh the page to try again.')
      })
    return () => controller.abort()
  }, [])

  const load: typeof request = async <T,>(path: string, options?: RequestInit) => {
    options?.signal?.throwIfAborted()
    if ((options?.method && options.method !== 'GET') || !sample || !Object.hasOwn(sample, path)) {
      throw new Error('This view is unavailable in the read-only sample.')
    }
    return sample[path] as T
  }

  return <main>
    <header>FinLife</header>
    <h1>Explore a sample household</h1>
    <p className="scope">Interactive dashboard demo · Synthetic data · Read-only</p>
    <p>Switch between individual and family finances, open investment and loan details, and compare the 30- and 90-day outlooks.</p>
    {error ? <p role="alert">{error}</p> : sample ? <DashboardScope load={load} onSessionExpired={() => {}} /> :
      <p role="status">Loading sample finances…</p>}
  </main>
}
