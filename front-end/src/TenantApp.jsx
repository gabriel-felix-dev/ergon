import FilterField from './FilterField'
import ChangePassword from './ChangePassword'
import SubscriptionPlanPanel from './SubscriptionPlanPanel'
import Select from './Select'
import PeriodFilter from './PeriodFilter'
import React, { useEffect, useId, useMemo, useRef, useState } from 'react'
import { api } from './api'
import { createReadCache } from './readCache'
import { tenantPath, prefetchWhenIdle, readTtl } from './navigationReads'
import './tenant.css'
import NavIcon from './NavIcon'
import UserMenu from './UserMenu'
import AddressFields from './AddressFields'
import Modal from './Modal'
import useModalDrafts from './useModalDrafts'
import ActionButton from './ActionButton'
import RequestStatusMenu, { requestStatusTone } from './RequestStatusMenu'
import BillingStatus from './BillingStatus'

const OS_STATUS = ['Em aberto', 'Em andamento', 'Aguardando peças', 'Concluída', 'Cancelada', 'Paga']
const statusLabel = status => status === 'Concluída' ? 'Concluída - aguardando pagamento' : status
const dateLabel = value => value ? String(value).slice(0,10).split('-').reverse().join('/') : '—'
const messageDate = value => {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? String(value || '') : date.toLocaleString('pt-BR', {dateStyle:'short',timeStyle:'short'})
}
const waitingTime = value => {
  const minutes = Math.max(0,Math.floor((Date.now()-new Date(value).getTime())/60_000))
  if (!Number.isFinite(minutes) || minutes < 1) return 'há poucos instantes'
  if (minutes < 60) return `há ${minutes} min`
  const hours = Math.floor(minutes/60)
  if (hours < 24) return `há ${hours} h${minutes%60 ? ` e ${minutes%60} min`:''}`
  const days = Math.floor(hours/24)
  return `há ${days} ${days === 1 ? 'dia':'dias'}`
}
const REQUEST_STATUS = ['Em aberto', 'Em andamento', 'Concluída', 'Cancelada']
const DEVICE_TYPES = ['Celular', 'Computador', 'Notebook', 'Tablet', 'Impressora', 'Monitor', 'Televisão', 'Console', 'Smartwatch', 'Outro']
const closed = ['Concluída', 'Cancelada', 'Paga']
const today = () => new Date().toLocaleDateString('en-CA')
const money = value => Number(value || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const pieceSubtotal = piece => Math.round(Number(piece.ValorUnitario || 0) * 100) * Number(piece.Quantidade || 0) / 100
const piecesValue = (form, selected) => {
  const pieces = form.Pecas || []
  if (!pieces.length && !selected?.Pecas?.length) return form.ValorPeca ?? ''
  if (selected?.Pecas?.some(p => p.ValorUnitario === null) && pieces.some(p => p.ValorUnitario == null || p.ValorUnitario === '')) return selected.ValorPeca
  return pieces.reduce((total,piece) => total + Math.round(pieceSubtotal(piece) * 100), 0) / 100
}
const servicesValue = form => (form.Servicos || []).reduce((total,item)=>total+Math.round(Number(item.ValorUnitario || 0)*100),0)/100
const orderTotal = row => Number(row.ValorPeca || 0)+Number(row.ValorServico || 0)+Number(row.ValorMaoObra || 0)
const labels = {
  inicio: 'Início', os: 'Ordens de serviço', clientes: 'Clientes', dispositivos: 'Dispositivos',
  solicitacoes: 'Solicitações', pecas: 'Peças', fornecedores: 'Fornecedores', receitas: 'Receitas',
  despesas: 'Despesas', dashboard: 'Dashboard', relatorios: 'Relatórios', usuarios: 'Usuários',
  assistencia: 'Minha assistência', perfil: 'Meu perfil', senha:'Alterar senha', chat: 'Assistente',
  mensalidades: 'Financeiro',
  servicos: 'Serviços',
}
const fieldLabels = {
  Nome: 'Nome', Email: 'Email', Celular: 'Celular', Telefone: 'Telefone', Tipo: 'Tipo', Cpf: 'CPF',
  Marca: 'Marca', Modelo: 'Modelo', Quantidade: 'Quantidade', ValorUnitario: 'Preço unitário (R$)', IdFornecedor: 'Fornecedor', IdCliente: 'Cliente',
  IdDispositivo: 'Dispositivo', IdResponsavel: 'Responsável', Pecas: 'Peças',
  IdDestinatario: 'Destinatário', Diagnostico: 'Diagnóstico', ValorMaoObra: 'Mão de obra (R$)', ValorPeca: 'Total das peças (R$)',
  DataRecebimento: 'Recebimento', DataPrevista: 'Previsão de conclusão', DataConclusao: 'Conclusão', Status: 'Status', Assunto: 'Assunto',
  Descricao: 'Descrição', DescricaoPeca: 'Peça necessária', Valor: 'Valor (R$)', Data: 'Data',
  Servicos: 'Serviços', ValorServico: 'Total dos serviços (R$)',
  Logradouro: 'Logradouro', Numero: 'Número', Complemento: 'Complemento', Bairro: 'Bairro', Cep: 'CEP', Cidade: 'Cidade', Estado: 'Estado',
}
const fields = {
  servicos: ['Nome','Descricao','ValorUnitario'],
  clientes: ['Nome','Celular','Email'], dispositivos: ['IdCliente','Marca','Modelo','Tipo'],
  usuarios: ['Nome','Email','Celular','Tipo','Cpf'], pecas: ['Nome','Marca','Modelo','ValorUnitario','Quantidade','IdFornecedor'],
  fornecedores: ['Nome','Email','Telefone'], receitas: ['Nome','Descricao','Valor','Data'], despesas: ['Nome','Descricao','Valor','Data'],
  os: ['IdCliente','IdDispositivo','IdResponsavel','Diagnostico','Pecas','Servicos','ValorPeca','ValorServico','ValorMaoObra','DataRecebimento','DataPrevista','Status'],
  solicitacoes: ['Assunto','Descricao','DescricaoPeca','IdDestinatario','Status'],
}
const columns = {
  servicos: ['Nome','Descricao','ValorUnitario'],
  clientes: ['Nome','Email','Celular'], usuarios: ['Nome','Email','Tipo'], dispositivos: ['Marca','Modelo','Tipo','IdCliente'],
  pecas: ['Nome','Marca','Modelo','Quantidade','ValorUnitario'], fornecedores: ['Nome','Email','Telefone'],
  receitas: ['Nome','Valor','Data'], despesas: ['Nome','Valor','Data'], os: ['Id','IdCliente','IdResponsavel','Status','DataPrevista','DataConclusao'],
  solicitacoes: ['Id','Assunto','Status','IdAutor','IdDestinatario'],
}

function Choice({ label, value, options, onChange, optional = false, searchable = true, disabled = false }) {
  const [search, setSearch] = useState('')
  const id = useId()
  return <div className="field"><label htmlFor={id}>{label}</label>
    {searchable && options.length > 5 && <input aria-label={`Pesquisar ${label.toLowerCase()}`} placeholder="Pesquisar pelo nome…" value={search} onChange={e => setSearch(e.target.value)} />}
    <Select id={id} aria-label={label} value={value ?? ''} disabled={disabled} onChange={e => onChange(e.target.value)} required={!optional}>
      <option value="">{optional ? 'Nenhum / gerentes' : 'Selecione'}</option>
      {options.filter(o => String(o.value) === String(value) || o.label.toLowerCase().includes(search.toLowerCase())).map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
    </Select></div>
}

function Field({ name, value, onChange, optional = false, label, disabled = false }) {
  if (name === 'Tipo' || name === 'DispositivoTipo') {
    const types = value && !DEVICE_TYPES.includes(value) ? [...DEVICE_TYPES, value] : DEVICE_TYPES
    return <Choice label={label || 'Tipo'} value={value} onChange={onChange} optional={optional} searchable={false} options={types.map(type => ({ value:type, label:type }))} />
  }
  const type = name.includes('Email') ? 'email' : name.startsWith('Data') || name === 'Data' ? 'date' : ['Quantidade','Valor','ValorMaoObra','ValorPeca','ValorUnitario','ValorServico'].includes(name) ? 'number' : 'text'
  return <label className="field"><span>{label || fieldLabels[name] || name}</span>
    {['Diagnostico','Descricao','DescricaoPeca'].includes(name)
      ? <textarea aria-label={label || fieldLabels[name] || name} value={value ?? ''} onChange={e => onChange(e.target.value)} required={!optional} maxLength={4000} />
      : <input aria-label={label || fieldLabels[name] || name} type={type} disabled={disabled} value={value ?? ''} onChange={e => onChange(e.target.value)} required={!optional} min={type === 'number' ? 0 : undefined} step={name === 'Quantidade' ? 1 : type === 'number' ? '0.01' : undefined} maxLength={255} />}
  </label>
}

function csv(rows, name) {
  const clean = value => `"${String(value ?? '').replace(/^[=+@-]/, "'$&").replaceAll('"','""')}"`
  const keys = [...new Set(rows.flatMap(Object.keys))]
  const url = URL.createObjectURL(new Blob(['\ufeff' + [keys.map(clean).join(';'), ...rows.map(row => keys.map(k => clean(row[k])).join(';'))].join('\r\n')], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a'); link.href = url; link.download = `ergon-${name}.csv`; link.click(); URL.revokeObjectURL(url)
}

export default function TenantApp({ session, onLogout, onSession, onPasswordChanged }) {
  const user = session.usuario
  const manager = user.tipo === 'Gerente'
  const client = user.tipo === 'Cliente'
  const premium = user.categoria === 'Premium'
  const nav = client ? ['inicio','os','dispositivos'] : ['inicio','os','solicitacoes', ...(manager ? ['clientes'] : []), 'pecas','servicos', ...(manager && premium ? ['receitas','despesas','dashboard'] : []), ...(premium ? ['relatorios','chat'] : [])]
  const [view, setView] = useState('inicio')
  const navigationFilters = useRef({})
  const [rows, setRows] = useState([])
  const [summary, setSummary] = useState(null)
  const [options, setOptions] = useState({})
  const [devices, setDevices] = useState([])
  const [form, setForm] = useState({})
  const modalState = useModalDrafts(session.token)
  const modal = modalState.modal
  const [selected, setSelected] = useState(null)
  const [active, setActive] = useState('ativos')
  const [status, setStatus] = useState('todos')
  const [employee, setEmployee] = useState('')
  const [roleFilter, setRoleFilter] = useState('todos')
  const [search, setSearch] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [period, setPeriod] = useState(today().slice(0,7))
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [version, setVersion] = useState(0)
  const [messages, setMessages] = useState([{ role: 'assistant', text: 'Consulte ordens de serviço, solicitações e estoque. Gerentes também podem consultar o financeiro do mês.' }])
  const [question, setQuestion] = useState('')
  const [reply, setReply] = useState('')
  const [requestShortcut, setRequestShortcut] = useState(null)
  const replyEnd = useRef(null)
  const [newClient, setNewClient] = useState(false)
  const [newDevice, setNewDevice] = useState(false)
  const auxState = useModalDrafts(session.token)
  const auxModal = auxState.modal
  const [auxForm, setAuxForm] = useState({})
  const [profilePassword, setProfilePassword] = useState('')
  const cache = useMemo(() => createReadCache(), [session.token])
  const request = (path, config = {}) => api(`/operacao${path}`, { ...config, token: session.token })
  const refresh = () => { cache.invalidate(); setVersion(n => n + 1) }
  const modalKey = (kind, record) => `${view}:${record?.Id ?? 'new'}:${kind}`
  const snapshot = () => ({ form:{...form}, reply, newClient, newDevice, password:profilePassword })
  const openModal = (kind, record = null, values = {}) => {
    const draft = modalState.open(kind, modalKey(kind,record), {form:values, reply:'', newClient:false, newDevice:false, password:''})
    if (kind === 'delete-profile') { setProfilePassword(draft.password); return }
    setSelected(record); setForm(draft.form); setReply(draft.reply)
    setNewClient(draft.newClient); setNewDevice(draft.newDevice)
  }
  const closeModal = (ticket = modalState.ticket(), keepParent = false) => {
    if (!modalState.owns(ticket)) return
    if (ticket.kind === 'delete' && !keepParent) {
      modalState.drop(ticket.key.replace(/:delete$/, ':edit'))
      auxState.dropPrefix(ticket.key.replace(/:delete$/, ':'))
    }
    if (ticket.kind === 'edit') auxState.dropPrefix(ticket.key.replace(/:edit$/, ':'))
    if (!modalState.discard(ticket)) return
    if (ticket.kind !== 'delete-profile') setForm({})
    setSelected(null); setReply(''); setNewClient(false); setNewDevice(false); setProfilePassword('')
  }
  const suspendModal = () => modalState.suspend(snapshot())
  const openAux = kind => setAuxForm(auxState.open(kind, modalKey(kind,selected), {}))
  const closeAux = (ticket = auxState.ticket()) => { if (auxState.discard(ticket)) setAuxForm({}) }
  const confirmDelete = () => { modalState.suspend(snapshot()); openModal('delete',selected) }
  const cancelDelete = () => { const record = selected; closeModal(modalState.ticket(),true); openModal('edit',record,record) }
  const run = async (action, message = '') => {
    setBusy(true); setError(''); setNotice('')
    try { const result = await action(); setNotice(message); return result }
    catch (e) { setError(e.message); if (/Sessão inválida/.test(e.message)) onSession(null); return null }
    finally { setBusy(false) }
  }
  const savedFilters = next => ({active:'ativos',status:'todos',employee:'',roleFilter:'todos',page:1,searchTerm:'',search:'',...navigationFilters.current[next]})
  const go = (next, overrides = {}) => {
    navigationFilters.current[view] = {active,status,employee,roleFilter,page,searchTerm,search}
    if (next === view && !Object.keys(overrides).length) { closeModal(); return }
    const filters = {...savedFilters(next),...overrides}
    const path = tenantPath(next, {period,...filters}), cached = path && cache.peek(path)
    setView(next); setRows(Array.isArray(cached) ? cached:cached?.itens || []); setTotal(cached?.total || 0)
    setSummary(['inicio','dashboard'].includes(next) ? cached || null : null)
    closeAux(); closeModal(); setForm({}); setError(''); setNotice(''); setBusy(Boolean(path && !cached))
    setActive(filters.active); setStatus(filters.status); setEmployee(filters.employee); setRoleFilter(filters.roleFilter)
    setPage(filters.page); setSearchTerm(filters.searchTerm); setSearch(filters.search); setRequestShortcut(null)
  }
  const warm = next => {
    const path = tenantPath(next, {period,...savedFilters(next)})
    if (path) cache.read(path, () => request(path), readTtl(path)).catch(() => {})
  }
  const filterChange = (setter, value) => { setter(value); setPage(1) }
  useEffect(() => { setOptions({}); setDevices([]); setSelected(null); setProfilePassword('') }, [cache])
  const params = new URLSearchParams({ ativo: active, status, tipo: roleFilter, ...(employee ? (view === 'os' ? { responsavel: employee } : { usuario: employee }) : {}), mes: String(Number(period.slice(5))), ano: period.slice(0,4) })
  useEffect(() => {
    if (search.trim() === searchTerm) return
    const timer = setTimeout(() => { setSearchTerm(search.trim()); setPage(1) }, 250)
    return () => clearTimeout(timer)
  }, [search])
  useEffect(() => {
    const onFocus = () => { if (fields[view] || ['inicio','dashboard'].includes(view)) setVersion(n => n + 1) }
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [view])
  useEffect(() => {
    let current = true
    setError('')
    const path = tenantPath(view, {active, status, employee, roleFilter, period, page, searchTerm})
    if (!path) setBusy(false)
    if (path) {
      const apply = result => {
        if (view === 'mensalidades') setRows(result)
        else if (fields[view]) {
          setRows(result.itens); setTotal(result.total)
          if (page > 1 && !result.itens.length) setPage(Math.max(1, Math.ceil(result.total / 50)))
        }
        else if (['perfil','assistencia'].includes(view)) setForm(result)
        else setSummary(result)
      }
      const editingProfile = ['perfil','assistencia'].includes(view)
      const cached = editingProfile ? undefined : cache.peek(path)
      if (cached) apply(cached)
      else if (fields[view] || view === 'mensalidades') { setRows([]); setTotal(0) }
      setBusy(!cached)
      const loading = editingProfile ? request(path) : cache.read(path, () => request(path))
      loading.then(result => {
        if (current) apply(result)
      }).catch(e => { if (current) { setError(e.message); if (/Sessão inválida/.test(e.message)) onSession(null) } }).finally(() => { if (current) setBusy(false) })
    }
    return () => { current = false }
  }, [view, active, status, employee, roleFilter, period, page, searchTerm, version, cache])

  useEffect(() => {
    const current = tenantPath(view, {active, status, employee, roleFilter, period, page, searchTerm})
    if (busy || modal || !current || !cache.fresh(current) || ['perfil','assistencia'].includes(view)) return
    return prefetchWhenIdle(['/opcoes', ...nav.map(next => tenantPath(next, {period}))], {
      cache, load:request, onError:error => { if (/Sessão inválida/.test(error.message)) onSession(null) },
    })
  }, [cache, view, period, busy, modal, version, manager, client, premium, active, status, employee, roleFilter, page, searchTerm])

  useEffect(() => {
    let current = true
    if (['os','solicitacoes','pecas','servicos','dispositivos','relatorios'].includes(view)) {
      const cached = cache.peek('/opcoes')
      if (cached) setOptions(cached)
      cache.read('/opcoes', () => request('/opcoes'), 60_000).then(result => {
        if (current) setOptions(result)
      }).catch(e => { if (current) setError(e.message) })
    }
    return () => { current = false }
  }, [view, version, cache])

  useEffect(() => {
    let current = true
    setDevices([])
    if (view === 'os' && form.IdCliente && !newClient) request(`/dispositivos?cliente=${form.IdCliente}`).then(result => { if (current) setDevices(result) }).catch(e => { if (current) setError(e.message) })
    return () => { current = false }
  }, [view, form.IdCliente, newClient, version])

  useEffect(() => {
    if (!modal) return
    const previous = document.activeElement
    const activeDialog = () => [...document.querySelectorAll('.tenant-modal')].findLast(el => el.getAttribute('aria-modal') === 'true')
    const focusable = () => [...(activeDialog()?.querySelectorAll('button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex="0"]') || [])].filter(el => !el.closest('fieldset:disabled') && el.getClientRects().length)
    focusable()[0]?.focus()
    const keydown = event => {
      if (event.key === 'Escape' && !busy) { event.preventDefault(); if (auxModal) closeAux(); else closeModal() }
      if (event.key === 'Tab') {
        const items = focusable(), first = items[0], last = items.at(-1)
        if (event.shiftKey && (document.activeElement === first || !activeDialog()?.contains(document.activeElement))) { event.preventDefault(); last?.focus() }
        else if (!event.shiftKey && (document.activeElement === last || !activeDialog()?.contains(document.activeElement))) { event.preventDefault(); first?.focus() }
      }
    }
    document.addEventListener('keydown',keydown)
    return () => { document.removeEventListener('keydown',keydown); if (previous?.isConnected) previous.focus() }
  }, [modal, auxModal, busy])

  useEffect(() => {
    if (modal === 'replies') replyEnd.current?.scrollIntoView({block:'end'})
  }, [modal, selected?.Id, selected?.Respostas?.length])

  const change = (key, value) => setForm(old => ({ ...old, [key]: value }))
  const employeeLabel = employee => `${employee.Nome}${String(employee.Id) === String(user.id) ? ' (você)':''}`
  const withPiecePrices = pieces => {
    const original = selected?.Pecas || []
    const unchanged = pieces.length === original.length && pieces.every(piece => original.some(p => String(p.IdPeca) === String(piece.IdPeca) && Number(p.Quantidade) === Number(piece.Quantidade)))
    return pieces.map(piece => {
      const previous = original.find(p => String(p.IdPeca) === String(piece.IdPeca))
      const catalog = options.pecas?.find(p => String(p.Id) === String(piece.IdPeca))
      return {...piece,ValorUnitario:previous && (previous.ValorUnitario != null || unchanged) ? previous.ValorUnitario : catalog?.ValorUnitario ?? null}
    })
  }
  const changePiece = (index, values) => setForm(old => {
    const pieces = withPiecePrices(old.Pecas.map((piece,i) => i === index ? {...piece,...values}:piece))
    return {...old,Pecas:pieces,ValorPeca:pieces.some(piece => piece.IdPeca) ? old.ValorPeca:''}
  })
  const choiceOptions = key => {
    const name = { IdCliente:'clientes', IdResponsavel:'usuarios', IdDestinatario:'usuarios', IdFornecedor:'fornecedores', IdPeca:'pecas' }[key]
    if (key === 'Status') return (view === 'os' ? OS_STATUS.filter(s => s !== 'Paga' || selected?.Status === 'Paga') : REQUEST_STATUS).map(s => ({ value:s, label:view === 'os' ? statusLabel(s):s }))
    if (key === 'Tipo' && view === 'usuarios') return ['Gerente','Tecnico'].map(value => ({ value, label: value === 'Tecnico' ? 'Técnico' : value }))
    if (key === 'IdDispositivo') return devices.map(d => ({ value: d.Id, label: `${d.Marca} ${d.Modelo} · ${d.Tipo}` }))
    return (options[name] || []).map(o => ({ value:o.Id, label:`${name === 'usuarios' ? employeeLabel(o):o.Nome}${name === 'pecas' ? ` · ${o.Quantidade} em estoque` : ''}` }))
  }
  const renderRequestForm = (values, update, pieceRequest = false) => <div className="request-form">
    <Field name="Assunto" value={values.Assunto} onChange={value => update('Assunto',value)} />
    {!pieceRequest && (manager || selected) && <div className={`form-grid request-meta ${manager && selected ? '':'single'}`}>
      {manager && <Choice label="Destinatário" value={values.IdDestinatario} options={choiceOptions('IdDestinatario')} optional onChange={value => update('IdDestinatario',value)} />}
      {selected && <Choice label="Status" value={values.Status} options={REQUEST_STATUS.map(value => ({value,label:value}))} searchable={false} onChange={value => update('Status',value)} />}
    </div>}
    {(pieceRequest || selected?.DescricaoPeca) && <Field name="DescricaoPeca" value={values.DescricaoPeca} optional={!pieceRequest} onChange={value => update('DescricaoPeca',value)} />}
    <Field name="Descricao" value={values.Descricao} onChange={value => update('Descricao',value)} />
  </div>
  const renderFinancialForm = () => <div className="financial-form">
    {renderField('Nome')}
    <div className="form-grid">{['Valor','Data'].map(renderField)}</div>
    {renderField('Descricao')}
  </div>
  const renderField = key => {
    if (key === 'Servicos') return <div className="order-services" key={key}><h3>Serviços prestados</h3>{(form.Servicos || []).map((service,index)=><div className="order-service" key={index}>
      <Choice label={`Serviço ${index+1}`} value={service.IdServico} options={[
        ...(options.servicos || []).map(item=>({value:item.Id,label:item.Nome})),
        ...(!options.servicos?.some(item=>String(item.Id)===String(service.IdServico)) && service.IdServico ? [{value:service.IdServico,label:service.Nome || `Serviço #${service.IdServico}`}]:[]),
      ].filter(item=>String(item.value)===String(service.IdServico) || !form.Servicos.some(other=>String(other.IdServico)===String(item.value)))} onChange={value=>setForm(old=>({...old,Servicos:old.Servicos.map((item,i)=>i===index ? {...item,IdServico:value,ValorUnitario:selected?.Servicos?.find(original=>String(original.IdServico)===String(value))?.ValorUnitario ?? options.servicos?.find(catalog=>String(catalog.Id)===String(value))?.ValorUnitario ?? ''}:item)}))} />
      <label className="field"><span>Preço (R$)</span><input aria-label={`Preço do serviço ${index+1} (R$)`} type="number" step="0.01" readOnly value={service.ValorUnitario === '' || service.ValorUnitario == null ? '':Number(service.ValorUnitario).toFixed(2)} /></label><button type="button" className="button secondary" aria-label={`Remover serviço ${index+1}`} onClick={()=>change('Servicos',form.Servicos.filter((_,i)=>i!==index))}>Remover</button>
    </div>)}<div className="order-piece-actions"><button type="button" className="button secondary" onClick={()=>change('Servicos',[...(form.Servicos || []),{IdServico:'',ValorUnitario:''}])}>Adicionar serviço</button></div></div>
    if (view === 'os' && key === 'ValorServico') return <label className="field" key={key}><span>{fieldLabels[key]}</span><input aria-label={fieldLabels[key]} type="number" step="0.01" readOnly value={servicesValue(form).toFixed(2)} /></label>
    if (view === 'servicos' && key === 'ValorUnitario') return <Field key={key} name={key} label="Preço (R$)" value={form[key]} onChange={value=>change(key,value)} />
    if (key === 'Pecas') return <div className="order-pieces" key={key}><h3>Peças utilizadas</h3>{(form.Pecas || []).map((piece,index) => <div className="order-piece" key={index}>
      <Choice label={`Peça ${index + 1}`} value={piece.IdPeca} options={[
        ...(options.pecas || []).map(p => ({value:p.Id,label:`${p.Nome} · ${p.Quantidade} em estoque${p.ValorUnitario == null ? ' · preço não cadastrado':''}`})),
        ...(!options.pecas?.some(p => String(p.Id) === String(piece.IdPeca)) && piece.IdPeca ? [{value:piece.IdPeca,label:piece.Nome || `Peça #${piece.IdPeca} (inativa)`}] : []),
      ].filter(p => String(p.value) === String(piece.IdPeca) || !form.Pecas.some(other => String(other.IdPeca) === String(p.value)))} onChange={value => changePiece(index,{IdPeca:value})} />
      <label className="field"><span>Quantidade</span><input aria-label={`Quantidade da peça ${index + 1}`} type="number" min="1" max="2147483647" step="1" required value={piece.Quantidade} onChange={e => changePiece(index,{Quantidade:e.target.value})} /></label>
      <label className="field"><span>Preço unitário (R$)</span><input aria-label={`Preço unitário da peça ${index + 1} (R$)`} type="number" step="0.01" readOnly value={piece.ValorUnitario ?? ''} /></label>
      <button type="button" className="button secondary" aria-label={`Remover peça ${index + 1}`} onClick={() => setForm(old => { const pieces = withPiecePrices(old.Pecas.filter((_,i) => i !== index)); return {...old,Pecas:pieces,ValorPeca:pieces.some(p => p.IdPeca) ? old.ValorPeca:''} })}>Remover</button>
      <p className="order-piece-subtotal">{piece.ValorUnitario == null || piece.ValorUnitario === '' ? (piece.IdPeca ? 'Preço não informado. Confira o cadastro da peça.':'Selecione a peça para preencher o preço automaticamente.') : <>Subtotal: <strong>{money(pieceSubtotal(piece))}</strong></>}</p>
    </div>)}<div className="order-piece-actions"><button type="button" className="button secondary" onClick={() => change('Pecas',withPiecePrices([...(form.Pecas || []),{IdPeca:'',Quantidade:1,ValorUnitario:null}]))}>Adicionar peça</button><button type="button" className="text-button" onClick={() => openAux('solicitacoes')}>Solicitar peça aos gerentes</button></div></div>
    if (view === 'os' && key === 'ValorPeca') return <label className="field" key={key}><span>{fieldLabels[key]}</span><input type="number" step="0.01" readOnly value={piecesValue(form,selected)} /></label>
    if (view === 'solicitacoes' && key === 'Status' && !selected) return null
    if (view === 'solicitacoes' && key === 'DescricaoPeca' && !selected?.DescricaoPeca) return null
    if (key === 'IdFornecedor' && (!premium || !manager)) return null
    if (key === 'IdResponsavel' && !manager) return null
    if (key === 'IdDestinatario' && !manager) return null
    const optional = ['Descricao','DescricaoPeca','IdFornecedor','IdDestinatario','Complemento'].includes(key) || key === 'Cpf' && form.Tipo !== 'Gerente' || view === 'os' && ['ValorMaoObra','ValorPeca'].includes(key)
    if (key.startsWith('Id') || key === 'Status' || key === 'Tipo' && view === 'usuarios') return <div key={key}>
      <Choice label={fieldLabels[key]} value={form[key]} options={choiceOptions(key)} searchable={!['Status','Tipo'].includes(key)} disabled={key === 'Status' && paidOrder} optional={optional} onChange={v => { change(key,v); if (key === 'IdCliente') change('IdDispositivo','') }} />
      {key === 'IdFornecedor' && <button type="button" className="text-button" onClick={() => openAux('fornecedores')}>Cadastrar fornecedor</button>}
    </div>
    return <Field key={key} name={key} value={form[key]} optional={optional} disabled={view === 'os' && key === 'ValorPeca' && !form.Pecas?.some(p => p.IdPeca)} onChange={v => change(key,v)} />
  }
  const renderOrderForm = () => <div className="order-form">
    <section className="order-form-section">
      <h3>{selected ? 'Cliente e dispositivo':'Cliente'}</h3>
      {!selected && <label className="tenant-check"><input type="checkbox" checked={!newClient} onChange={e => { setNewClient(!e.target.checked); change('IdCliente',''); change('IdDispositivo','') }} />Cliente já cadastrado</label>}
      <div className="form-grid">{!selected && newClient
        ? ['ClienteNome','ClienteEmail','ClienteConfirmacaoEmail','ClienteCelular'].map((key,i) => <Field key={key} name={key} label={['Nome','Email','Confirme o email','Celular'][i]} value={form[key]} onChange={v => change(key,v)} />)
        : <>{renderField('IdCliente')}{selected && renderField('IdDispositivo')}</>}</div>
      {!selected && <><h4>Dispositivo</h4>{!newClient && <label className="tenant-check"><input type="checkbox" checked={!newDevice} onChange={e => { setNewDevice(!e.target.checked); change('IdDispositivo','') }} />Dispositivo já cadastrado</label>}<div className="form-grid">{newClient || newDevice
        ? ['DispositivoMarca','DispositivoModelo','DispositivoTipo'].map((key,i) => <Field key={key} name={key} label={['Marca','Modelo','Tipo'][i]} value={form[key]} onChange={v => change(key,v)} />)
        : renderField('IdDispositivo')}</div></>}
    </section>
    <section className="order-form-section">
      <h3>Ordem de serviço</h3>
      {(manager || selected) && <div className="form-grid">{renderField('IdResponsavel')}{selected && renderField('Status')}</div>}
      {renderField('Diagnostico')}
    </section>
    <section className="order-form-section">
      {renderField('Pecas')}
      {selected?.Pecas?.some(piece => piece.ValorUnitario === null) && <p className="helper">Os preços unitários antigos não foram registrados. O total anterior de {money(selected.ValorPeca)} será mantido. Ao alterar peças ou quantidades, os preços pendentes serão preenchidos pelo cadastro das peças.</p>}
      {selected && !selected.Pecas?.length && Number(selected.ValorPeca) > 0 && <p className="helper">Total anterior: {money(selected.ValorPeca)}. Ao adicionar peças, inclua todos os itens cobrados: o total será substituído pela soma dos seus preços e quantidades.</p>}
    </section>
    <section className="order-form-section">{renderField('Servicos')}</section>
    <section className="order-form-section"><h3>Valores da OS</h3><div className="form-grid order-values">{['ValorPeca','ValorServico','ValorMaoObra'].map(renderField)}</div>
      {paidOrder && <><div className="form-grid"><label className="field"><span>Valor pago (R$)</span><input aria-label="Valor pago (R$)" type="number" step="0.01" readOnly value={selected.Pagamento?.Valor ?? ''} /></label><label className="field"><span>Total atual (R$)</span><input aria-label="Total atual (R$)" type="number" step="0.01" readOnly value={(currentOrderCents/100).toFixed(2)} /></label></div><p className={`helper ${paidAmountsMatch ? '':'paid-order-mismatch'}`} role="status">{paidAmountsMatch ? 'O total confere com o valor já pago.':`O total de peças, serviços e mão de obra deve ser igual ao valor já pago: ${money(selected.Pagamento?.Valor)}.`}</p></>}
      {!paidOrder && <label className="field"><span>Total da OS (R$)</span><input aria-label="Total da OS (R$)" type="number" step="0.01" readOnly value={(currentOrderCents/100).toFixed(2)} /></label>}
    </section>
    <section className="order-form-section">
      <h3>Prazos</h3>
      <div className={`form-grid ${selected ? 'order-dates':''}`}>{['DataRecebimento','DataPrevista'].map(renderField)}{selected && (paidOrder && manager ? <Field name="DataConclusao" label="Conclusão" value={form.DataConclusao} optional onChange={value => change('DataConclusao',value)} /> : <label className="field"><span>Conclusão</span><input type="text" readOnly value={dateLabel(selected.DataConclusao)} /></label>)}</div>
    </section>
  </div>
  const openNew = () => {
    openModal('edit',null,{ Status:'Em aberto', ValorMaoObra:'', ValorPeca:'', ValorUnitario:'', Pecas:[], Servicos:[], Quantidade:'0', Data:today(), DataRecebimento:today(), DataPrevista:today(), IdCliente: client ? options.clientes?.[0]?.Id : '', IdResponsavel: manager && options.usuarios?.length === 1 ? user.id : '' })
  }
  useEffect(() => {
    if (view === 'solicitacoes' && requestShortcut === 'create' && !busy) {
      setRequestShortcut(null)
      openNew()
    }
  }, [view,requestShortcut,busy])
  const open = async row => {
    const detail = await run(() => request(`/${view}/${row.Id}`))
    if (detail) openModal('edit',detail,detail)
  }
  const save = async event => {
    event.preventDefault()
    if (paidOrder && !paidAmountsMatch) { setError('Ajuste os valores da OS para que o total seja igual ao valor já pago.'); return }
    const ticket = modalState.ticket()
    const payload = { ...form }
    if (view === 'os') {
      payload.ValorPeca = piecesValue(form,selected)
      payload.Servicos = (form.Servicos || []).map(({IdServico})=>({IdServico}))
      payload.Pecas = (form.Pecas || []).map(({IdPeca,Quantidade}) => ({IdPeca,Quantidade}))
    }
    if (view === 'solicitacoes' && !selected) delete payload.Status
    if (view === 'clientes' && !selected) Object.assign(payload, { nome:form.Nome, email:form.Email, confirmacaoEmail:form.ConfirmacaoEmail, celular:form.Celular })
    if (view === 'os' && !selected) {
      if (newClient) {
        payload.IdCliente = null
        payload.cliente = { nome:form.ClienteNome, email:form.ClienteEmail, confirmacaoEmail:form.ClienteConfirmacaoEmail, celular:form.ClienteCelular }
      }
      if (newDevice || newClient) { payload.IdDispositivo = null; payload.dispositivo = { marca:form.DispositivoMarca, modelo:form.DispositivoModelo, tipo:form.DispositivoTipo } }
    }
    const result = await run(() => request(`/${view}${selected ? `/${selected.Id}` : ''}`, { method:selected ? 'PUT':'POST', data:payload }), 'Registro salvo.')
    if (result) { closeModal(ticket); refresh() }
  }
  const deactivate = async () => {
    const ticket = modalState.ticket()
    const result = await run(() => request(`/${view}/${selected.Id}`, { method:'DELETE' }), 'Registro desativado; histórico preservado.')
    if (result) { closeModal(ticket); refresh() }
  }
  const saveProfile = async event => {
    event.preventDefault()
    const result = await run(() => request(`/${view}`, { method:'PUT', data:form }), 'Dados atualizados.')
    if (result) {
      if (view === 'perfil') { onSession({ ...session, usuario:{ ...user, nome:form.Nome, email:client ? user.email : form.Email, celular:form.Celular } }); setNotice(result.mensagem) }
      refresh()
    }
  }
  const doReply = async () => {
    const ticket = modalState.ticket(), id = selected.Id
    const result = await run(() => request(`/solicitacoes/${id}/respostas`, { method:'POST', data:{ mensagem:reply } }), 'Resposta enviada.')
    if (result) {
      refresh()
      modalState.update(ticket, draft => ({...draft,reply:''}))
      if (modalState.ticket() === ticket) {
        setReply('')
        const detail = await run(() => request(`/solicitacoes/${id}`))
        if (detail && modalState.ticket() === ticket) setSelected(detail)
      }
    }
  }
  const paySubscription = async event => {
    event.preventDefault()
    const ticket = modalState.ticket()
    const result = await run(() => request(`/mensalidades/${selected.Id}/pagamento`,{method:'PUT',data:{dataPagamento:form.dataPagamento}}),'Pagamento da mensalidade registrado.')
    if (result) { closeModal(ticket); refresh() }
  }
  const invite = async event => {
    event.preventDefault()
    const ticket = modalState.ticket()
    const result = await run(() => request('/convites', { method:'POST', data:{ email:form.email, tipo:form.tipo } }), 'Convite enviado por email.')
    if (result) closeModal(ticket)
  }
  const saveAux = async event => {
    event.preventDefault()
    const ticket = auxState.ticket(), parent = modalState.ticket()
    const result = await run(() => request(`/${auxModal}`, { method:'POST', data:auxForm }), auxModal === 'solicitacoes' ? 'Solicitação enviada. Continue preenchendo a OS.':'Fornecedor cadastrado.')
    if (result) {
      refresh()
      if (auxModal === 'fornecedores') {
        setOptions(old => ({ ...old, fornecedores:[...(old.fornecedores || []),result] }))
        if (modalState.ticket() === parent) change('IdFornecedor',result.Id)
        else modalState.update(parent, draft => ({...draft, form:{...draft.form,IdFornecedor:result.Id}}))
      }
      closeAux(ticket)
    }
  }
  const pay = async event => {
    event.preventDefault()
    const ticket = modalState.ticket()
    const result = await run(() => request(`/os/${selected.Id}/pagamento`, { method:'POST', data:form }), 'Pagamento registrado e receita gerada.')
    if (result) { closeModal(ticket); refresh() }
  }
  const openPayment = async row => {
    const detail = await run(() => request(`/os/${row.Id}`))
    if (detail) openModal('pay',detail,{data:today(),forma:'Pix'})
  }
  const openAttendance = async row => {
    const detail = await run(() => request(`/os/${row.Id}`))
    if (detail) openModal('attendance',detail)
  }
  const openReplies = async row => {
    const detail = await run(() => request(`/solicitacoes/${row.Id}`))
    if (detail) openModal('replies',detail,{Status:detail.Status})
  }
  const changeRequestStatus = async value => {
    const ticket = modalState.ticket(), id = selected.Id
    const detail = await run(() => request(`/solicitacoes/${id}`, {method:'PUT',data:{Status:value}}), 'Status da solicitação atualizado.')
    if (detail) {
      refresh()
      if (modalState.ticket() === ticket) { setSelected(old => ({...old,...detail})); change('Status',detail.Status) }
    }
  }
  const openReminder = async row => {
    const preview = await run(() => request(`/clientes/${row.Id}/lembrete`))
    if (preview) openModal('reminder',{...row,...preview})
  }
  const sendReminder = async event => {
    event.preventDefault()
    const ticket = modalState.ticket()
    const result = await run(() => request(`/clientes/${selected.Id}/lembrete`, {method:'POST',data:{osIds:selected.ordens.map(order => order.Id)}}), 'Lembrete enviado por email.')
    if (result) { closeModal(ticket); refresh() }
  }
  const ask = async event => {
    event.preventDefault()
    if (!question.trim()) return
    const text = question; setQuestion(''); setMessages(old => [...old, { role:'user',text }])
    const result = await run(() => request('/chat', { method:'POST', data:{ mensagem:text } }))
    if (result) setMessages(old => [...old, { role:'assistant', text:result.resposta, suggestions:result.sugestoes, source:`${result.modo === 'ia' ? 'IA com dados autorizados':result.modo === 'orientacao' ? 'Ajuda do Ergon':'Consulta direta aos dados'} · ${result.fonte}` }])
  }
  const exportReport = async (resource, format) => {
    await run(async () => {
      const filters = new URLSearchParams(params); filters.set('status','todos')
      const result = await request(`/relatorios/${resource}?${filters}`)
      if (!result.length) { setNotice('Não há registros para exportar.'); return }
      if (format === 'csv') csv(result,resource)
      else {
        const { downloadReportPdf } = await import('./reportPdf')
        downloadReportPdf(resource,result,{company:user.assistencia,period,references:options})
      }
    })
  }
  const referenceLabel = (key, value) => {
    if (view === 'os' && key === 'Status') return statusLabel(value)
    if (key.startsWith('Data')) return dateLabel(value)
    const source = { IdCliente:'clientes', IdResponsavel:'usuarios', IdDestinatario:'usuarios', IdAutor:'usuarios' }[key]
    return source ? options[source]?.find(o => o.Id === value)?.Nome || (value ? `#${value}` : 'Gerentes') : key.startsWith('Valor') ? (value == null ? 'Não informado':money(value)) : String(value ?? '—')
  }
  const paidOrder = view === 'os' && selected?.Status === 'Paga'
  const currentOrderCents = Math.round(Number(piecesValue(form,selected) || 0)*100) + Math.round(Number(form.ValorMaoObra || 0)*100) + Math.round(servicesValue(form)*100)
  const paidAmountsMatch = !paidOrder || Boolean(selected.Pagamento && currentOrderCents === Math.round(Number(selected.Pagamento.Valor)*100))
  const editable = selected?.Ativo !== false && !(view === 'os' && (client || paidOrder && !manager)) && !(view === 'solicitacoes' && selected && !manager && selected.IdAutor !== user.id) && !(view === 'receitas' && selected?.IdOrdemServico) && !(view === 'servicos' && !manager)
  const canChangeRequestStatus = selected?.Ativo && (manager || selected?.IdAutor === user.id)
  const statusTotal = Object.values(summary?.porStatus || {}).reduce((total,value) => total + Number(value),0)
  const canReply = selected?.Ativo && !['Concluída','Cancelada'].includes(selected.Status)
  const canCreate = view !== 'usuarios' && !(client && view === 'os') && !(['pecas','servicos'].includes(view) && !manager)
  const filtered = rows
  const workloadTotal = (summary?.porResponsavel || []).reduce((total,row) => total + Number(row.Quantidade),0)
  const periodNavigator = <PeriodFilter value={period} onChange={value=>filterChange(setPeriod,value)} />
  const liveRequests = useRef(null)
  liveRequests.current = {view,modal,busy,id:selected?.Id,ticket:modalState.ticket(),path:tenantPath(view,{active,status,employee,roleFilter,period,page,searchTerm})}
  useEffect(() => {
    if (client) return
    let stopped=false,running=false,timer,controller,seen=null,delay=1500
    const schedule = () => { if (!stopped) timer=setTimeout(sync,delay) }
    const sync = async () => {
      if (stopped || running) return
      const state=liveRequests.current
      if (document.hidden || state.busy || !['inicio','solicitacoes'].includes(state.view)) { schedule(); return }
      running=true;controller=new AbortController()
      try {
        const revision=await request('/solicitacoes/sincronizacao',{signal:controller.signal})
        if (stopped) return
        if (revision.versao !== seen) {
          if (liveRequests.current.busy) return
          const target=liveRequests.current
          if (!['inicio','solicitacoes'].includes(target.view)) return
          cache.invalidate()
          const tasks=[cache.read(target.path,()=>request(target.path,{signal:controller.signal}))]
          if (target.modal === 'replies') tasks.push(request(`/solicitacoes/${target.id}`,{signal:controller.signal}))
          const results=await Promise.allSettled(tasks)
          if (stopped || liveRequests.current.busy || liveRequests.current.path !== target.path) return
          if (results[0].status === 'rejected') throw results[0].reason
          if (target.view === 'inicio') setSummary(results[0].value)
          else { setRows(results[0].value.itens);setTotal(results[0].value.total) }
          if (results[1] && modalState.ticket() === target.ticket) {
            if (results[1].status === 'fulfilled') setSelected(results[1].value)
            else if (/não encontrad|não permitido|restrito/.test(results[1].reason?.message || '')) {
              closeModal(target.ticket);setNotice('Esta solicitação não está mais disponível para consulta.')
            } else throw results[1].reason
          }
          seen=revision.versao
        }
        delay=1500
      } catch (error) {
        if (!stopped && /Sessão inválida|não autenticado/.test(error.message)) onSession(null)
        delay=Math.min(delay*2,30000)
      } finally { running=false;schedule() }
    }
    const resume = () => { clearTimeout(timer);if (!running) sync() }
    document.addEventListener('visibilitychange',resume)
    window.addEventListener('focus',resume)
    window.addEventListener('online',resume)
    sync()
    return () => { stopped=true;clearTimeout(timer);controller?.abort();document.removeEventListener('visibilitychange',resume);window.removeEventListener('focus',resume);window.removeEventListener('online',resume) }
  }, [cache,client])

  return <div className="app-shell tenant-shell">
    <aside className="sidebar"><button className="brand brand-button" onClick={() => go('inicio')}><span className="brand-symbol">E</span><span>ergon<span className="brand-dot">.</span></span></button><nav aria-label="Navegação da assistência">{nav.map(key => <button key={key} className={`nav-item ${view === key ? 'active':''}`} onPointerEnter={() => warm(key)} onFocus={() => warm(key)} onClick={() => go(key)}><span className="nav-icon"><NavIcon name={key} /></span>{labels[key]}</button>)}</nav><div className="sidebar-spacer" /><div className="sidebar-foot"><div><strong>{user.assistencia}</strong><small>{premium ? 'Premium':'Básico'} · {user.tipo === 'Tecnico' ? 'Técnico':user.tipo}</small></div></div></aside>
    <div className="workspace"><header className="topbar"><div className="topbar-info">{user.assistencia}<span className="topbar-divider">/</span><strong>{labels[view]}</strong></div><div className="user-menu"><UserMenu name={user.nome} description={user.tipo === 'Tecnico' ? 'Técnico':user.tipo} compact={!manager}><button onClick={() => go('perfil')}>Alterar dados</button><button onClick={() => go('senha')}>Alterar senha</button>{manager && <><button onClick={() => go('usuarios')}>Usuários</button><button onClick={() => go('assistencia')}>Minha assistência</button><button onClick={() => go('mensalidades')}>Financeiro</button></>}<button onClick={onLogout}>Sair</button></UserMenu></div></header>
      <main className="content" data-view={view} aria-busy={busy}><div className="page-heading"><div><div className="eyebrow">{client ? 'ÁREA DO CLIENTE':'GESTÃO DA ASSISTÊNCIA'}</div><h1>{labels[view]}</h1><p>{client ? 'Acompanhe seus dispositivos e atendimentos.':'Acompanhe os dados e a operação da sua assistência.'}</p></div>
        {fields[view] && <div className="actions"><button className="button secondary" disabled={busy} onClick={refresh}>Atualizar</button>{view === 'pecas' && manager && premium && <button className="button secondary" onClick={() => go('fornecedores')}>Fornecedores</button>}{view === 'usuarios' ? <button className="button primary" onClick={() => openModal('invite')}>Convidar usuários</button> : canCreate && <button className="button primary" onClick={openNew}>{view === 'os' ? 'Gerar OS':view === 'solicitacoes' ? 'Nova solicitação':'Cadastrar'}</button>}</div>}
      </div>
      {error && <div className="alert error" role="alert">{error}<button onClick={() => setError('')}>×</button></div>}{notice && <div className="alert success" role="status">{notice}</div>}
      {busy && <p role="status">Carregando…</p>}
      {view === 'inicio' && summary && (client ? <><div className="metrics"><div className="metric"><span>OS EM ABERTO</span><strong>{summary.osAbertas}</strong></div><div className="metric"><span>DISPOSITIVOS</span><strong>{summary.dispositivos}</strong></div></div><div className="split"><section className="panel"><h2>Seus atendimentos</h2><button className="button primary" onClick={() => go('os')}>Acessar ordens de serviço</button></section><section className="panel"><h2>Seus dispositivos</h2><p>Consulte ou cadastre seus dispositivos.</p><button className="button secondary" onClick={() => go('dispositivos')}>Acessar</button></section></div></> : <>
        <div className="home-panels">
          <section className="panel home-panel" aria-label="Resumo de ordens de serviço"><h2>Ordens de serviço</h2>
            <div className="home-panel-content">{!manager && <p className="home-caption">Em aberto sob sua responsabilidade</p>}
              {manager ? <div><ul className="home-workload">{summary.porResponsavel?.map(row => <li key={row.Id}><button type="button" className="home-employee-link" onClick={() => go('os',{employee:String(row.Id),status:'abertas',active:'ativos',page:1,search:'',searchTerm:''})}>{employeeLabel(row)}</button><div className="home-workload-bar" role="meter" aria-label={`OS de ${employeeLabel(row)}`} aria-valuemin={0} aria-valuemax={Math.max(1,...summary.porResponsavel.map(item => item.Quantidade))} aria-valuenow={row.Quantidade}><span style={{width:`${row.Quantidade / Math.max(1,...summary.porResponsavel.map(item => item.Quantidade)) * 100}%`}} /></div><strong>{row.Quantidade}</strong></li>)}</ul><div className="home-workload-total"><strong>Total</strong><strong>{workloadTotal}</strong></div></div> : <strong className="home-count">{summary.osAbertas}</strong>}
            </div>
            <button className="button primary" aria-label="Acessar ordens de serviço" onClick={() => go('os')}>Acessar</button>
          </section>
          <section className="panel home-panel home-request-panel" aria-label="Resumo de solicitações"><h2>Solicitações</h2>
            <div className="home-panel-content">
              <dl className="home-request-counts"><div><dt>Novas</dt><dd>{summary.novasSolicitacoes}</dd></div><div><dt>Atualizações</dt><dd>{summary.atualizadasSolicitacoes}</dd></div></dl>
              <section className={`home-request-attention ${summary.aguardandoResposta ? 'pending':''}`} aria-label="Aguardando sua resposta"><h3>Aguardando sua resposta <span className="badge muted">{summary.aguardandoResposta || 0}</span></h3>
                {summary.proximaResposta ? <button type="button" className="home-request-link" disabled={busy} onClick={() => openReplies(summary.proximaResposta)}><strong>#{summary.proximaResposta.Id} · {summary.proximaResposta.Assunto}</strong><span>Mais antiga · <time dateTime={summary.proximaResposta.AguardandoDesde} title={messageDate(summary.proximaResposta.AguardandoDesde)}>{waitingTime(summary.proximaResposta.AguardandoDesde)}</time></span></button> : <p>Você está em dia com as respostas.</p>}
              </section>
              <section className="home-request-recent" aria-label="Solicitações mais recentes"><h3>Mais recentes</h3>
                {summary.solicitacoesRecentes?.length ? <ul>{summary.solicitacoesRecentes.map(item => <li key={item.Id}><button type="button" className="home-request-link" disabled={busy} onClick={() => openReplies(item)}><span className="home-request-title"><strong>#{item.Id} · {item.Assunto}</strong><span className="badge muted">{item.Status}</span></span><span>{item.Autor}{String(item.IdAutor) === String(user.id) ? ' (você)':''} · {messageDate(item.CriadoEm)}</span>{item.AguardaResposta && <small className="home-request-awaiting">Aguardando sua resposta</small>}</button></li>)}</ul> : <p>Nenhuma solicitação por enquanto.</p>}
              </section>
            </div>
            <div className="home-request-actions"><button className="button primary" disabled={busy} onClick={() => { go('solicitacoes'); setRequestShortcut('create') }}>Nova solicitação</button><button className="button secondary" disabled={busy} onClick={() => go('solicitacoes',{status:'abertas'})}>Ver pendentes</button></div>
          </section>
        </div>
      </>)}
      {fields[view] && <section className="panel"><div className="panel-head"><h2>{total} registro(s)</h2><div className="filters tenant-filters"><FilterField label="Pesquisa" size="search"><input aria-label="Pesquisar registros" placeholder="Pesquisar…" value={search} onChange={e => setSearch(e.target.value)} /></FilterField><FilterField label="Situação" size="compact"><Select aria-label="Situação" value={active} onChange={e => filterChange(setActive,e.target.value)}><option value="ativos">Ativos</option><option value="inativos">Inativos</option><option value="todos">Todos</option></Select></FilterField>{['os','solicitacoes'].includes(view) && <FilterField label="Status" size="status"><Select aria-label="Status" value={status} onChange={e => filterChange(setStatus,e.target.value)}><option value="todos">Todos os status</option><option value="abertas">Pendentes</option>{(view === 'os' ? OS_STATUS:REQUEST_STATUS).map(s => <option key={s} value={s}>{view === 'os' ? statusLabel(s):s}</option>)}</Select></FilterField>}{['os','solicitacoes'].includes(view) && manager && <FilterField label={view === 'os' ? 'Responsável':'Funcionário'} size="person"><Select aria-label={view === 'os' ? 'Filtrar por usuário responsável':'Filtrar por funcionário'} value={employee} onChange={e => filterChange(setEmployee,e.target.value)}><option value="">{view === 'os' ? 'Todos os responsáveis':'Todos os funcionários'}</option>{options.usuarios?.map(u => <option key={u.Id} value={u.Id}>{employeeLabel(u)}</option>)}</Select></FilterField>}{view === 'usuarios' && <FilterField label="Tipo de funcionário" size="compact"><Select aria-label="Tipo de funcionário" value={roleFilter} onChange={e => filterChange(setRoleFilter,e.target.value)}><option value="todos">Todos os tipos</option><option value="Gerente">Gerentes</option><option value="Tecnico">Técnicos</option></Select></FilterField>}{['receitas','despesas'].includes(view) && periodNavigator}</div></div><div className="table-wrap"><table><thead><tr>{columns[view].map(key => <th key={key}>{fieldLabels[key] || (key === 'Id' ? 'Número':key === 'IdAutor' ? 'Autor':key)}</th>)}<th>Situação</th><th>Ações</th></tr></thead><tbody>{filtered.map(row => <tr key={row.Id} className={view === 'solicitacoes' ? row.Nova ? 'request-row-new':row.Atualizada ? 'request-row-updated':'':''} onClick={() => open(row)}>{columns[view].map(key => <td key={key}>{view === 'clientes' && key === 'Nome' ? <button type="button" className="text-button" onClick={event => { event.stopPropagation(); open(row) }}>{row.Nome}</button> : view === 'solicitacoes' && key === 'Assunto' ? <div className="request-list-subject"><span>{referenceLabel(key,row[key])}</span>{(row.Nova || row.Atualizada) && <span className={`badge ${row.Nova ? 'good':'muted'}`}>{row.Nova ? 'Nova':'Atualizada'}</span>}</div>:referenceLabel(key,row[key])}</td>)}<td><span className={`badge ${row.Ativo ? 'good':'muted'}`}>{row.Ativo ? 'Ativo':'Inativo'}</span></td><td><div className="row-actions">{view !== 'clientes' && <ActionButton label="Ver detalhes" onClick={() => open(row)} />}{view === 'clientes' && <ActionButton label="Enviar lembrete de pagamento" icon="email" disabled={busy || !row.Ativo || !row.OsAguardandoPagamento} title={row.OsAguardandoPagamento ? `Enviar um email com ${row.OsAguardandoPagamento} OS(s) concluída(s) aguardando pagamento`:'Disponível para clientes com OS concluída aguardando pagamento'} onClick={() => openReminder(row)} />}{view === 'solicitacoes' && <ActionButton label="Ver respostas" icon="chat" onClick={() => openReplies(row)} />}{view === 'os' && <ActionButton label="Dados do atendimento" icon="attendance" onClick={() => openAttendance(row)} />}{view === 'os' && !client && row.Status !== 'Paga' && row.Ativo && <ActionButton label="Registrar pagamento" icon="payment" disabled={busy || row.Status !== 'Concluída'} title={row.Status !== 'Concluída' ? 'Conclua a OS para registrar o pagamento' : 'Registrar pagamento da OS'} onClick={() => openPayment(row)} />}</div></td></tr>)}</tbody></table></div>{!filtered.length && !busy && <div className="empty"><strong>Nenhum registro encontrado</strong><p>Cadastre um registro ou ajuste os filtros.</p></div>}<nav className="tenant-pagination" aria-label="Paginação"><button className="button secondary" disabled={busy || page <= 1} onClick={() => setPage(n => n - 1)}>Anterior</button><span aria-live="polite">Página {page} de {Math.max(1, Math.ceil(total / 50))}</span><button className="button secondary" disabled={busy || page * 50 >= total} onClick={() => setPage(n => n + 1)}>Próxima</button></nav></section>}
      {view === 'mensalidades' && manager && <section className="panel"><div className="panel-head"><h2>Financeiro</h2>{periodNavigator}</div><p>Consulte as cobranças do período e registre as mensalidades que sua assistência já pagou.</p>{rows.length ? <div className="table-wrap"><table><thead><tr><th>Competência</th><th>Plano</th><th>Complemento</th><th>Valor</th><th>Situação</th><th>Data de vencimento</th><th>Data do pagamento</th><th>Ações</th></tr></thead><tbody>{rows.map(row => <tr key={row.Id}><td>{String(row.Mes).padStart(2,'0')}/{row.Ano}</td><td>{row.Plano}</td><td className="billing-complement">{row.Complemento || '—'}</td><td>{money(row.Valor)}</td><td><BillingStatus charge={row} /></td><td>{dateLabel(row.DataVencimento)}</td><td>{dateLabel(row.DataPagamento)}</td><td>{!row.Paga && <ActionButton label={row.Tipo === 'Avulsa' ? 'Registrar pagamento da cobrança avulsa' : 'Registrar pagamento da mensalidade'} icon="payment" disabled={busy} onClick={() => openModal('subscription-pay',row,{dataPagamento:today()})} />}</td></tr>)}</tbody></table></div>:!busy && <p className="empty">Nenhuma cobrança emitida neste período para esta assistência.</p>}</section>}
      {view === 'senha' && <ChangePassword token={session.token} onSuccess={onPasswordChanged} onCancel={() => go('inicio')} />}
      {['perfil','assistencia'].includes(view) && <div className={view === 'assistencia' ? 'assistance-profile-grid' : undefined}><section className={view === 'assistencia' ? 'panel' : 'panel narrow'}>{view === 'assistencia' && <h2>Dados cadastrais</h2>}<form onSubmit={saveProfile}><div className="form-grid">{(view === 'perfil' ? ['Nome','Email','Celular']:['Nome','Email','Telefone']).map(renderField)}{view === 'assistencia' && <AddressFields values={form} setValues={setForm} capitalized />}</div><div className="actions"><button type="button" className="button secondary" onClick={() => go('inicio')}>Cancelar</button>{view === 'perfil' && <button type="button" className="button danger-ghost" onClick={() => openModal('delete-profile')}>Desativar perfil</button>}<button className="button primary" disabled={busy}>Salvar alterações</button></div></form></section>{view === 'assistencia' && <SubscriptionPlanPanel plan={form.PlanoContratado} />}</div>}
      {view === 'dashboard' && <><section className="panel tenant-dashboard">{periodNavigator}<div className="metrics"><div className="metric"><span>RECEITAS</span><strong>{money(summary?.receitas)}</strong></div><div className="metric"><span>DESPESAS</span><strong>{money(summary?.despesas)}</strong></div><div className="metric"><span>SALDO</span><strong>{money(summary?.saldo)}</strong></div></div><h2>Ordens de serviço por status</h2>{Object.entries(summary?.porStatus || {}).map(([key,value]) => <div className="tenant-status-row" key={key}><span>{statusLabel(key)}</span><div className="home-workload-bar" role="meter" aria-label={statusLabel(key)} aria-valuemin={0} aria-valuemax={Math.max(1,...Object.values(summary.porStatus))} aria-valuenow={value}><span style={{width:`${value / Math.max(1,...Object.values(summary.porStatus)) * 100}%`}} /></div><strong>{value}</strong></div>)}<div className="tenant-status-row tenant-status-total"><strong>Total</strong><strong>{statusTotal}</strong></div></section></>}
      {view === 'relatorios' && <section className="panel"><h2>Exportar dados autorizados</h2><p>As exportações incluem os dados acessíveis ao seu perfil. O período se aplica às receitas e despesas.</p>{periodNavigator}<div className="report-export-grid">{['os','solicitacoes', ...(manager ? ['receitas','despesas','fornecedores']:[])].map(key => <article className="report-export-card" key={key}><h3>{labels[key]}</h3><div className="actions"><button className="button secondary" aria-label={`Exportar ${labels[key]} em CSV`} disabled={busy} onClick={() => exportReport(key,'csv')}>CSV</button><button className="button primary" aria-label={`Exportar ${labels[key]} em PDF`} disabled={busy} onClick={() => exportReport(key,'pdf')}>PDF</button></div></article>)}</div></section>}

      {view === 'chat' && <section className="panel tenant-chat"><p className="helper">Consultas aos dados atuais da assistência. Experimente perguntar sobre OS, solicitações ou estoque.</p><div className="chat-messages" role="log" aria-live="polite">{messages.map((message,i) => <div key={i} className={`chat-message ${message.role}`}><strong>{message.role === 'user' ? 'Você':'Assistente Ergon'}</strong><p>{message.text}</p>{message.suggestions?.length > 0 && <div className="chat-suggestions">{message.suggestions.map(suggestion => <button type="button" className="button secondary" key={suggestion} onClick={() => setQuestion(suggestion)}>{suggestion}</button>)}</div>}{message.source && <small>{message.source}</small>}</div>)}</div><form className="chat-input" onSubmit={ask}><input aria-label="Mensagem ao assistente" placeholder="Quantas OS estão abertas?" maxLength={1000} value={question} onChange={e => setQuestion(e.target.value)} required /><button className="button primary" disabled={busy}>Enviar</button></form></section>}
      </main>
    </div>
    {modal && <Modal className={`tenant-modal ${modal === 'replies' ? 'request-replies-modal':''}`}
      aria-modal={!auxModal} aria-hidden={auxModal ? true : undefined} inert={auxModal ? true : undefined}
      label={modal === 'reminder' ? 'Enviar lembrete de pagamento':modal === 'subscription-pay' ? 'Registrar pagamento de mensalidade':modal === 'replies' ? 'Respostas da solicitação':modal === 'attendance' ? 'Dados do atendimento':modal === 'pay' ? 'Registrar pagamento':modal === 'edit' ? `${selected ? 'Detalhes':'Cadastro'} de ${labels[view]}`:'Confirmar operação'}
      title={modal === 'reminder' ? `Lembrete · ${selected.cliente.Nome}`:modal === 'subscription-pay' ? 'Pagamento da mensalidade':modal === 'replies' ? `Respostas · ${selected.Assunto}`:modal === 'attendance' ? `Atendimento da OS #${selected.Id}`:modal === 'edit' ? `${selected ? 'Detalhes':'Cadastro'} · ${labels[view]}`:modal === 'pay' ? `Pagamento da OS #${selected.Id}`:modal === 'invite' ? 'Convidar usuário':modal === 'delete-profile' ? 'Desativar perfil':'Desativar registro'}
      titleActions={modal === 'replies' && (canChangeRequestStatus ? <RequestStatusMenu value={selected.Status} disabled={busy} onChange={changeRequestStatus} /> : <span className={`request-status-readonly request-status-${requestStatusTone(selected.Status)}`}><span className="request-status-dot" aria-hidden="true" />{selected.Status}</span>)}
      onClose={() => closeModal()} onOutside={suspendModal} onSubmit={({edit:save,invite,pay,reminder:sendReminder,'subscription-pay':paySubscription,replies:canReply ? event => { event.preventDefault(); doReply() }:undefined})[modal]}
      actions={<>
        {modal === 'edit' && <>{selected && editable && !(['pecas','servicos'].includes(view) && !manager) && <button type="button" className="button danger-ghost" onClick={confirmDelete}>Desativar</button>}<button type="button" className="button secondary" onClick={() => closeModal()}>{editable ? 'Cancelar':'Fechar'}</button>{editable && <button className="button primary" disabled={busy || paidOrder && !paidAmountsMatch}>{selected ? 'Salvar alterações':view === 'os' ? 'Gerar OS':'Cadastrar'}</button>}</>}
        {modal === 'replies' && <div className="request-composer">{canReply && <label className="field"><span>Sua resposta</span><textarea aria-label="Sua resposta" value={reply} onChange={event => setReply(event.target.value)} maxLength={4000} required disabled={busy} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); if (canReply && !busy && reply.trim()) doReply() } }} placeholder="Escreva uma resposta… (Enter envia; Shift+Enter quebra a linha)" /></label>}<div className="request-compose-actions"><button type="button" className="button secondary" onClick={() => closeModal()}>Fechar</button>{canReply && <button className="button primary" disabled={busy || !reply.trim()}>Responder</button>}</div></div>}
        {modal === 'reminder' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button className="button primary" disabled={busy}>Enviar lembrete</button></>}
        {modal === 'subscription-pay' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button className="button primary" disabled={busy}>Registrar pagamento</button></>}
        {modal === 'attendance' && <button type="button" className="button secondary" onClick={() => closeModal()}>Fechar</button>}
        {modal === 'invite' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button className="button primary" disabled={busy}>Enviar convite</button></>}
        {modal === 'delete' && <><button type="button" className="button secondary" onClick={cancelDelete}>Cancelar</button><button type="button" className="button danger" disabled={busy} onClick={deactivate}>Confirmar desativação</button></>}
        {modal === 'pay' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button className="button primary" disabled={busy}>Pagar</button></>}
        {modal === 'delete-profile' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button type="button" className="button danger" disabled={busy} onClick={async () => { const result = await run(() => request('/perfil',{method:'DELETE',data:{senha:profilePassword}})); if (result) onSession(null) }}>Confirmar desativação</button></>}
      </>}
    >
      {error && <div className="alert error" role="alert">{error}</div>}
      {modal === 'edit' && <>
        <fieldset disabled={busy || !editable} className="tenant-fieldset">
        {view === 'os' ? renderOrderForm() : view === 'solicitacoes' ? renderRequestForm(form,change) : view === 'servicos' ? <div className="financial-form"><div className="form-grid">{['Nome','ValorUnitario'].map(renderField)}</div>{renderField('Descricao')}</div> : ['receitas','despesas'].includes(view) ? renderFinancialForm() : <div className={`form-grid ${view === 'dispositivos' ? 'device-form':''}`}>{fields[view]?.map(renderField)}{view === 'clientes' && selected && <p className="helper">A troca do email exige confirmação pelo link enviado ao novo endereço. O cadastro atual será mantido até a confirmação.</p>}{view === 'clientes' && !selected && <Field name="ConfirmacaoEmail" label="Confirme o email" value={form.ConfirmacaoEmail} onChange={v => change('ConfirmacaoEmail',v)} />}</div>}
        </fieldset>

      </>}
      {modal === 'replies' && <>
        <ol className="request-thread" role="log" aria-label="Histórico de respostas" aria-live="polite">{selected.Respostas?.map(message => <li key={message.Id} className={`request-message ${message.IdAutor === user.id ? 'own':''}`}><strong>{message.Autor}{message.IdAutor === user.id ? ' (você)':''}</strong><p>{message.Mensagem}</p><time>{messageDate(message.CriadoEm)}</time></li>)}</ol>
        {!selected.Respostas?.length && <p className="request-empty">Nenhuma resposta ainda.{canReply ? ' Envie uma mensagem para iniciar a conversa.':''}</p>}
        {!canReply && <p className="helper">Esta solicitação está encerrada. O histórico permanece disponível para consulta.</p>}
        <div ref={replyEnd} />
      </>}
      {modal === 'reminder' && <><p>Será enviado um único email para <strong>{selected.cliente.Email}</strong> com todas as OSs abaixo, concluídas e aguardando pagamento.</p><ul>{selected.ordens.map(order => <li key={order.Id}>OS #{order.Id} · {money(orderTotal(order))}</li>)}</ul><p>Total: <strong>{money(selected.ordens.reduce((total,order) => total + orderTotal(order),0))}</strong></p><p>Se a lista mudar antes do envio, reabra este lembrete para conferir as OSs atualizadas.</p></>}
      {modal === 'subscription-pay' && <><p>Competência: {String(selected.Mes).padStart(2,'0')}/{selected.Ano} · Valor: <strong>{money(selected.Valor)}</strong></p><p>Registre o pagamento após quitar esta mensalidade. A baixa será compartilhada com a administração.</p>{selected.Complemento && <p className="billing-text">{selected.Complemento}</p>}<p>Vencimento: <strong>{dateLabel(selected.DataVencimento)}</strong></p><Field name="DataPagamento" label="Data do pagamento" value={form.dataPagamento} onChange={value => change('dataPagamento',value)} /></>}
      {modal === 'attendance' && <div className="tenant-order-info"><h3>Dados do atendimento</h3><p>Cliente: {selected.Cliente?.Nome}</p><p>Celular: {selected.Cliente?.Celular}</p><p>Dispositivo: {selected.Dispositivo?.Marca} {selected.Dispositivo?.Modelo} · {selected.Dispositivo?.Tipo}</p><p>Status: {statusLabel(selected.Status)}</p><p>Conclusão: {dateLabel(selected.DataConclusao)}</p><p>Diagnóstico: {selected.Diagnostico}</p><h3>Peças utilizadas</h3>{selected.Pecas?.length ? <ul>{selected.Pecas.map(p => <li key={p.IdPeca}>{p.Nome} · {p.Quantidade} unidade(s){p.ValorUnitario != null && <> · {money(p.ValorUnitario)} por unidade · Subtotal: {money(p.Subtotal)}</>}</li>)}</ul> : <p>Nenhuma peça utilizada.</p>}<h3>Serviços prestados</h3>{selected.Servicos?.length ? <ul>{selected.Servicos.map(service=><li key={service.IdServico}>{service.Nome} · {money(service.ValorUnitario)}</li>)}</ul> : <p>Nenhum serviço adicionado.</p>}<p>Mão de obra: {money(selected.ValorMaoObra)} · Peças: {money(selected.ValorPeca)} · Serviços: {money(selected.ValorServico)}</p><p>Total: <strong>{money(orderTotal(selected))}</strong></p>{selected.Pagamento && <p>Pago em {dateLabel(selected.Pagamento.Data)} por {selected.Pagamento.Forma} · {money(selected.Pagamento.Valor)}</p>}</div>}
      {modal === 'invite' && <><Field name="Email" value={form.email} onChange={v => change('email',v)} /><Choice label="Tipo de usuário" value={form.tipo} onChange={v => change('tipo',v)} options={[{value:'Gerente',label:'Gerente'},{value:'Tecnico',label:'Técnico'}]} /></>}
      {modal === 'delete' && <p>Confirma a desativação deste registro? O histórico será preservado.</p>}
      {modal === 'pay' && <><p>Cliente: {selected.Cliente?.Nome}</p><p>Dispositivo: {selected.Dispositivo?.Marca} {selected.Dispositivo?.Modelo} · {selected.Dispositivo?.Tipo}</p><p>Diagnóstico: {selected.Diagnostico}</p><p>Mão de obra: {money(selected.ValorMaoObra)} · Peças: {money(selected.ValorPeca)} · Serviços: {money(selected.ValorServico)}</p><p>Valor total: <strong>{money(orderTotal(selected))}</strong></p><Field name="Data" value={form.data} onChange={v => change('data',v)} /><Choice label="Forma de pagamento" value={form.forma} onChange={v => change('forma',v)} options={['Pix','Dinheiro','Cartão de crédito','Cartão de débito','Transferência'].map(value => ({value,label:value}))} /></>}
      {modal === 'delete-profile' && <><p>Informe sua senha para desativar seu vínculo com esta assistência.</p><label className="field"><span>Senha atual</span><input type="password" value={profilePassword} onChange={e => setProfilePassword(e.target.value)} /></label></>}
    </Modal>}
    {auxModal && <Modal className="tenant-modal" label={auxModal === 'solicitacoes' ? 'Solicitar peça':'Cadastrar fornecedor'}
      title={auxModal === 'solicitacoes' ? 'Solicitar peça':'Cadastrar fornecedor'} onClose={() => closeAux()} onOutside={() => auxState.suspend({...auxForm})} onSubmit={saveAux}
      actions={<><button type="button" className="button secondary" onClick={() => closeAux()}>Cancelar</button><button className="button primary" disabled={busy}>{auxModal === 'solicitacoes' ? 'Enviar solicitação':'Cadastrar fornecedor'}</button></>}
    >
      {error && <div className="alert error" role="alert">{error}</div>}
      {auxModal === 'solicitacoes' ? renderRequestForm(auxForm,(key,value) => setAuxForm(old => ({...old,[key]:value})),true) : <div className="form-grid">{['Nome','Email','Telefone'].map(key => <Field key={key} name={key} value={auxForm[key]} onChange={value => setAuxForm(old => ({...old,[key]:value}))} />)}</div>}
    </Modal>}

  </div>
}
