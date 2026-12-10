import React from 'react'

export default function SubscriptionPlanPanel({ plan }) {
  return <section className="panel subscription-plan-panel" aria-label="Plano contratado">
    <span className="eyebrow">ASSINATURA</span><h2>Plano contratado</h2>
    {plan ? <><h3>{plan.Nome}</h3><p className="subscription-price">{Number(plan.ValorMensal).toLocaleString('pt-BR',{style:'currency',currency:'BRL'})}<small> / mês</small></p>
      <dl className="detail-list"><div><dt>Categoria e permissões</dt><dd>{plan.Categoria==='Premium'?'Premium (sem limite de funcionários)':'Básico (1 gerente, 5 técnicos)'}</dd></div></dl>
      <h3>Descrição do plano</h3><p className="plan-description">{plan.Descricao || 'Nenhuma descrição cadastrada para este plano.'}</p>
      {!plan.Ativo && <p className="helper">Este plano está indisponível para novas contratações.</p>}
    </> : <p role="status">Carregando informações do plano…</p>}
  </section>
}
