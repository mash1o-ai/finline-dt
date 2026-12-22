import { cashFlowCsv } from '../src/Dashboard'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { expect, test } from 'vitest'
import { App } from '../src/App'

test('initial render protects the signed-in view', () => {
  const html = renderToStaticMarkup(<App />)
  expect(html).toContain('Checking session')
  expect(html).not.toContain('Protected synthetic record')
})

test('report export quotes custom categories and keeps signed INR numeric', () => {
  const csv = cashFlowCsv([[' =test,"bill"', 101], ['Monthly surplus', -101]])
  expect(csv).toBe('Category,INR\r\n"\' =test,""bill""",1.01\r\n"Monthly surplus",-1.01')
})
