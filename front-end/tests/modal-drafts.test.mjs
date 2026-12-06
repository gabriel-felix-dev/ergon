import test from 'node:test'
import assert from 'node:assert/strict'
import { createModalDrafts } from '../src/useModalDrafts.js'

test('clique fora preserva por formulário e registro; botão descarta', () => {
  const state = createModalDrafts()
  state.open('edit', 'os:1', {})
  state.suspend({diagnostico:'Primeiro'})
  assert.equal(state.modal, null)
  assert.deepEqual(state.open('edit', 'os:2', {}), {})
  state.suspend({diagnostico:'Segundo'})
  assert.deepEqual(state.open('edit', 'os:1', {}), {diagnostico:'Primeiro'})
  state.discard()
  assert.deepEqual(state.open('edit', 'os:1', {original:true}), {original:true})
  assert.deepEqual(state.open('edit', 'os:2', {}), {diagnostico:'Segundo'})
  state.suspend({diagnostico:'Segundo'})
  state.clear()
  assert.deepEqual(state.open('edit', 'os:2', {}), {})
})

test('conclusão assíncrona descarta só o rascunho da abertura original', () => {
  const state = createModalDrafts()
  state.open('edit', 'os:1', {})
  const first = state.ticket()
  assert.equal(state.owns(first), true)
  state.suspend({diagnostico:'Enviado'})
  state.open('edit', 'os:2', {})
  const other = state.ticket()
  assert.equal(state.owns(first), true)
  assert.equal(state.discard(first), false)
  assert.equal(state.owns(first), false)
  assert.equal(state.ticket(), other)
  assert.deepEqual(state.open('edit', 'os:1', {}), {})
  state.suspend({diagnostico:'Novo preenchimento'})
  state.discard(first)
  assert.deepEqual(state.open('edit', 'os:1', {}), {diagnostico:'Novo preenchimento'})
})

test('atualiza rascunho oculto sem sobrescrever outra abertura', () => {
  const state = createModalDrafts()
  state.open('edit', 'os:1', {})
  const first = state.ticket()
  state.suspend({reply:'Enviando'})
  state.update(first, draft => ({...draft,reply:''}))
  assert.deepEqual(state.open('edit', 'os:1', {}), {reply:''})
  state.suspend({reply:'Outra resposta'})
  state.update(first, () => ({reply:''}))
  assert.deepEqual(state.open('edit', 'os:1', {}), {reply:'Outra resposta'})
})

test('descarta somente rascunhos auxiliares do formulário fechado', () => {
  const state = createModalDrafts()
  for (const key of ['os:1:peca','os:1:fornecedor','os:2:peca']) {
    state.open('aux',key,{})
    state.suspend({key})
  }
  state.dropPrefix('os:1:')
  assert.deepEqual(state.open('aux','os:1:peca',{}), {})
  assert.deepEqual(state.open('aux','os:2:peca',{}), {key:'os:2:peca'})
  state.suspend({key:'os:2:peca'})
  state.drop('os:2:peca')
  assert.deepEqual(state.open('aux','os:2:peca',{}), {})
})
