import React, { useEffect, useRef, useState } from 'react'

const statuses = [
  { label:'Em aberto', tone:'open' },
  { label:'Em andamento', tone:'progress' },
  { label:'Concluída', tone:'done' },
  { label:'Cancelada', tone:'cancelled' },
]

export const requestStatusTone = value => statuses.find(status => status.label === value)?.tone || 'open'

export default function RequestStatusMenu({ value, onChange, disabled }) {
  const [open, setOpen] = useState(false)
  const root = useRef(null)
  const trigger = useRef(null)

  useEffect(() => {
    if (!open) return
    const closeOutside = event => { if (!root.current?.contains(event.target)) setOpen(false) }
    const closeOnEscape = event => {
      if (event.key === 'Escape') {
        event.stopPropagation()
        setOpen(false)
        trigger.current?.focus()
      }
    }
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('keydown', closeOnEscape, true)
    root.current?.querySelector('[role="menuitemradio"][aria-checked="true"]')?.focus()
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('keydown', closeOnEscape, true)
    }
  }, [open])

  useEffect(() => { if (disabled) setOpen(false) }, [disabled])

  const choose = status => {
    setOpen(false)
    trigger.current?.focus()
    if (status !== value) onChange(status)
  }
  const moveFocus = event => {
    const items = [...root.current.querySelectorAll('[role="menuitemradio"]')]
    const index = items.indexOf(document.activeElement)
    if (event.key === 'Tab') { setOpen(false); return }
    const next = event.key === 'ArrowDown' ? (index + 1) % items.length
      : event.key === 'ArrowUp' ? (index - 1 + items.length) % items.length
      : event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1 : -1
    if (next >= 0) { event.preventDefault(); items[next].focus() }
  }

  return <div ref={root} className={`request-status-menu request-status-${requestStatusTone(value)}`}>
    <button ref={trigger} type="button" className="request-status-trigger" aria-label="Status da solicitação" aria-description={`Status atual: ${value}`} aria-haspopup="menu" aria-expanded={open} disabled={disabled}
      onClick={() => setOpen(current => !current)} onKeyDown={event => {
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') { event.preventDefault(); setOpen(true) }
      }}>
      <span className="request-status-dot" aria-hidden="true" />{value}<span className="dropdown-chevron" aria-hidden="true" />
    </button>
    {open && <div className="request-status-options dropdown-surface" role="menu" aria-label="Opções de status" onKeyDown={moveFocus}>
      {statuses.map(status => <button key={status.label} type="button" role="menuitemradio" aria-checked={status.label === value}
        className={`dropdown-option request-status-option request-status-${status.tone}`} onClick={() => choose(status.label)}>
        <span className="request-status-dot" aria-hidden="true" />{status.label}{status.label === value && <span className="request-status-check" aria-hidden="true">✓</span>}
      </button>)}
    </div>}
  </div>
}
