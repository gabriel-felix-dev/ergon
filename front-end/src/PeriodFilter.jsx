import React from 'react'
import NavIcon from './NavIcon'

export default function PeriodFilter({ value, onChange, label = 'Período' }) {
  const move = direction => {
    const [year,month] = value.split('-').map(Number)
    const date = new Date(year,month-1+direction,1)
    if (date.getFullYear() >= 2000 && date.getFullYear() <= 9999)
      onChange(`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}`)
  }
  return <div className="period-filter filter-field filter-field--period"><span className="visually-hidden">{label}</span><div className="period-filter-controls">
    <button type="button" className="button secondary icon-action" aria-label="Mês anterior" disabled={value==='2000-01'} onClick={()=>move(-1)}><NavIcon name="previous" /></button>
    <input type="month" aria-label={label} required min="2000-01" max="9999-12" value={value}
      onChange={event=>{if(event.target.value && event.target.validity.valid)onChange(event.target.value)}} />
    <button type="button" className="button secondary icon-action" aria-label="Próximo mês" disabled={value==='9999-12'} onClick={()=>move(1)}><NavIcon name="next" /></button>
  </div></div>
}
