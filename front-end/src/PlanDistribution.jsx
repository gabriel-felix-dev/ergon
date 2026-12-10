import React from 'react'

export default function PlanDistribution({ rows }) {
  const total = rows.reduce((sum,row)=>sum+Number(row.Assistencias),0)
  const scale = total || 1
  return <>
    <div className="plan-distribution">
      {rows.map(row=><div className="plan-distribution-row" key={row.Plano}>
        <strong className="plan-distribution-name">{row.Plano}</strong>
        <div className="plan-distribution-meter" role="meter" aria-label={row.Plano}
          aria-valuemin={0} aria-valuemax={scale} aria-valuenow={Number(row.Assistencias)}
          aria-valuetext={`${row.Assistencias} assistência(s), ${Math.round(Number(row.Assistencias)/scale*100)}% do total`}>
          <span style={{width:`${Number(row.Assistencias)/scale*100}%`}} />
        </div>
        <strong className="plan-distribution-count">{row.Assistencias}</strong>
      </div>)}
    </div>
    <div className="plan-distribution-total"><strong>Total</strong><strong>{total}</strong></div>
  </>
}
