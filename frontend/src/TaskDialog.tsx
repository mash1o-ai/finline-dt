import React, { useId, useRef } from 'react'

type Props = {
  title: React.ReactNode
  children: React.ReactNode
  id?: string
  closeOnSave?: boolean
  preserveDraft?: boolean
  error?: string | null
  onActive?: (active: boolean) => void
}

export function TaskDialog({ title, children, id, closeOnSave, preserveDraft, error, onActive }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const [active, setActive] = React.useState(false)
  const heading = useId()
  return <>
    <button className="task-action" type="button" aria-haspopup="dialog" id={id}
      onClick={() => { setActive(true); ref.current?.showModal(); onActive?.(true) }}>{title}</button>
    <dialog ref={ref} className="task-dialog" data-close-on-save={closeOnSave} aria-labelledby={heading} onClose={() => { setActive(false); onActive?.(false) }}>
      <div className="task-header">
        <h3 id={heading}>{active && title}</h3>
        <button type="button" onClick={() => ref.current?.close()}>Close</button>
      </div>
      {(active || preserveDraft) && children}
      {active && error && <p role="alert">{error}</p>}
    </dialog>
  </>
}
