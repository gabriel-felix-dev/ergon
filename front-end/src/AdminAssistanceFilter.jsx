import React, { useEffect, useRef, useState } from 'react'
import { api } from './api'

export default function AdminAssistanceFilter({ token, value, onChange }) {
  const [search, setSearch] = useState('')
  const [options, setOptions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const dropdown = useRef(null)
  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    const timer = setTimeout(() => {
      api(`/assistencias/opcoes?busca=${encodeURIComponent(search)}`, { token }).then(rows => {
        if (active) { setOptions(rows); setLoading(false) }
      }).catch(cause => { if (active) { setError(cause.message); setLoading(false) } })
    }, 200)
    return () => { active = false; clearTimeout(timer) }
  }, [search, token])
  const choose = option => { onChange(option); dropdown.current.open = false }
  return <details className="admin-assistance-filter" ref={dropdown}>
    <summary className="button secondary" aria-label="Filtrar por assistência">{value?.Nome || 'Todas as assistências'} <span aria-hidden="true">⌄</span></summary>
    <div className="admin-assistance-options">
      <label className="field"><span>Pesquisar assistências por nome</span><input type="search" value={search} onChange={event => setSearch(event.target.value)} /></label>
      <button type="button" onClick={() => choose(null)}>Todas as assistências</button>
      {loading ? <p role="status">Carregando…</p> : error ? <p role="alert">{error}</p> : options.length ? options.map(option => <button type="button" key={option.Id} onClick={() => choose(option)} aria-pressed={value?.Id === option.Id}>{option.Nome}</button>) : <p>Nenhuma assistência encontrada.</p>}
      <small>Até 10 resultados. Pesquise para encontrar outras assistências.</small>
    </div>
  </details>
}
