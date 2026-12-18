import React from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import { DemoApp } from './DemoApp'
import './styles.css'

const root = document.getElementById('root')
if (!root) throw new Error('Missing application root')
createRoot(root).render(import.meta.env.MODE === 'sample' ? <DemoApp /> : <App />)
