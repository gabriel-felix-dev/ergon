import React, { useEffect, useRef } from 'react'
import NavIcon from './NavIcon'

const openModals = new Set()
let previousOverflow = ''

export default function Modal({ title, label = title, titleActions, onClose, onOutside, onSubmit, actions, children,
  className = '', ...dialogProps }) {
  const pressedOutside = useRef(false)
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
  return <div className="modal-backdrop" onPointerDown={event => {
    pressedOutside.current = event.button === 0 && event.target === event.currentTarget
  }} onPointerCancel={() => { pressedOutside.current = false }} onClick={event => {
    if (pressedOutside.current && event.target === event.currentTarget) (onOutside || onClose)()
    pressedOutside.current = false
  }}>
    <section className={`modal ${className}`} role="dialog" aria-modal="true" aria-label={label} {...dialogProps}>
      <header className="modal-head">
        <div className="modal-title"><h2>{title}</h2>{titleActions}</div>
        <button type="button" className="close" aria-label="Fechar" onClick={() => onClose()}><NavIcon name="close" /></button>
      </header>
      <Layout className="modal-layout" onSubmit={onSubmit}>
        <div className="modal-body">{children}</div>
        <footer className="actions modal-actions">{actions}</footer>
      </Layout>
    </section>
  </div>
}
