import React from 'react'

export default function BillingStatus({charge}) {
  const status = charge?.Status || (charge?.Paga ? 'Paga' : 'Em aberto')
  const tone = {'Paga':'good','Paga em atraso':'late','Vencido':'overdue'}[status] || 'muted'
  return <span className={`badge ${tone}`}>{status}</span>
}
