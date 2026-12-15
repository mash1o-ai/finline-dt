import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { expect, test } from 'vitest'
import { App } from '../src/App'

test('initial render protects the signed-in view', () => {
  const html = renderToStaticMarkup(<App />)
  expect(html).toContain('Checking session')
  expect(html).not.toContain('Protected synthetic record')
})
