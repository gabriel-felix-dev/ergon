import React, { useEffect, useId, useRef, useState } from 'react'
import { api } from './api'

export default function AdminAssistanceFilter({ token, value, onChange }) {
  const [search, setSearch] = useState('')
  const [options, setOptions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const dropdown = useRef(null)
  const trigger = useRef(null)
  const searchInput = useRef(null)
  const optionsId = useId()
  useEffect(() => {
    if (!open) return
    let active = true
    const controller = new AbortController()
    setLoading(true); setError('')
    const timer = setTimeout(() => {
      api(`/assistencias/opcoes?busca=${encodeURIComponent(search)}`, { token, signal:controller.signal }).then(rows => {
        if (active) { setOptions(rows); setLoading(false) }
      }).catch(cause => { if (active) { setError(cause.message); setLoading(false) } })
    }, 200)
    return () => { active = false; controller.abort(); clearTimeout(timer) }
  }, [open, search, token])
  useEffect(() => {
    if (!open) return
    searchInput.current?.focus()
    const closeOutside = event => { if (!dropdown.current?.contains(event.target)) setOpen(false) }
    document.addEventListener('pointerdown', closeOutside)
    return () => document.removeEventListener('pointerdown', closeOutside)
  }, [open])
  const choose = option => { onChange(option); setOpen(false); trigger.current?.focus() }
  const moveFocus = event => {
    if (event.key === 'Escape' && open) {
      event.preventDefault(); event.stopPropagation(); setOpen(false); trigger.current?.focus(); return
    }
    if (!open || !['ArrowDown','ArrowUp','Home','End'].includes(event.key)) return
    if (event.target === searchInput.current && !['ArrowDown','ArrowUp'].includes(event.key)) return
    const items = [...dropdown.current.querySelectorAll('[role="option"]')]
    const index = items.indexOf(document.activeElement)
    const next = event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1
      : index < 0 ? (event.key === 'ArrowUp' ? items.length - 1 : 0)
      : (index + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length
    event.preventDefault(); items[next]?.focus()
  }
  const option = item => <button type="button" role="option" key={item?.Id ?? 'all'} className="dropdown-option" aria-selected={item ? value?.Id === item.Id : !value} onClick={() => choose(item)}>
    <span>{item?.Nome || 'Todas as assistências'}</span>{(item ? value?.Id === item.Id : !value) && <span className="dropdown-check" aria-hidden="true">✓</span>}
  </button>
  return <div className="admin-assistance-filter filter-field filter-field--assistance" ref={dropdown} onKeyDown={moveFocus} onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false) }}>
    <span className="visually-hidden">Assistência</span>
    <button ref={trigger} type="button" className="dropdown-trigger" aria-label="Filtrar por assistência" aria-haspopup="listbox" aria-expanded={open} aria-controls={open ? optionsId : undefined} onClick={() => setOpen(current => !current)} onKeyDown={event => {
      if (!open && ['ArrowDown','ArrowUp'].includes(event.key)) { event.preventDefault(); event.stopPropagation(); setOpen(true) }
    }}><span className="dropdown-value">{value?.Nome || 'Todas as assistências'}</span><span className="dropdown-chevron" aria-hidden="true" /></button>
    {open && <div className="admin-assistance-options dropdown-surface">
      <label className="field"><span className="visually-hidden">Pesquisar assistências por nome</span><input ref={searchInput} type="search" placeholder="Pesquisar assistências…" value={search} onChange={event => setSearch(event.target.value)} /></label>
      <div id={optionsId} role="listbox" aria-label="Assistências" aria-busy={loading}>
        {option(null)}
        {!loading && !error && options.map(option)}
      </div>
      {loading ? <p role="status">Carregando…</p> : error ? <p role="alert">{error}</p> : !options.length && <p>Nenhuma assistência encontrada.</p>}
      <small>Até 10 resultados. Pesquise para encontrar outras assistências.</small>
    </div>}
  </div>
}
