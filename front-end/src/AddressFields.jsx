import React, { useEffect, useId, useRef, useState } from 'react'
import { cepDigits, lookupCep } from './cep'

const fields = [
  ['cep', 'CEP', 'postal-code'], ['logradouro', 'Logradouro', 'address-line1'],
  ['numero', 'Número'], ['complemento', 'Complemento', 'address-line2'],
  ['bairro', 'Bairro'], ['cidade', 'Cidade', 'address-level2'], ['estado', 'Estado', 'address-level1'],
]

export default function AddressFields({ values, setValues, capitalized = false }) {
  const keyFor = key => capitalized ? key[0].toUpperCase() + key.slice(1) : key
  const [query, setQuery] = useState(null)
  const [message, setMessage] = useState('Informe o CEP para buscar o endereço ou preencha os campos manualmente.')
  const current = useRef({ values, setValues })
  current.current = { values, setValues }
  const hintId = useId()

  useEffect(() => {
    if (query === null) return
    const cepKey = capitalized ? 'Cep' : 'cep'
    if (cepDigits(query) !== cepDigits(current.current.values[cepKey])) return
    if (cepDigits(query).length !== 8) {
      setMessage('Informe um CEP com 8 dígitos ou preencha o endereço manualmente.')
      return
    }
    const controller = new AbortController()
    const snapshot = { ...current.current.values }
    let active = true
    let timeout
    const debounce = setTimeout(async () => {
      setMessage('Buscando endereço… Você pode continuar preenchendo os campos.')
      timeout = setTimeout(() => controller.abort(), 6000)
      try {
        const address = await lookupCep(query, { signal: controller.signal })
        if (!active) return
        current.current.setValues(previous => {
          if (cepDigits(previous[cepKey]) !== cepDigits(query)) return previous
          const next = { ...previous }
          for (const [key, value] of Object.entries(address)) {
            const field = capitalized ? key[0].toUpperCase() + key.slice(1) : key
            // Preserve manual edits made while the lookup was pending.
            if ((previous[field] ?? '') === (snapshot[field] ?? '')) next[field] = value
          }
          return next
        })
        setMessage('Consulta concluída. Confira o endereço e informe número, complemento e campos em branco.')
      } catch (error) {
        if (active) setMessage(error.name === 'AbortError'
          ? 'Consulta de CEP indisponível. Preencha o endereço manualmente.'
          : error.message.includes('CEP não encontrado') ? error.message : 'Consulta de CEP indisponível. Preencha o endereço manualmente.')
      } finally { clearTimeout(timeout) }
    }, 300)
    return () => { active = false; clearTimeout(debounce); clearTimeout(timeout); controller.abort() }
  }, [query, capitalized])

  return <>
    {fields.map(([key, label, autoComplete]) => <label className="field" key={key}>
      <span>{label}</span><input name={keyFor(key)} aria-label={label} value={values[keyFor(key)] ?? ''}
        required={key !== 'complemento'} type="text" autoComplete={autoComplete}
        inputMode={key === 'cep' ? 'numeric' : undefined} maxLength={key === 'cep' ? 9 : 100}
        aria-describedby={key === 'cep' ? hintId : undefined}
        onChange={event => {
          const value = event.target.value
          setValues(previous => ({ ...previous, [keyFor(key)]: value }))
          if (key === 'cep') setQuery(value)
        }} />
    </label>)}
    <p id={hintId} className="address-hint" role="status">{message}</p>
  </>
}
