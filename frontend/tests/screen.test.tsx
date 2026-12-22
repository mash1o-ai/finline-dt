import { paise, optionalPaise } from '../src/amount'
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

test('rupee input supports pasted amounts and rejects ambiguous grouping', () => {
  for (const value of ['125000.50','₹1,25,000.50','125,000.5']) expect(paise(value)).toBe(12500050)
  for (const value of ['10,00','3.123','-200','₹','1 000']) expect(()=>paise(value)).toThrow()
  expect(optionalPaise('')).toBeNull()
  expect(optionalPaise('0')).toBe(0)
})
