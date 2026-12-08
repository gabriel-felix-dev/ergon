import test from 'node:test'
import assert from 'node:assert/strict'
import { lookupCep } from '../src/cep.js'

test('consulta somente CEP completo, normaliza máscara e mapeia os campos do ViaCEP', async () => {
  let calls = 0
  const signal = new AbortController().signal
  const fetcher = async (url, options) => {
    calls++
    assert.equal(url, 'https://viacep.com.br/ws/01001000/json/')
    assert.equal(options.signal, signal)
    return { ok:true, json:async () => ({logradouro:'Praça da Sé',bairro:'Sé',localidade:'São Paulo',uf:'SP',complemento:'lado ímpar'}) }
  }
  await assert.rejects(lookupCep('123', {fetcher}), /8 dígitos/)
  assert.equal(calls, 0)
  assert.deepEqual(await lookupCep('01001-000', {fetcher, signal}), {logradouro:'Praça da Sé',bairro:'Sé',cidade:'São Paulo',estado:'SP'})
})

test('CEP inexistente e indisponibilidade permitem orientar preenchimento manual', async () => {
  for (const erro of [true, 'true']) {
    await assert.rejects(lookupCep('99999999', {fetcher:async () => ({ok:true,json:async () => ({erro})})}), /CEP não encontrado.*manualmente/)
  }
  await assert.rejects(lookupCep('01001000', {fetcher:async () => ({ok:false})}), /indisponível.*manualmente/)
})

test('CEP genérico limpa logradouro e bairro para preenchimento manual', async () => {
  assert.deepEqual(await lookupCep('01001000', {fetcher:async () => ({ok:true,json:async () => ({logradouro:'',bairro:null,localidade:' Natal ',uf:'RN'})})}), {logradouro:'',bairro:'',cidade:'Natal',estado:'RN'})
  await assert.rejects(lookupCep('01001000', {fetcher:async () => ({ok:true,json:async () => ({})})}), /indisponível.*manualmente/)
})
