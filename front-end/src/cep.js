export const cepDigits = value => String(value ?? '').replace(/\D/g, '')

export async function lookupCep(value, { signal, fetcher = fetch } = {}) {
  const cep = cepDigits(value)
  if (!/^\d{8}$/.test(cep)) throw new Error('Informe um CEP com 8 dígitos.')
  const response = await fetcher(`https://viacep.com.br/ws/${cep}/json/`, { signal })
  if (!response.ok) throw new Error('Consulta de CEP indisponível. Preencha o endereço manualmente.')
  const data = await response.json()
  if (!data || data.erro) throw new Error('CEP não encontrado. Confira o CEP ou preencha o endereço manualmente.')
  return Object.fromEntries(Object.entries({
    logradouro: data.logradouro, bairro: data.bairro, cidade: data.localidade, estado: data.uf,
  }).filter(([, value]) => typeof value === 'string' && value.trim()).map(([key, value]) => [key, value.trim()]))
}
