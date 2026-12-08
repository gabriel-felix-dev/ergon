import React, { useEffect, useRef } from 'react'

export default function UserMenu({ name, description, children }) {
  const menu = useRef(null)

  useEffect(() => {
    const closeOutside = event => {
      if (!menu.current?.contains(event.target)) menu.current?.removeAttribute('open')
    }
    const closeOnEscape = event => {
      if (event.key === 'Escape' && menu.current?.open) {
        menu.current.removeAttribute('open')
        menu.current.querySelector('summary')?.focus()
      }
    }
    document.addEventListener('pointerdown', closeOutside, true)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOutside, true)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [])

  return <details ref={menu} onClick={event => {
    if (event.target.closest('button')) menu.current?.removeAttribute('open')
  }}>
    <summary aria-label="Abrir menu do usuário"><span className="avatar" aria-hidden="true">{name?.charAt(0)?.toUpperCase()}</span><span className="user-menu-identity"><strong>{name}</strong><small>{description}</small></span><span className="user-menu-chevron" aria-hidden="true">⌄</span></summary>
    <div className="dropdown">{children}</div>
  </details>
}
