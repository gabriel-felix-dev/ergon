import { useEffect, useMemo, useReducer } from 'react'

// Rascunhos ficam somente na memória da sessão. Cada abertura recebe um ticket
// para que a conclusão de uma requisição antiga não feche outro formulário.
export function createModalDrafts(notify = () => {}) {
  const drafts = new Map()
  let active = null
  return {
    get modal() { return active?.kind || null },
    ticket: () => active,
    owns: ticket => Boolean(ticket && (active === ticket || drafts.get(ticket.key)?.ticket === ticket)),
    open(kind, key, initial) {
      const saved = drafts.get(key)?.snapshot
      drafts.delete(key)
      active = { kind, key }
      notify()
      return saved ?? initial
    },
    suspend(snapshot) {
      if (!active) return
      drafts.set(active.key, { ticket:active, snapshot })
      active = null
      notify()
    },
    discard(ticket = active) {
      if (!ticket) return false
      if (drafts.get(ticket.key)?.ticket === ticket) drafts.delete(ticket.key)
      if (active !== ticket) return false
      active = null
      notify()
      return true
    },
    drop(key) { drafts.delete(key) },
    dropPrefix(prefix) {
      for (const key of drafts.keys()) if (key.startsWith(prefix)) drafts.delete(key)
    },
    update(ticket, transform) {
      const saved = ticket && drafts.get(ticket.key)
      if (saved?.ticket === ticket) saved.snapshot = transform(saved.snapshot)
    },
    clear() { drafts.clear(); active = null },
  }
}

export default function useModalDrafts(sessionKey) {
  const [, redraw] = useReducer(n => n + 1, 0)
  const state = useMemo(() => createModalDrafts(redraw), [sessionKey])
  useEffect(() => () => state.clear(), [state])
  return state
}
