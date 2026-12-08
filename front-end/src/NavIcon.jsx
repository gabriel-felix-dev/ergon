import React from 'react'

const paths = {
  previous: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  edit: 'M16 3l5 5-12 12-6 1 1-6L16 3ZM13 6l5 5',
  close: 'M6 6l12 12M18 6 6 18',
  details: 'M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12ZM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6',
  attendance: 'M8 3h8v4H8zM8 5H5v16h14V5h-3M8 12h8M8 16h5',
  email: 'M3 5h18v14H3zM3 5l9 7 9-7',
  payment: 'M3 5h18v14H3zM3 10h18M7 15h4',
  inicio: 'M3 10 12 3l9 7M5 9v12h5v-7h4v7h5V9',
  assistencias: 'M3 4h18v16H3zM3 9h18M8 9v11',
  clientes: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M17 4a4 4 0 0 1 0 8M22 21v-2a4 4 0 0 0-3-3.9',
  cobrancas: 'M12 3a9 9 0 1 0 9 9h-9V3ZM15 3v6h6',
  painel: 'M4 20V10h4v10M10 20V4h4v16M16 20v-7h4v7',
  relatorios: 'M14 3H5v18h14v-8M14 3v5h5M9 16l1-4 8-8 3 3-8 8-4 1Z',
  os: 'M14 3H5v18h14V8l-5-5ZM14 3v5h5M8 12h8M8 16h5',
  pecas: 'M3 7l9-4 9 4v10l-9 4-9-4V7ZM3 7l9 4 9-4M12 11v10',
  servicos: 'M14 6a4 4 0 0 0-5 5l-6 6a2 2 0 0 0 4 4l6-6a4 4 0 0 0 5-5l-3 3-3-3 3-3Z',
  solicitacoes: 'M21 11a8 8 0 0 1-8 8H7l-4 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v4ZM7 8h10M7 12h7',
  chat: 'M4 4h16v13H9l-5 4V4ZM8 9h.01M12 9h.01M16 9h.01',
  dispositivos: 'M4 3h16v14H4zM8 21h8M12 17v4',
}
export default function NavIcon({ name }) {
  const key = { dashboard:'painel', receitas:'cobrancas', despesas:'cobrancas' }[name] || name
  return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[key] || paths.os} /></svg>
}
