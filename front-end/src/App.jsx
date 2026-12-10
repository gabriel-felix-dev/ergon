import FilterField from './FilterField'
import ChangePassword from './ChangePassword'
import PlanDistribution from './PlanDistribution'
import React, { useEffect, useMemo, useRef, useState } from 'react'
import { api } from './api'
import { createReadCache } from './readCache'
import './style.css'
import TenantApp from './TenantApp'
import NavIcon from './NavIcon'
import UserMenu from './UserMenu'
import AddressFields from './AddressFields'
import Modal from './Modal'
import ActionButton from './ActionButton'
import AdminAssistanceFilter from './AdminAssistanceFilter'
import useModalDrafts from './useModalDrafts'
import BillingStatus from './BillingStatus'
import Select from './Select'
import PeriodFilter from './PeriodFilter'

const MONTHS = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']
const today = new Date()
const money = value => Number(value || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const dateLabel = value => value ? String(value).slice(0,10).split('-').reverse().join('/') : '—'
const monthName = month => MONTHS[Number(month) - 1] || '—'
const chargeForm = row => ({valor:row.Valor,mes:row.Mes,ano:row.Ano,complemento:row.Complemento || '',dataVencimento:row.DataVencimento})
const readSession = () => { try { return JSON.parse(sessionStorage.getItem('ergon-admin') || 'null') } catch { return null } }
const query = new URLSearchParams(window.location.search)
const initialView = query.has('convite') ? 'cadastro' : query.has('redefinir') ? 'redefinir' : query.has('recuperar') ? 'recuperar' : 'inicio'
const input = (label, name, value, onChange, type = 'text', required = true) =>
  <label className="field" key={name}><span>{label}</span><input name={name} type={type} step={type === 'number' ? '0.01' : undefined} value={value ?? ''} onChange={onChange} required={required} /></label>
const select = (label, name, value, onChange, options, placeholder = 'Selecione') =>
  <label className="field" key={name}><span>{label}</span><Select name={name} value={value ?? ''} onChange={onChange} required><option value="">{placeholder}</option>{options.map(([id, text]) => <option key={id} value={id}>{text}</option>)}</Select></label>
const getMessage = error => error instanceof Error ? error.message : 'Não foi possível concluir a operação'

function App() {
  const [session, setSession] = useState(readSession)
  const [view, setView] = useState(initialView)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [data, setData] = useState(null)
  const [plans, setPlans] = useState([])
  const [selected, setSelected] = useState(null)
  const modalState = useModalDrafts(session?.token)
  const modal = modalState.modal
  const [profilePassword, setProfilePassword] = useState('')
  const [form, setForm] = useState({})
  const [subform, setSubform] = useState({})
  const [status, setStatus] = useState('ativos')
  const [typeFilter, setTypeFilter] = useState('todos')
  const [period, setPeriod] = useState({ mes: today.getMonth() + 1, ano: today.getFullYear() })
  const [assistanceId, setAssistanceId] = useState(null)
  const [assistanceFilter, setAssistanceFilter] = useState(null)
  const [projection, setProjection] = useState(null)
  const [chargeVisible,setChargeVisible] = useState(25)
  const projectedNewCharges = projection?.Cobrancas?.filter(row=>!row.Emitida) || []
  const [chargePeriod, setChargePeriod] = useState(null)
  const [chargeSelection, setChargeSelection] = useState({scope:null,ids:[]})
  const [invite, setInvite] = useState(null)
  const [accessArea, setAccessArea] = useState('admin')
  const [tenantChoices, setTenantChoices] = useState([])
  const cache = useMemo(() => createReadCache(), [session?.token])
  const readId = useRef(0)
  const selectionScope = `${period.ano}-${period.mes}:${assistanceFilter?.Id ?? 'todas'}`
  const selectableCharges = view === 'pagamentos' && session?.usuario.master && Array.isArray(data)
    ? data.filter(row => !row.Paga && row.Mes === period.mes && row.Ano === period.ano && (!assistanceFilter || row.AssistenciaId === assistanceFilter.Id)) : []
  const selectedChargeRows = chargeSelection.scope === selectionScope
    ? selectableCharges.filter(row => chargeSelection.ids.includes(row.Id)) : []
  const allChargesSelected = selectableCharges.length > 0 && selectedChargeRows.length === selectableCharges.length
  useEffect(() => setChargeSelection({scope:null,ids:[]}), [view,period.mes,period.ano,assistanceFilter?.Id,session?.token])
  const toggleChargeSelection = id => {
    const eligible = new Set(selectableCharges.map(row => row.Id))
    if (!eligible.has(id)) return
    setChargeSelection(previous => {
      const ids = previous.scope === selectionScope ? previous.ids.filter(value => eligible.has(value)) : []
      return {scope:selectionScope,ids:ids.includes(id) ? ids.filter(value => value !== id) : [...ids,id]}
    })
  }
  const openSelectedChargesDeletion = () => {
    if (!selectedChargeRows.length) return
    setError('')
    openModal('delete-selected-charges',{
      Id:`selecao-${selectionScope}-${selectedChargeRows.map(row => row.Id).join('-')}`,
      Mes:period.mes,Ano:period.ano,Cobrancas:selectedChargeRows.map(row => ({...row})),
    },{confirmacaoPeriodo:''})
  }

  const updateSession = result => {
    if (result) sessionStorage.setItem('ergon-admin', JSON.stringify(result))
    else sessionStorage.removeItem('ergon-admin')
    setSession(result)
  }

  const bearer = { token: session?.token }
  const change = event => setForm(previous => ({ ...previous, [event.target.name]: event.target.value }))
  const changeSub = event => setSubform(previous => ({ ...previous, [event.target.name]: event.target.value }))
  const call = async (fn, success) => {
    setError(''); setNotice(''); setBusy(true)
    try { const result = await fn(); if (success) setNotice(success); return result }
    catch (cause) {
      setError(getMessage(cause))
      if (/Sessão inválida|Acesso não autenticado/.test(getMessage(cause))) { sessionStorage.removeItem('ergon-admin'); setSession(null); setView('inicio') }
      return null
    } finally { setBusy(false) }
  }
  const openModal = (kind, record = null, values = {}) => {
    const draft = modalState.open(kind, `${kind}:${record?.Id ?? 'new'}`, {form:values,password:''})
    if (kind === 'delete-profile') { setProfilePassword(draft.password); return }
    setSelected(record); setForm(draft.form)
  }
  const closeModal = (ticket = modalState.ticket(), keepParent = false) => {
    if (!modalState.owns(ticket)) return
    if (ticket.kind === 'delete-admin' && !keepParent) modalState.drop(ticket.key.replace('delete-admin:', 'edit-admin:'))
    if (!modalState.discard(ticket)) return
    if (ticket.kind !== 'delete-profile') setForm({})
    setProfilePassword('')
  }
  const suspendModal = () => modalState.suspend({form:{...form},password:profilePassword})
  const confirmDeleteAdmin = () => { modalState.suspend({form:{...form}}); openModal('delete-admin',selected) }
  const cancelDeleteAdmin = () => { const record = selected; closeModal(modalState.ticket(),true); openModal('edit-admin',record) }
  const go = (next, item = null) => { closeModal(); setView(next); if (next === 'assistencia') setAssistanceId(item.Id); setSelected(item); setForm({}); setNotice(''); setError(''); window.scrollTo(0, 0) }
  const refresh = async (force = true) => {
    const id = ++readId.current
    if (!session || session.usuario.kind === 'tenant') return
    if (force) cache.invalidate()
    const paths = {
      inicio: '/resumo', painel: `/dashboard?mes=${period.mes}&ano=${period.ano}`,
      assistencias: `/assistencias?ativo=${status}`,
      cobrancas: `/cobrancas?mes=${period.mes}&ano=${period.ano}`,
      pagamentos: `/cobrancas?mes=${period.mes}&ano=${period.ano}${assistanceFilter ? `&assistencia=${assistanceFilter.Id}` : ''}`,
      usuarios: `/administradores?ativo=${status}&tipo=${typeFilter}`,
      planos: '/planos',
    }
    const path = view === 'assistencia' && assistanceId ? `/assistencias/${assistanceId}` : paths[view]
    if (!path) return
    const cached = cache.peek(path)
    setData(cached ?? null)
    const periodPath = view === 'cobrancas' ? `/cobrancas/periodo?mes=${period.mes}&ano=${period.ano}` : null
    setChargePeriod(periodPath ? cache.peek(periodPath) ?? null : null)
    try {
      const [result, periodResult] = await Promise.all([
        cache.read(path, () => api(path, bearer)),
        periodPath ? cache.read(periodPath, () => api(periodPath, bearer)) : null,
      ])
      if (id === readId.current) { setData(result); setChargePeriod(periodResult) }
    } catch (cause) {
      if (id !== readId.current) return
      setError(getMessage(cause)); if (/Sessão inválida|Acesso não autenticado/.test(getMessage(cause))) { sessionStorage.removeItem('ergon-admin'); setSession(null); setView('inicio') }
    }
  }
  useEffect(() => {
    refresh(false)
    const onFocus = () => refresh(false)
    window.addEventListener('focus', onFocus)
    return () => { ++readId.current; window.removeEventListener('focus', onFocus) }
  }, [view, session, status, typeFilter, period.mes, period.ano, assistanceId, assistanceFilter?.Id])
  useEffect(() => {
    if (view === 'cadastro') {
      api(`/convites/${encodeURIComponent(query.get('convite') || '')}`).then(setInvite).catch(cause => setError(getMessage(cause)))
      api('/planos/publicos').then(setPlans).catch(() => {})
    }
    if (session && session.usuario.kind !== 'tenant' && ['assistencia', 'planos'].includes(view)) api('/planos', bearer).then(setPlans).catch(() => {})
  }, [view, session])

  const login = async event => {
    event.preventDefault()
    const result = await call(() => api('/auth/login', { method: 'POST', data: { ...form, area:accessArea } }))
    if (result?.assistencias) { setTenantChoices(result.assistencias); go('selecionar-assistencia') }
    else if (result) { updateSession(result); go('inicio') }
  }
  const passwordChanged = () => { updateSession(null); go('inicio'); setNotice('Senha alterada. Entre novamente com a nova senha.') }
  const logout = async () => {
    await call(() => api('/auth/logout', { method: 'POST', ...bearer }))
    sessionStorage.removeItem('ergon-admin'); setSession(null); go('inicio')
  }
  const recover = async event => { event.preventDefault(); await call(() => api('/auth/recuperar', { method: 'POST', data: { ...form, area:accessArea } }), 'Confira seu email para redefinir a senha.') }
  const reset = async event => {
    event.preventDefault()
    const result = await call(() => api(`/auth/redefinir/${encodeURIComponent(query.get('redefinir') || '')}`, { method: 'POST', data: form }), 'Senha alterada. Entre com a nova senha.')
    if (result) { window.history.replaceState({}, '', window.location.pathname); go('inicio'); setNotice('Senha alterada. Entre com a nova senha.') }
  }
  const register = async event => {
    event.preventDefault()
    const result = await call(() => api(`/convites/${encodeURIComponent(query.get('convite') || '')}/aceitar`, {
      method: 'POST', data: { ...form, email: form.email || invite.Email, assistencia: subform },
    }), 'Cadastro concluído. Faça login.')
    if (result) { setAccessArea(invite.Tipo === 'Administrador' ? 'admin':'assistencia'); window.history.replaceState({}, '', window.location.pathname); go('inicio'); setNotice('Cadastro concluído. Faça login.') }
  }
  const sendInvite = async event => {
    event.preventDefault()
    const kind = view === 'convite-admin' ? 'administrador' : 'assistencia'
    const result = await call(() => api(`/convites/${kind}`, { method: 'POST', data: form, ...bearer }), 'Convite enviado com sucesso.')
    if (result) setForm({})
  }
  const saveAssistance = async event => {
    event.preventDefault()
    const ticket = modalState.ticket()
    const result = await call(() => api(`/assistencias/${selected.Id}`, { method: 'PUT', data: form, ...bearer }), 'Dados da assistência atualizados.')
    if (result) { if (modalState.ticket() === ticket) setSelected(result); closeModal(ticket); refresh() }
  }
  const deleteAssistance = async () => {
    const ticket = modalState.ticket()
    const result = await call(() => api(`/assistencias/${selected.Id}`, { method: 'DELETE', ...bearer }), 'Assistência desativada.')
    if (result) { closeModal(ticket); refresh() }
  }
  const saveCharge = async (charge, paid) => {
    const ticket = modalState.ticket()
    const result = await call(() => api(`/cobrancas/${charge.Id}/pagamento`, {
      method: 'PUT', data: { paga: paid, dataPagamento: paid ? (form.dataPagamento || today.toISOString().slice(0, 10)) : null }, ...bearer,
    }), 'Pagamento atualizado.')
    if (result) { closeModal(ticket); refresh() }
  }
  const openCharge = async record => {
    const requestId = readId.current
    const result = await call(() => api(`/cobrancas/${record.Id}`, bearer))
    if (result && requestId === readId.current) openModal('charge', result, chargeForm(result))
  }
  const editCharge = async event => {
    event.preventDefault()
    const ticket = modalState.ticket()
    const result = await call(() => api(`/cobrancas/${selected.Id}`, {method:'PUT', data:form, ...bearer}), 'Cobrança atualizada.')
    if (result) { closeModal(ticket); refresh() }
  }
  const removeCharge = async () => {
    const ticket = modalState.ticket()
    const result = await call(() => api(`/cobrancas/${selected.Id}`, {method:'DELETE', ...bearer}), 'Cobrança excluída.')
    if (result) { modalState.drop(`charge:${selected.Id}`); closeModal(ticket); refresh() }
  }
  const removeChargePeriod = async () => {
    const ticket = modalState.ticket()
    const target = selected
    const result = await call(() => api(`/cobrancas/periodo?mes=${target.Mes}&ano=${target.Ano}`, {
      method:'DELETE', data:{confirmacaoPeriodo:form.confirmacaoPeriodo}, ...bearer,
    }))
    if (result) {
      setNotice(`${result.excluidas} cobrança(s) excluída(s) definitivamente. Você pode gerar novamente as cobranças deste período.`)
      closeModal(ticket); refresh()
    }
  }
  const removeSelectedCharges = async () => {
    const ticket = modalState.ticket(), target = selected
    const result = await call(() => api(`/cobrancas/selecionadas?mes=${target.Mes}&ano=${target.Ano}`, {
      method:'DELETE',data:{ids:target.Cobrancas.map(row => row.Id),confirmacaoPeriodo:form.confirmacaoPeriodo},...bearer,
    }))
    if (result) {
      setChargeSelection({scope:null,ids:[]})
      setNotice(`${result.excluidas} cobrança(s) selecionada(s) excluída(s) definitivamente.`)
      closeModal(ticket); refresh()
    }
  }
  const returnToCharge = () => { const record = selected; closeModal(); openModal('charge', record, chargeForm(record)) }
  const project = async (confirm = false) => {
    const ticket = readId.current
    const result = await call(() => api(`/cobrancas/projecao?mes=${period.mes}&ano=${period.ano}`, bearer))
    if (result && ticket === readId.current) {
      if (confirm) { setProjection(result); setChargeVisible(25); openModal('generate-charges') }
      else await call(async () => { const {downloadProjectionPdf} = await import('./reportPdf'); downloadProjectionPdf(result) })
    }
  }
  const generate = async () => {
    const ticket = modalState.ticket()
    const result = await call(() => api(`/cobrancas/gerar?mes=${projection.Mes}&ano=${projection.Ano}`, { method: 'POST', ...bearer }))
    if (result) { setNotice(`${result.geradas} cobrança(s) gerada(s).`); closeModal(ticket); refresh() }
  }
  const saveAdmin = async event => {
    event.preventDefault()
    const ticket = modalState.ticket()
    const result = await call(() => api(`/administradores/${selected.Id}`, { method: 'PUT', data: form, ...bearer }), 'Administrador atualizado.')
    if (result) { closeModal(ticket); refresh() }
  }
  const deleteAdmin = async () => {
    const ticket = modalState.ticket()
    const result = await call(() => api(`/administradores/${selected.Id}`, { method: 'DELETE', ...bearer }), 'Administrador desativado.')
    if (result) { closeModal(ticket); refresh() }
  }
  const saveProfile = async event => {
    event.preventDefault()
    const result = await call(() => api('/me', { method: 'PUT', data: form, ...bearer }), 'Perfil atualizado.')
    if (result) {
      const updated = { ...session, usuario: result }; sessionStorage.setItem('ergon-admin', JSON.stringify(updated)); setSession(updated)
    }
  }
  const deleteProfile = async () => {
    const ticket = modalState.ticket()
    const result = await call(() => api('/me', { method: 'DELETE', data: {senha:profilePassword}, ...bearer }))
    if (result) { sessionStorage.removeItem('ergon-admin'); setSession(null); closeModal(ticket); go('inicio'); setNotice('Seu perfil foi desativado.') }
  }
  const savePlan = async event => {
    event.preventDefault()
    const path = selected ? `/planos/${selected.Id}` : '/planos'
    const ticket = modalState.ticket()
    const result = await call(() => api(path, { method: selected ? 'PUT' : 'POST', data: { ...form, ativo: form.ativo !== 'false' }, ...bearer }), 'Plano salvo.')
    if (result) { closeModal(ticket); refresh() }
  }
  const exportCsv = (rows, filename) => {
    if (!rows.length) { setError('Não há dados para exportar'); return }
    const keys = Object.keys(rows[0]); const clean = value => `"${String(value ?? '').replaceAll('"', '""')}"`
    const content = '\ufeff' + [keys.join(';'), ...rows.map(row => keys.map(key => clean(row[key])).join(';'))].join('\r\n')
    const link = document.createElement('a'); link.href = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }))
    link.download = filename; link.click(); URL.revokeObjectURL(link.href)
  }
  const exportAdminReport = async (resource,format) => {
    await call(async () => {
      const path = resource === 'assistencias' ? '/assistencias?ativo=todos':`/cobrancas?mes=${period.mes}&ano=${period.ano}`
      const rows = await api(path,bearer)
      if (!rows.length) throw Error('Não há dados para exportar')
      if (format === 'csv') exportCsv(rows,`ergon-${resource}${resource === 'cobrancas' ? `-${period.ano}-${period.mes}`:''}.csv`)
      else {
        const {downloadReportPdf} = await import('./reportPdf')
        downloadReportPdf(`administracao-${resource}`,rows,{company:'Administração Ergon',period:`${period.ano}-${String(period.mes).padStart(2,'0')}`})
      }
    })
  }

  const badge = (active, positive = 'Ativo', negative = 'Inativo') => <span className={`badge ${active ? 'good' : 'muted'}`}>{active ? positive : negative}</span>
  const title = (heading, subtitle, action) => <div className="page-heading"><div><div className="eyebrow">GESTÃO ERGON</div><h1>{heading}</h1><p>{subtitle}</p></div>{action}</div>
  const empty = text => <div className="empty"><div className="empty-mark">◇</div><strong>Nenhum registro encontrado</strong><p>{text}</p></div>
  const periodControls = <PeriodFilter value={`${period.ano}-${String(period.mes).padStart(2,'0')}`} onChange={value => { const [ano,mes]=value.split('-').map(Number); setPeriod({mes,ano}) }} />
  const dashboardPeriodControls = periodControls

  if (session?.usuario.kind === 'tenant') return <TenantApp session={session} onLogout={logout} onSession={updateSession} onPasswordChanged={passwordChanged} />
  const accessControl = <label className="field"><span>Tipo de acesso</span><Select aria-label="Tipo de acesso" value={accessArea} onChange={e => setAccessArea(e.target.value)}><option value="admin">Administração Ergon</option><option value="assistencia">Assistência (gerente, técnico ou cliente)</option></Select></label>
  if (!session) return <div className="auth-shell"><aside className="auth-brand"><div className="brand"><span className="brand-symbol">E</span><span>ergon<span className="brand-dot">.</span></span></div><div className="auth-copy"><span className="kicker">SISTEMA DE GESTÃO</span><h2>Uma visão clara de cada assistência.</h2><p>Administre cadastros, assinaturas e cobranças em um só lugar.</p></div><div className="auth-bottom">ÁREA ADMINISTRATIVA <span>© {today.getFullYear()} Ergon</span></div></aside><main className="auth-main"><div className="auth-box">{view === 'inicio' && <><div className="eyebrow">BEM-VINDO DE VOLTA</div><h1>Acesse sua conta</h1><p>Selecione o tipo de acesso e entre com suas credenciais.</p><form onSubmit={login}>{accessControl}{input('Email', 'email', form.email, change, 'email')}{input('Senha', 'senha', form.senha, change, 'password')}<button className="text-button align-right" type="button" onClick={() => go('recuperar')}>Esqueceu sua senha?</button><button className="button primary full" disabled={busy}>Entrar no sistema</button></form></>}
      {view === 'selecionar-assistencia' && <><h1>Selecione a assistência</h1><p>Escolha o cadastro que deseja acessar.</p><div className="quick-grid">{tenantChoices.map(item => <button disabled={busy} key={item.ticket} onClick={async () => { const result = await call(() => api('/auth/selecionar-assistencia', { method:'POST', data:{ticket:item.ticket} })); if (result) { updateSession(result); setTenantChoices([]); go('inicio') } }}><strong>{item.nome}</strong><small>{item.tipo}</small></button>)}</div><button className="text-button" onClick={() => { setTenantChoices([]); go('inicio') }}>Voltar ao login</button></>}
      {view === 'recuperar' && <><div className="eyebrow">ACESSO À CONTA</div><h1>Recuperar senha</h1><p>Enviaremos um link de redefinição para seu email cadastrado.</p><form onSubmit={recover}>{accessControl}{input('Email cadastrado', 'email', form.email, change, 'email')}<button className="button primary full" disabled={busy}>Enviar link</button></form><button className="text-button" onClick={() => go('inicio')}>Voltar ao login</button></>}
      {view === 'redefinir' && <><div className="eyebrow">ACESSO À CONTA</div><h1>Nova senha</h1><p>Use de 8 a 12 caracteres, com maiúscula, minúscula, número e caractere especial.</p><form onSubmit={reset}>{input('Nova senha', 'senha', form.senha, change, 'password')}{input('Confirme a senha', 'confirmacaoSenha', form.confirmacaoSenha, change, 'password')}<button className="button primary full" disabled={busy}>Alterar senha</button></form></>}
      {view === 'cadastro' && <><div className="eyebrow">CONVITE ERGON</div><h1>Concluir cadastro</h1><p>{invite ? `Convite para ${invite.Tipo === 'Administrador' ? `Administrador ${invite.TipoAdministrador}` : invite.Operacional ? invite.Tipo : 'cadastrar uma assistência'} enviado a ${invite.Email}.` : 'Validando convite...'}</p>{invite && <form onSubmit={register}><div className="form-grid">{input('Nome completo', 'nome', form.nome, change)}{(invite.Tipo === 'Assistencia' || invite.Tipo === 'Gerente') && input('CPF do gerente', 'cpf', form.cpf, change, 'tel')}{input('Celular', 'celular', form.celular, change, 'tel')}{input('Email', 'email', form.email || invite.Email, change, 'email')}{input('Confirme o email', 'confirmacaoEmail', form.confirmacaoEmail, change, 'email')}{input('Senha', 'senha', form.senha, change, 'password')}{input('Confirme a senha', 'confirmacaoSenha', form.confirmacaoSenha, change, 'password')}</div>{invite.Tipo === 'Assistencia' && <><h3>Dados da assistência</h3><div className="form-grid">{input('Nome da assistência', 'nome', subform.nome, changeSub)}{input('CNPJ da assistência', 'documento', subform.documento, changeSub)}{input('Email comercial', 'email', subform.email, changeSub, 'email')}{input('Confirme o email comercial', 'confirmacaoEmail', subform.confirmacaoEmail, changeSub, 'email')}{input('Telefone', 'telefone', subform.telefone, changeSub, 'tel')}<AddressFields values={subform} setValues={setSubform} />{select('Plano de assinatura', 'planoId', subform.planoId, changeSub, plans.map(plan => [plan.Id, `${plan.Nome} · ${money(plan.ValorMensal)}/mês`]))}</div></>}<button className="button primary full" disabled={busy}>Cadastrar</button></form>}</>}
      {error && <div className="alert error" role="alert">{error}</div>}{notice && <div className="alert success" role="status">{notice}</div>}</div></main></div>

  const nav = [ ['inicio', 'Início', '⌂'], ['assistencias', 'Assistências', '▤'], ['cobrancas', 'Cobranças', '◷'], ['painel', 'Dashboard', '▥'], ['relatorios', 'Relatórios', '▣'] ]
  return <div className="app-shell"><aside className="sidebar"><button className="brand brand-button" onClick={() => go('inicio')}><span className="brand-symbol">E</span><span>ergon<span className="brand-dot">.</span></span></button><nav aria-label="Menu principal">{nav.map(([id, label, icon]) => <button key={id} className={`nav-item ${view === id || (id === 'assistencias' && view === 'assistencia') || (id === 'cobrancas' && view === 'pagamentos') ? 'active' : ''}`} onClick={() => go(id)}><span className="nav-icon"><NavIcon name={id} /></span>{label}</button>)}</nav><div className="sidebar-spacer"/><div className="sidebar-foot"><span className="sidebar-orb">◈</span><div><strong>Ergon Admin</strong><small>Gestão centralizada</small></div></div></aside><div className="workspace"><header className="topbar"><div className="mobile-brand">ergon<span className="brand-dot">.</span></div><div className="topbar-info">Painel de administração <span className="topbar-divider">/</span> <strong>{nav.find(([id]) => id === view)?.[1] || ({ assistencia: 'Perfil da assistência', pagamentos: 'Lista de pagamentos', usuarios: 'Usuários', perfil: 'Meu perfil', senha:'Alterar senha', 'convite-assistencia': 'Convite', 'convite-admin': 'Convite', planos: 'Planos' })[view]}</strong></div><div className="user-menu"><UserMenu name={session.usuario.nome} description={`Administrador ${session.usuario.tipo}`}><button onClick={() => { setForm({ nome: session.usuario.nome, email: session.usuario.email, celular: session.usuario.celular }); go('perfil'); setForm({ nome: session.usuario.nome, email: session.usuario.email, celular: session.usuario.celular }) }}>Alterar dados</button><button onClick={() => go('senha')}>Alterar senha</button>{session.usuario.master && <><button onClick={() => go('usuarios')}>Usuários</button><button onClick={() => go('planos')}>Planos</button></>}<button onClick={logout}>Sair</button></UserMenu></div></header><main className="content">
    {error && <div className="alert error" role="alert">{error}<button onClick={() => setError('')}>×</button></div>}{notice && <div className="alert success" role="status">{notice}<button onClick={() => setNotice('')}>×</button></div>}
    {view === 'inicio' && <>{title('Visão geral', 'Acompanhe a operação de todas as assistências cadastradas.', <button className="button primary" onClick={() => go('convite-assistencia')}>+ Convidar assistência</button>)}<div className="metrics"><div className="metric"><span>ASSISTÊNCIAS</span><strong>{data?.assistencias?.Ativas ?? '—'}</strong></div><div className="metric"><span>COBRANÇAS PAGAS</span><strong>{data?.periodo?.Pagas ?? '—'}</strong><small>{data?.periodo ? `${monthName(data.periodo.Mes)}/${data.periodo.Ano}` : 'Sem arrecadação gerada'}</small></div><div className="metric"><span>EM ABERTO</span><strong>{data?.periodo?.Abertas ?? '—'}</strong><small>{money(data?.periodo?.Pendente)} pendentes</small></div><div className="metric dark"><span>ARRECADAÇÃO</span><strong>{money(data?.periodo?.Recebido)}</strong><small>último período gerado</small></div></div><div className="split"><section className="panel"><div className="panel-head"><div><span className="eyebrow">ACESSO RÁPIDO</span><h2>Rotina administrativa</h2></div></div><div className="quick-grid"><button onClick={() => go('assistencias')}><span>▤</span><strong>Assistências</strong><small>Cadastros e perfis</small></button><button onClick={() => go('cobrancas')}><span>◷</span><strong>Cobranças</strong><small>Emissão e pagamentos</small></button><button onClick={() => go('painel')}><span>▥</span><strong>Dashboard</strong><small>Indicadores do sistema</small></button><button onClick={() => go('relatorios')}><span>▣</span><strong>Relatórios</strong><small>Exportar informações</small></button></div></section><section className="panel period-panel"><span className="eyebrow">ÚLTIMO PERÍODO</span><h2>{data?.periodo ? `${monthName(data.periodo.Mes)} de ${data.periodo.Ano}` : 'Aguardando emissão'}</h2><p>Resumo das cobranças de assinatura mais recentes.</p>{data?.periodo && <p>Vencimento das mensalidades: <strong>{dateLabel(data.periodo.DataVencimento)}</strong></p>}<div className="progress"><div style={{ width: `${data?.periodo?.Total ? data.periodo.Pagas / data.periodo.Total * 100 : 0}%` }} /></div><div className="legend"><span><i className="dot teal"/>Pagas: {data?.periodo?.Pagas ?? 0}</span><span><i className="dot gray"/>Não pagas: {data?.periodo?.Abertas ?? 0}</span></div><button className="button secondary" onClick={() => go('pagamentos')}>Ver pagamentos</button></section></div></>}
    {view === 'convite-assistencia' && <>{title('Convidar assistência', 'Envie um link para que o gerente conclua o cadastro da assistência.')}<section className="panel narrow"><div className="panel-head"><div><span className="eyebrow">NOVO CADASTRO</span><h2>Dados do convite</h2></div></div><form onSubmit={sendInvite}>{input('Email do gerente', 'email', form.email, change, 'email')}<p className="helper">O gerente receberá um link para informar os próprios dados e os da assistência.</p><div className="actions"><button type="button" className="button secondary" onClick={() => go('assistencias')}>Cancelar</button><button className="button primary" disabled={busy}>Enviar convite</button></div></form></section></>}
    {view === 'assistencias' && <>{title('Assistências', 'Consulte e gerencie as assistências técnicas cadastradas.', <button className="button primary" onClick={() => go('convite-assistencia')}>+ Convidar assistência</button>)}<section className="panel"><div className="panel-head"><div><span className="eyebrow">CADASTROS</span><h2>{Array.isArray(data) ? data.length : '—'} assistência(s)</h2></div><div className="filters"><FilterField label="Situação" size="compact"><Select aria-label="Filtrar assistências" value={status} onChange={e => setStatus(e.target.value)}><option value="ativos">Ativas</option><option value="inativos">Inativas</option><option value="todos">Todas</option></Select></FilterField></div></div>{Array.isArray(data) && data.length ? <div className="table-wrap"><table><thead><tr><th>Assistência</th><th>Documento</th><th>Plano</th><th>Valor mensal</th><th>Situação</th></tr></thead><tbody>{data.map(item => <tr key={item.Id} onClick={() => go('assistencia', item)}><td><button className="text-button" onClick={event => { event.stopPropagation(); go('assistencia', item) }}><strong>{item.Nome}</strong></button><small>{item.Email}</small></td><td>{item.Documento}</td><td>{item.Plano}</td><td>{money(item.ValorMensal)}</td><td>{badge(item.Ativo)}</td></tr>)}</tbody></table></div> : empty('Use outro filtro ou envie um convite para cadastrar a primeira assistência.')}</section></>}
    {view === 'assistencia' && <>{title(data?.Nome || 'Perfil da assistência', 'Informações cadastrais e histórico de cobranças.', <button className="button secondary" onClick={() => go('assistencias')}>Voltar à lista</button>)}{data && <><div className="detail-grid"><section className="panel"><div className="panel-head"><div><span className="eyebrow">DADOS CADASTRAIS</span><h2>{data.Nome}</h2></div>{badge(data.Ativo)}</div><dl className="detail-list"><div><dt>Documento</dt><dd>{data.Documento}</dd></div><div><dt>Email</dt><dd>{data.Email}</dd></div><div><dt>Telefone</dt><dd>{data.Telefone}</dd></div><div><dt>Endereço</dt><dd>{data.Endereco}</dd></div><div><dt>Plano</dt><dd>{data.Plano} · {money(data.ValorMensal)}/mês</dd></div></dl><div className="actions"><button className="button secondary" onClick={() => openModal('edit-assistance',data,{ nome: data.Nome, documento: data.Documento, email: data.Email, telefone: data.Telefone, endereco: data.Endereco, enderecoEstruturado: Boolean(data.Logradouro), logradouro:data.Logradouro, numero:data.Numero, complemento:data.Complemento, bairro:data.Bairro, cep:data.Cep, cidade:data.Cidade, estado:data.Estado, planoId: data.IdPlanoAssinatura })}>Editar dados</button>{session.usuario.master && data.Ativo && <button className="button danger-ghost" onClick={() => openModal('delete-assistance',data)}>Desativar</button>}</div></section><section className="panel"><div className="panel-head billing-history-head"><div><span className="eyebrow">ASSINATURA</span><h2>Histórico financeiro</h2></div></div><div className="history">{data.Cobrancas?.length ? data.Cobrancas.map(charge => <button className="history-charge" type="button" key={charge.Id} onClick={() => openCharge(charge)} disabled={busy}><span className="history-charge-period">{monthName(charge.Mes)} / {charge.Ano}<small>{charge.Tipo === 'Avulsa' ? 'Avulsa · ' : ''}Vencimento: {dateLabel(charge.DataVencimento)}</small>{charge.Complemento && <small>{charge.Complemento}</small>}</span><strong>{money(charge.Valor)}</strong><BillingStatus charge={charge} /></button>) : empty('Ainda não há cobranças para esta assistência.')}</div></section></div></>}</>}
    {view === 'cobrancas' && <>{title('Cobranças', 'Emita as cobranças de assinatura para o período selecionado.', <div className="actions"><button className="button secondary" onClick={() => project()} disabled={busy}>Simular arrecadação</button><button className="button primary" onClick={() => project(true)} disabled={busy || !chargePeriod}>Gerar cobranças</button></div>)}<section className="panel"><div className="panel-head"><div><span className="eyebrow">PERÍODO DE ARRECADAÇÃO</span><h2>{monthName(period.mes)} de {period.ano}</h2></div>{periodControls}</div><div className="billing-summary"><div><span>Emitidas</span><strong>{Array.isArray(data) ? data.length : 0}</strong></div><div><span>Pagas</span><strong>{Array.isArray(data) ? data.filter(item => item.Paga).length : 0}</strong></div><div><span>Não pagas</span><strong>{Array.isArray(data) ? data.filter(item => !item.Paga).length : 0}</strong></div><div><span>Valor total</span><strong>{money(Array.isArray(data) ? data.reduce((sum, item) => sum + Number(item.Valor), 0) : 0)}</strong></div></div><div className="actions billing-actions"><button className="button secondary" onClick={() => go('pagamentos')}>Ver lista de pagamentos</button>{session.usuario.master && <button className="button danger-ghost" disabled={busy || !chargePeriod?.Total} onClick={() => { setError(''); openModal('delete-charge-period',{...chargePeriod,Id:`periodo-${chargePeriod.Ano}-${chargePeriod.Mes}`},{confirmacaoPeriodo:''}) }}>Excluir cobranças do período</button>}</div></section><p className="helper out-panel">O vencimento é dia 15 do mês selecionado. No último dia do mês anterior, o sistema emite as mensalidades do período que ainda não tiverem sido geradas. A emissão manual evita duplicatas.</p></>}
    {view === 'pagamentos' && <>{title('Lista de pagamentos', 'Acompanhe as cobranças pagas e em aberto por assistência.')}<section className="panel"><div className="panel-head"><div><span className="eyebrow">COBRANÇAS</span><h2>{monthName(period.mes)} de {period.ano}</h2></div>{periodControls}</div><div className="billing-list-controls"><AdminAssistanceFilter token={session.token} value={assistanceFilter} onChange={setAssistanceFilter} />{session.usuario.master && <div className="billing-selection-actions"><span className="billing-selection-count" aria-live="polite">{selectedChargeRows.length} selecionada(s)</span><button className="button danger-ghost" disabled={busy || !selectedChargeRows.length} onClick={openSelectedChargesDeletion}>Excluir selecionadas</button></div>}</div>{Array.isArray(data) && data.length ? <div className="table-wrap"><table><thead><tr>{session.usuario.master && <th className="billing-checkbox-cell"><input type="checkbox" aria-label="Selecionar todas as cobranças em aberto desta lista" checked={allChargesSelected} disabled={busy || !selectableCharges.length} ref={element => { if (element) element.indeterminate = selectedChargeRows.length > 0 && !allChargesSelected }} onChange={() => setChargeSelection({scope:selectionScope,ids:allChargesSelected ? [] : selectableCharges.map(row => row.Id)})} /></th>}<th>Assistência</th><th>Plano</th><th>Complemento</th><th>Valor</th><th>Situação</th><th>Data de vencimento</th><th>Data pagamento</th><th>Ações</th></tr></thead><tbody>{data.map(item => <tr key={item.Id} onClick={() => openCharge(item)}>{session.usuario.master && <td className="billing-checkbox-cell" onClick={event => event.stopPropagation()}><input type="checkbox" aria-label={`Selecionar cobrança de ${item.Assistencia}${item.Tipo === 'Avulsa' ? ` — avulsa #${item.Id}` : ''}`} title={item.Paga ? 'Cobrança paga não pode ser excluída' : `Selecionar cobrança de ${item.Assistencia}`} disabled={busy || item.Paga} checked={selectedChargeRows.some(row => row.Id === item.Id)} onChange={() => toggleChargeSelection(item.Id)} /></td>}<td><button className="text-button" onClick={event => { event.stopPropagation(); openCharge(item) }}><strong>{item.Assistencia}</strong></button></td><td>{item.Plano}<small>{item.Tipo === 'Avulsa' ? 'Avulsa' : 'Mensalidade'}</small></td><td className="billing-complement">{item.Complemento || '—'}</td><td>{money(item.Valor)}</td><td><BillingStatus charge={item} /></td><td>{dateLabel(item.DataVencimento)}</td><td>{dateLabel(item.DataPagamento)}</td><td><ActionButton label={item.Paga ? 'Corrigir':'Registrar pagamento'} icon={item.Paga ? 'edit':'payment'} onClick={event => { event.stopPropagation(); openModal('charge-payment',item,{dataPagamento:item.DataPagamento || today.toISOString().slice(0,10)}) }} /></td></tr>)}</tbody></table></div> : empty('Gere as cobranças do período para acompanhar os pagamentos.')}</section></>}
    {view === 'painel' && <>{title('Dashboard', 'Indicadores das assistências e da arrecadação de assinaturas.')}<section className="panel"><div className="panel-head"><div><span className="eyebrow">EVOLUÇÃO MENSAL</span><h2>Arrecadação em {monthName(period.mes)} de {period.ano}</h2></div>{dashboardPeriodControls}</div>{data?.mensal?.find(row => row.Mes === period.mes)?.DataVencimento && <p>Vencimento das mensalidades: <strong>{dateLabel(data.mensal.find(row => row.Mes === period.mes).DataVencimento)}</strong></p>}<div className="chart admin-month-chart">{MONTHS.map((month, index) => { const item = data?.mensal?.find(row => row.Mes === index + 1); const max = Math.max(1, ...(data?.mensal || []).map(row => Number(row.Recebido) + Number(row.Pendente))); const paid = Number(item?.Recebido || 0); const pending = Number(item?.Pendente || 0); return <div className="chart-col" key={month} hidden={index + 1 !== period.mes} title={`${month}: ${money(paid)} recebido · ${money(pending)} pendente`}><div className="chart-bars"><span className="bar pending" style={{ height: `${pending / max * 100}%` }} /><span className="bar paid" style={{ height: `${paid / max * 100}%` }} /></div><small>{month}</small></div> })}</div><div className="legend"><span><i className="dot teal"/>Recebido</span><span><i className="dot gray"/>Pendente</span></div></section><section className="panel top-gap plan-distribution-panel" aria-label="Distribuição por plano"><h2>Distribuição por plano</h2>{data?.porPlano?.length ? <PlanDistribution rows={data.porPlano} /> : empty('Cadastre planos e assistências para ver a distribuição.')}</section></>}
    {view === 'usuarios' && session.usuario.master && <>{title('Usuários', 'Gerencie os administradores do sistema.', <button className="button primary" onClick={() => go('convite-admin')}>+ Convidar administrador</button>)}<section className="panel"><div className="panel-head"><div><span className="eyebrow">ADMINISTRADORES</span><h2>{Array.isArray(data) ? data.length : '—'} usuário(s)</h2></div><div className="filters"><FilterField label="Tipo de usuário" size="compact"><Select aria-label="Filtrar tipo" value={typeFilter} onChange={e => setTypeFilter(e.target.value)}><option value="todos">Todos os tipos</option><option value="Master">Master</option><option value="Comum">Comum</option></Select></FilterField><FilterField label="Situação" size="compact"><Select aria-label="Filtrar situação" value={status} onChange={e => setStatus(e.target.value)}><option value="ativos">Ativos</option><option value="inativos">Inativos</option><option value="todos">Todos</option></Select></FilterField></div></div>{Array.isArray(data) && data.length ? <div className="table-wrap"><table><thead><tr><th>Nome</th><th>Email</th><th>Celular</th><th>Tipo</th><th>Situação</th><th>Ações</th></tr></thead><tbody>{data.map(item => <tr key={item.Id}><td><strong>{item.Nome}</strong></td><td>{item.Email}</td><td>{item.Celular}</td><td>{item.Tipo}</td><td>{badge(item.Ativo)}</td><td><ActionButton label="Editar" icon="edit" onClick={() => openModal('edit-admin',item,{nome:item.Nome,email:item.Email,celular:item.Celular,tipo:item.Tipo})} /></td></tr>)}</tbody></table></div> : empty('Nenhum administrador corresponde aos filtros.')}</section></>}
    {view === 'convite-admin' && session.usuario.master && <>{title('Convidar administrador', 'Escolha o perfil e envie o link de cadastro.')}<section className="panel narrow"><div className="panel-head"><div><span className="eyebrow">NOVO USUÁRIO</span><h2>Dados do convite</h2></div></div><form onSubmit={sendInvite}>{input('Email do administrador', 'email', form.email, change, 'email')}{select('Tipo de administrador', 'tipo', form.tipo, change, [['Master', 'Master'], ['Comum', 'Comum']], 'Selecionar tipo do Administrador')}<div className="actions"><button className="button secondary" type="button" onClick={() => go('usuarios')}>Cancelar</button><button className="button primary" disabled={busy}>Enviar convite</button></div></form></section></>}
    {view === 'planos' && session.usuario.master && <>{title('Planos de assinatura', 'Defina os valores mensais para novas cobranças.', <button className="button primary" onClick={() => openModal('plan',null,{ativo:'true'})}>+ Novo plano</button>)}<section className="panel">{Array.isArray(data) && data.length ? <div className="table-wrap"><table><thead><tr><th>Plano</th><th>Valor mensal</th><th>Situação</th><th>Ações</th></tr></thead><tbody>{data.map(item => <tr key={item.Id}><td><strong>{item.Nome}</strong>{item.Descricao && <small className="plan-description">{item.Descricao}</small>}</td><td>{money(item.ValorMensal)}</td><td>{badge(item.Ativo)}</td><td><ActionButton label="Editar" icon="edit" onClick={() => openModal('plan',item,{nome:item.Nome,valorMensal:item.ValorMensal,ativo:String(item.Ativo),categoria:item.Categoria,descricao:item.Descricao || ''})} /></td></tr>)}</tbody></table></div> : empty('Crie um plano para aceitar cadastros de assistências.')}</section></>}
    {view === 'senha' && <>{title('Alterar senha','Atualize a senha da sua conta.')}<ChangePassword token={session.token} onSuccess={passwordChanged} onCancel={() => go('inicio')} /></>}
    {view === 'perfil' && <>{title('Meu perfil', 'Atualize seus dados ou desative seu acesso.')}<section className="panel narrow"><div className="panel-head"><div><span className="eyebrow">DADOS CADASTRAIS</span><h2>{session.usuario.nome}</h2></div></div><form onSubmit={saveProfile}>{input('Nome', 'nome', form.nome, change)}{input('Email', 'email', form.email, change, 'email')}{input('Celular', 'celular', form.celular, change, 'tel')}<div className="actions"><button type="button" className="button danger-ghost" onClick={() => openModal('delete-profile')}>Desativar perfil</button><button className="button primary" disabled={busy}>Salvar alterações</button></div></form></section></>}
    {view === 'relatorios' && <>{title('Relatórios', 'Exporte os dados administrativos para análise.')}<div className="report-grid">{['assistencias','cobrancas'].map(resource => <section className="panel report-card" key={resource}><span className="report-icon">{resource === 'assistencias' ? '▤':'◷'}</span><h2>{resource === 'assistencias' ? 'Assistências':'Cobranças'}</h2><p>{resource === 'assistencias' ? 'Lista de assistências, planos e situação cadastral.':'Cobranças do período selecionado, incluindo valor e pagamento.'}</p>{resource === 'cobrancas' && periodControls}<div className="actions"><button className="button secondary" disabled={busy} aria-label={`Exportar ${resource === 'assistencias' ? 'Assistências':'Cobranças'} em CSV`} onClick={() => exportAdminReport(resource,'csv')}>Exportar CSV</button><button className="button primary" disabled={busy} aria-label={`Exportar ${resource === 'assistencias' ? 'Assistências':'Cobranças'} em PDF`} onClick={() => exportAdminReport(resource,'pdf')}>Exportar PDF</button></div></section>)}</div></>}
  </main></div>
  {modal && <Modal
    title={({ 'generate-charges':'Revisar geração de cobranças', 'edit-assistance':'Editar assistência', 'delete-assistance':'Desativar assistência', charge:'Detalhes da cobrança', 'charge-payment':'Registrar pagamento', 'delete-charge':'Excluir cobrança', 'delete-charge-period':'Excluir cobranças do período', 'delete-selected-charges':'Excluir cobranças selecionadas', projection:'Simulação de arrecadação', 'edit-admin':'Editar administrador', 'delete-admin':'Desativar administrador', 'delete-profile':'Desativar meu perfil', plan:selected ? 'Editar plano':'Novo plano' })[modal]}
    label={modal === 'generate-charges' ? 'Revisar geração de cobranças' : modal === 'delete-charge-period' ? 'Excluir cobranças do período' : modal === 'delete-selected-charges' ? 'Excluir cobranças selecionadas' : 'Editar registro'} onClose={() => closeModal()} onOutside={suspendModal}
    onSubmit={({ 'edit-assistance':saveAssistance, 'edit-admin':saveAdmin, charge:selected?.Paga ? undefined : editCharge, plan:savePlan })[modal]}
    actions={<>
      {modal === 'edit-assistance' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button className="button primary" disabled={busy}>Salvar</button></>}
      {modal === 'delete-assistance' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button type="button" className="button danger" onClick={deleteAssistance}>Confirmar desativação</button></>}
      {modal === 'charge-payment' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button>{selected?.Paga && <button type="button" className="button danger-ghost" disabled={busy} onClick={() => saveCharge(selected,false)}>Marcar em aberto</button>}<button type="button" className="button primary" disabled={busy} onClick={() => saveCharge(selected,true)}>Confirmar pagamento</button></>}
      {modal === 'charge' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Fechar</button>{!selected?.Paga && <>{session.usuario.master && <button type="button" className="button danger-ghost" disabled={busy} onClick={() => { suspendModal(); openModal('delete-charge',selected) }}>Excluir cobrança</button>}<button className="button primary" disabled={busy}>Salvar alterações</button></>}<button type="button" className="button secondary" disabled={busy} onClick={() => { suspendModal(); openModal('charge-payment',selected,{dataPagamento:selected.DataPagamento || today.toISOString().slice(0,10)}) }}>{selected?.Paga ? 'Corrigir pagamento':'Registrar pagamento'}</button></>}
      {modal === 'delete-charge' && <><button type="button" className="button secondary" onClick={returnToCharge}>Cancelar</button><button type="button" className="button danger" disabled={busy} onClick={removeCharge}>Confirmar exclusão</button></>}
      {modal === 'delete-charge-period' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button type="button" className="button danger" disabled={busy || selected?.Pagas > 0 || form.confirmacaoPeriodo !== `${String(selected?.Mes).padStart(2,'0')}/${selected?.Ano}`} onClick={removeChargePeriod}>Excluir definitivamente</button></>}
      {modal === 'delete-selected-charges' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button type="button" className="button danger" disabled={busy || form.confirmacaoPeriodo !== `${String(selected?.Mes).padStart(2,'0')}/${selected?.Ano}`} onClick={removeSelectedCharges}>Excluir definitivamente</button></>}
      {modal === 'generate-charges' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button type="button" className="button primary" disabled={busy || !projection?.Novas} onClick={generate}>Confirmar geração</button></>}
      {modal === 'edit-admin' && <>{selected?.Ativo && <button type="button" className="button danger-ghost" onClick={confirmDeleteAdmin}>Desativar</button>}<button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button className="button primary" disabled={busy}>Salvar</button></>}
      {modal === 'delete-admin' && <><button type="button" className="button secondary" onClick={cancelDeleteAdmin}>Cancelar</button><button type="button" className="button danger" onClick={deleteAdmin}>Confirmar desativação</button></>}
      {modal === 'delete-profile' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button type="button" className="button danger" onClick={deleteProfile}>Desativar perfil</button></>}
      {modal === 'plan' && <><button type="button" className="button secondary" onClick={() => closeModal()}>Cancelar</button><button className="button primary" disabled={busy}>Salvar plano</button></>}
    </>}
  >
    {modal === 'edit-assistance' && <div className="form-grid">{input('Nome','nome',form.nome,change)}{input('Documento','documento',form.documento,change)}{input('Email','email',form.email,change,'email')}{input('Telefone','telefone',form.telefone,change,'tel')}{form.enderecoEstruturado ? <AddressFields values={form} setValues={setForm} /> : <><button type="button" className="button secondary" onClick={() => setForm(previous => ({ ...previous, enderecoEstruturado:true }))}>Preencher endereço por CEP</button>{input('Endereço cadastrado','endereco',form.endereco,change)}</>}{select('Plano','planoId',form.planoId,change,plans.filter(p => p.Ativo).map(p => [p.Id,`${p.Nome} · ${money(p.ValorMensal)}`]))}</div>}
    {modal === 'delete-assistance' && <p>Confirma a desativação de <strong>{selected?.Nome}</strong>? A assistência só pode ser desativada quando não houver cobranças em aberto.</p>}
    {modal === 'charge-payment' && <><p>{selected?.Assistencia} · {monthName(selected?.Mes)}/{selected?.Ano} · {money(selected?.Valor)}</p>{selected?.Complemento && <p className="billing-text">{selected.Complemento}</p>}<p>Vencimento: <strong>{dateLabel(selected?.DataVencimento)}</strong></p>{input('Data do pagamento','dataPagamento',form.dataPagamento,change,'date',false)}</>}
    {modal === 'charge' && <><dl className="detail-list"><div><dt>Assistência</dt><dd>{selected?.Assistencia}</dd></div><div><dt>Tipo</dt><dd>{selected?.Tipo || 'Mensalidade'}</dd></div><div><dt>Complemento</dt><dd className="billing-text">{selected?.Complemento || '—'}</dd></div><div><dt>Plano na emissão</dt><dd>{selected?.Plano}</dd></div><div><dt>Situação</dt><dd><BillingStatus charge={selected} /></dd></div><div><dt>Data de vencimento</dt><dd>{dateLabel(selected?.DataVencimento)}</dd></div><div><dt>Pagamento</dt><dd>{dateLabel(selected?.DataPagamento)}</dd></div></dl>{selected?.Paga ? <p>Cobrança paga: {monthName(selected.Mes)}/{selected.Ano} · {money(selected.Valor)}. Os dados da cobrança não podem ser editados.</p> : <div className="form-grid">{input('Valor (R$)','valor',form.valor,change,'number')}{select('Mês da cobrança','mes',form.mes,change,MONTHS.map((name,index) => [index+1,name]))}{input('Ano da cobrança','ano',form.ano,change,'number')}{selected?.Tipo === 'Avulsa' && input('Data de vencimento','dataVencimento',form.dataVencimento,change,'date')}{input('Complemento','complemento',form.complemento,change,'text',false)}</div>}{error && <p className="alert error" role="alert">{error}</p>}</>}
    {modal === 'delete-charge' && <p>Excluir a cobrança de <strong>{selected?.Assistencia}</strong> de {monthName(selected?.Mes)}/{selected?.Ano}, com vencimento em {dateLabel(selected?.DataVencimento)}? O registro será preservado e não será gerado novamente para esse período.</p>}
    {modal === 'delete-charge-period' && selected && <><p>Competência: <strong>{String(selected.Mes).padStart(2,'0')}/{selected.Ano}</strong> · Vencimento das mensalidades: {dateLabel(selected.DataVencimento)}</p><dl className="detail-list"><div><dt>Cobranças a excluir</dt><dd>{selected.Total}</dd></div><div><dt>Valor total</dt><dd>{money(selected.ValorTotal)}</dd></div><div><dt>Pagas</dt><dd>{selected.Pagas}</dd></div><div><dt>Em aberto</dt><dd>{selected.EmAberto}</dd></div></dl>{selected.Pagas > 0 ? <p className="alert error" role="alert">Não é possível excluir este período: há {selected.Pagas} cobrança(s) paga(s). Nenhuma cobrança será excluída.</p> : <><p>Esta ação apaga definitivamente todas as cobranças da competência em todas as assistências, incluindo registros ocultos. Após a exclusão, você poderá gerar novas cobranças para este período, com os valores dos planos vigentes.</p>{input('Digite a competência para confirmar','confirmacaoPeriodo',form.confirmacaoPeriodo,change)}</>}{error && <p className="alert error" role="alert">{error}</p>}</>}
    {modal === 'delete-selected-charges' && selected && <><p>Competência: <strong>{String(selected.Mes).padStart(2,'0')}/{selected.Ano}</strong></p><dl className="detail-list"><div><dt>Cobranças selecionadas</dt><dd>{selected.Cobrancas.length}</dd></div><div><dt>Valor total</dt><dd>{money(selected.Cobrancas.reduce((total,row) => total + Math.round(Number(row.Valor)*100),0)/100)}</dd></div></dl><ul className="billing-delete-list">{selected.Cobrancas.map(row => <li key={row.Id}><span>{row.Assistencia}<small>{row.Tipo || 'Mensalidade'} · {row.Complemento || 'Sem complemento'} · Vencimento: {dateLabel(row.DataVencimento)}</small></span><strong>{money(row.Valor)}</strong></li>)}</ul><p>As cobranças selecionadas serão excluídas definitivamente e não serão geradas novamente para estas assistências nesta competência. As demais cobranças e os pagamentos registrados serão preservados.</p>{input('Digite a competência para confirmar','confirmacaoPeriodo',form.confirmacaoPeriodo,change)}{error && <p className="alert error" role="alert">{error}</p>}</>}
    {modal === 'generate-charges' && projection && <><p>Período de arrecadação: <strong>{monthName(projection.Mes)} de {projection.Ano}</strong></p><p>Vencimento: <strong>{dateLabel(projection.DataVencimento)}</strong></p><p>Complemento: Mensalidade - {new Date(projection.Ano,projection.Mes-1,1).toLocaleDateString('pt-BR',{month:'long',year:'numeric'}).replace(' de ','/')}</p><dl className="detail-list"><div><dt>Já emitidas</dt><dd>{projection.Emitidas}</dd></div><div><dt>Novas cobranças</dt><dd>{projection.Novas}</dd></div><div><dt>Valor a gerar</dt><dd>{money(projection.ValorAGerar)}</dd></div></dl>{projection.Cobrancas?.some(row=>!row.Emitida) && <div className="table-wrap"><table><thead><tr><th>Assistência</th><th>Plano</th><th>Vencimento</th><th>Mensalidade</th></tr></thead><tbody>{projectedNewCharges.slice(0,chargeVisible).map((row,index)=><tr key={index}><td>{row.Assistencia}</td><td>{row.Plano}</td><td>{dateLabel(row.DataVencimento)}</td><td>{money(row.Valor)}</td></tr>)}</tbody></table></div>}{projectedNewCharges.length > 0 && <div className="billing-load-more"><p role="status">Exibindo {Math.min(chargeVisible,projectedNewCharges.length)} de {projectedNewCharges.length} assistências</p>{chargeVisible < projectedNewCharges.length && <><button type="button" className="text-button" onClick={() => setChargeVisible(previous=>Math.min(previous+25,projectedNewCharges.length))}>Carregar mais 25</button><button type="button" className="text-button" onClick={() => setChargeVisible(projectedNewCharges.length)}>Carregar todas</button></>}</div>}<p className="helper">{!projection.Novas ? 'Não há novas cobranças para gerar neste período.' : 'Confira os dados antes de confirmar. Mensalidades já existentes não serão duplicadas. Exclusões de cobranças selecionadas continuam sendo respeitadas até a exclusão total do período. Os valores usam os planos vigentes no momento da confirmação.'}</p>{error && <p className="alert error" role="alert">{error}</p>}</>}

    {modal === 'edit-admin' && <div className="form-grid">{input('Nome','nome',form.nome,change)}{input('Email','email',form.email,change,'email')}{input('Celular','celular',form.celular,change,'tel')}{select('Tipo','tipo',form.tipo,change,[['Master','Master'],['Comum','Comum']])}</div>}
    {modal === 'delete-admin' && <p>Confirma a desativação de <strong>{selected?.Nome}</strong>?</p>}
    {modal === 'delete-profile' && <><p>Informe sua senha para desativar o próprio acesso. O histórico será preservado.</p>{input('Senha atual','senha',profilePassword,event => setProfilePassword(event.target.value),'password')}</>}
    {modal === 'plan' && <>{input('Nome do plano','nome',form.nome,change)}<label className="field"><span>Descrição do plano</span><textarea aria-label="Descrição do plano" name="descricao" value={form.descricao || ''} onChange={change} maxLength={4000} rows={6} placeholder="Descreva os recursos, limites e benefícios do plano." /></label>{select('Categoria e permissões','categoria',form.categoria || 'Basico',change,[['Basico','Básico (1 gerente, 5 técnicos)'],['Premium','Premium (sem limite de funcionários)']])}{input('Valor mensal (R$)','valorMensal',form.valorMensal,change,'number')}{selected && select('Situação','ativo',form.ativo,change,[['true','Ativo'],['false','Inativo']])}</>}
  </Modal>}

  </div>
}

export default App
