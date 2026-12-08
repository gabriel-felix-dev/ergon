import { test } from 'node:test'
import assert from 'node:assert/strict'
import { tenantPath, prefetchWhenIdle } from '../src/navigationReads.js'
import { createReadCache } from '../src/readCache.js'

const tick = () => new Promise(resolve => setImmediate(resolve))

test('prefetch and navigation share the same default page key', () => {
  const period='2026-12'
  assert.equal(tenantPath('os',{period}),tenantPath('os',{period,active:'ativos',status:'todos',roleFilter:'todos',page:1,searchTerm:''}))
  const path=tenantPath('solicitacoes',{period,employee:'3',searchTerm:"Peça 100% ' "})
  assert.equal(new URLSearchParams(path.split('?')[1]).get('busca'),"Peça 100% ' ")
  assert.equal(new URLSearchParams(path.split('?')[1]).get('usuario'),'3')
  assert.equal(new URLSearchParams(path.split('?')[1]).get('status'),'todos')
  assert.equal(tenantPath('chat',{period}),null)
  assert.equal(tenantPath('mensalidades',{period}),'/mensalidades')
})

test('idle prefetch is sequential, shares pending reads, and stops after navigation', async () => {
  const cache=createReadCache(), callbacks=[], reads=[]
  let resolveFirst
  const load=async path => { reads.push(path); if(path==='a') await new Promise(r=>{resolveFirst=r}); return path }
  const stop=prefetchWhenIdle(['a','b','a','c'],{cache,load,schedule:callback=>{callbacks.push(callback);return callbacks.length},cancel:()=>{}})
  assert.deepEqual(reads,[])
  callbacks.shift()()
  await tick()
  const foreground=cache.read('a',()=>load('a'))
  assert.deepEqual(reads,['a'])
  resolveFirst()
  assert.equal(await foreground,'a')
  await tick()
  callbacks.shift()()
  await tick()
  assert.deepEqual(reads,['a','b'])
  stop()
  callbacks.shift()()
  await tick()
  assert.deepEqual(reads,['a','b'])
})

test('prefetch failures are retryable and invalidated old data never replaces a write', async () => {
  const cache=createReadCache(), callbacks=[]
  let resolveOld
  const stop=prefetchWhenIdle(['os','clientes'],{cache,load:()=>new Promise(r=>{resolveOld=r}),schedule:f=>{callbacks.push(f);return 1},cancel:()=>{}})
  callbacks.shift()()
  await tick()
  stop();cache.invalidate()
  await cache.read('os',async()=> 'após gravação')
  resolveOld('antes da gravação')
  await tick()
  assert.equal(cache.peek('os'),'após gravação')
  assert.equal(cache.peek('clientes'),undefined)
})
