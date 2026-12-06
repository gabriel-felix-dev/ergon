import React, { useEffect } from 'react'

const openModals = new Set()
let previousOverflow = ''

export default function Modal({ title, label = title, onClose, onSubmit, actions, children,
  className = '', closeOnBackdrop = false, ...dialogProps }) {
  useEffect(() => {
    const token = Symbol()
    if (!openModals.size) {
      previousOverflow = document.body.style.overflow
      document.body.style.overflow = 'hidden'
    }
    openModals.add(token)
    return () => {
      openModals.delete(token)
      if (!openModals.size) document.body.style.overflow = previousOverflow
    }
  }, [])

  const Layout = onSubmit ? 'form' : 'div'
  return <div className="modal-backdrop" onMouseDown={event => {
    if (closeOnBackdrop && event.target === event.currentTarget) onClose()
  }}>
    <section className={`modal ${className}`} role="dialog" aria-modal="true" aria-label={label} {...dialogProps}>
      <header className="modal-head">
        <h2>{title}</h2>
        <button type="button" className="close" aria-label="Fechar" onClick={onClose}>×</button>
      </header>
      <Layout className="modal-layout" onSubmit={onSubmit}>
        <div className="modal-body">{children}</div>
        <footer className="actions modal-actions">{actions}</footer>
      </Layout>
    </section>
  </div>
}
