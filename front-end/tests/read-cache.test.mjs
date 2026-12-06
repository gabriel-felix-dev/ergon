import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createReadCache } from '../src/readCache.js'

test('reuses fresh reads, deduplicates pending calls and expires data', async () => {
  let clock = 0, reads = 0
  const cache = createReadCache({ now: () => clock })
  const load = async () => ++reads
  assert.deepEqual(await Promise.all([cache.read('os', load, 100), cache.read('os', load, 100)]), [1, 1])
  assert.equal(await cache.read('os', load, 100), 1)
  clock = 101
  assert.equal(cache.peek('os'), 1)
  assert.equal(await cache.read('os', load, 100), 2)
})

test('a write invalidates results and prevents old pending reads from repopulating the cache', async () => {
  const cache = createReadCache()
  let resolveOld
  const old = cache.read('os', () => new Promise(resolve => { resolveOld = resolve }))
  await Promise.resolve()
  cache.invalidate()
  assert.equal(await cache.read('os', async () => 'updated'), 'updated')
  resolveOld('old')
  await old
  assert.equal(cache.peek('os'), 'updated')
  assert.equal(createReadCache().peek('os'), undefined)
})

test('failed requests can be retried and retained entries are bounded', async () => {
  const cache = createReadCache({ maxEntries: 2 })
  await assert.rejects(cache.read('os', async () => { throw Error('offline') }))
  assert.equal(await cache.read('os', async () => 1), 1)
  await cache.read('clientes', async () => 2)
  await cache.read('pecas', async () => 3)
  assert.equal(cache.peek('os'), undefined)
})
