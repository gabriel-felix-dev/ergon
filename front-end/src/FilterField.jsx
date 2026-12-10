import React from 'react'

export default function FilterField({ label, size = 'compact', children }) {
  return <label className={`filter-field filter-field--${size}`}>
    <span className="visually-hidden">{label}</span>
    {children}
  </label>
}
