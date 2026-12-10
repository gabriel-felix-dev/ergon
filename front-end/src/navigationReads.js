const lists = new Set(['clientes','dispositivos','usuarios','pecas','servicos','fornecedores','receitas','despesas','os','solicitacoes'])

export function tenantPath(view, { active = 'ativos', status = 'todos', roleFilter = 'todos', employee = '', period, page = 1, searchTerm = '' } = {}) {
  if (['perfil','assistencia'].includes(view)) return `/${view}`
  if (view === 'inicio') return '/resumo'
  if (view === 'mensalidades') return `/mensalidades?mes=${Number(period.slice(5))}&ano=${period.slice(0,4)}`
  if (!lists.has(view) && view !== 'dashboard') return null
  const params = new URLSearchParams({ ativo:active, status, tipo:roleFilter,
    ...(employee ? (view === 'os' ? {responsavel:employee} : {usuario:employee}) : {}),
    mes:String(Number(period.slice(5))), ano:period.slice(0,4) })
  if (lists.has(view)) {
    params.set('pagina', String(page)); params.set('limite', '50'); params.set('busca', searchTerm)
  }
  return `/${view}?${params}`
}

export const readTtl = path => path === '/opcoes' ? 60_000 : 30_000

// Somente GETs operacionais conhecidos, uma chamada de cada vez e após a tela
// atual estar pronta. O cache compartilha leituras com os cliques do usuário.
export function prefetchWhenIdle(paths, { cache, load, onError = () => {},
  schedule = callback => globalThis.requestIdleCallback ? requestIdleCallback(callback, {timeout:1500}) : setTimeout(callback, 20),
  cancel = handle => globalThis.cancelIdleCallback ? cancelIdleCallback(handle) : clearTimeout(handle),
}) {
  const queue = [...new Set(paths)].filter(Boolean)
  let stopped = false, handle
  const next = () => {
    if (stopped) return
    while (queue.length && cache.fresh(queue[0])) queue.shift()
    if (!queue.length) return
    handle = schedule(async () => {
      if (stopped) return
      const path = queue.shift()
      try { await cache.read(path, () => load(path), readTtl(path)) }
      catch (error) { if (!stopped) onError(error) }
      next()
    })
  }
  next()
  return () => { stopped = true; if (handle !== undefined) cancel(handle) }
}
