// Cada instância pertence a uma sessão e vive somente na memória da página.
export function createReadCache({ now = Date.now, maxEntries = 64 } = {}) {
  const entries = new Map()
  const pending = new Map()
  let generation = 0
  return {
    peek: key => entries.get(key)?.value,
    fresh: key => (entries.get(key)?.expires || 0) > now(),
    read(key, loader, ttl = 30_000) {
      const entry = entries.get(key)
      if (entry && entry.expires > now()) return Promise.resolve(entry.value)
      if (pending.has(key)) return pending.get(key)
      const startedGeneration = generation
      const promise = Promise.resolve().then(loader).then(value => {
        if (generation === startedGeneration) {
          entries.delete(key)
          entries.set(key, { value, expires: now() + ttl })
          if (entries.size > maxEntries) entries.delete(entries.keys().next().value)
        }
        return value
      }).finally(() => {
        if (pending.get(key) === promise) pending.delete(key)
      })
      pending.set(key, promise)
      return promise
    },
    invalidate() {
      generation += 1
      entries.clear()
      pending.clear()
    },
  }
}
