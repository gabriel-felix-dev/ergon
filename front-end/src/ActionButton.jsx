import React from 'react'
import NavIcon from './NavIcon'

export default function ActionButton({ label, icon = 'details', onClick, title = label, ...props }) {
  return <button type="button" className="button secondary icon-action" aria-label={label} title={title}
    onClick={event => { event.stopPropagation(); onClick?.(event) }} {...props}><NavIcon name={icon} /></button>
}
