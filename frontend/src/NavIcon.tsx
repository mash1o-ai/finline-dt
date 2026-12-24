const paths: Record<string,string> = {
  dashboard: 'M3 10 12 3l9 7v10H15v-7H9v7H3Z',
  calendar: 'M4 5h16v16H4ZM4 10h16M8 3v4m8-4v4M8 14h2m4 0h2m-8 3h2',
  inventory: 'M20 7H5a2 2 0 0 1 0-4h12v4M3 5v13q0 2 2 2h15V7M21 11h-5a2.5 2.5 0 0 0 0 5h5Z',
  loans: 'M2 9 12 3l10 6H2Zm4 3v6m6-6v6m6-6v6M3 21h18',
  reports: 'M5 3h10l4 4v14H5ZM9 16v-3m3 3V9m3 7v-5',
  forecast: 'M3 19h18M3 15l6-6 4 4 8-9m-6 0h6v6',
  family: 'M10 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6ZM3 20v-2q0-5 7-5t7 5v2M16 4a3 3 0 0 1 0 6m2 4q4 0 4 6',
  chat: 'M3 4h18v13H9l-6 4ZM7 9h10M7 13h6',
  documents: 'M3 5h7l2 3h9v12H3ZM3 11h18',
  add: 'M12 5v14M5 12h14',
  account: 'M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM4 21v-2q0-5 8-5t8 5v2'
}

export function NavIcon({name}:{name:string}) {
  return <svg width="21" height="21" viewBox="0 0 24 24" fill="none" aria-hidden="true"
    stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d={paths[name]}/>
  </svg>
}
