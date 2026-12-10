import React, { Children, useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'

// Shared menu surface for filters and form fields, including menus inside modals.
export default function Select({ children, value = '', onChange, ...props }) {
  const id = useId()
  const trigger = useRef(null), menu = useRef(null), native = useRef(null)
  const [open, setOpen] = useState(false), [active, setActive] = useState(0)
  const [position, setPosition] = useState({}), [label, setLabel] = useState('')
  const [invalid, setInvalid] = useState(false)
  const typed = useRef({text:'',time:0})
  const options = Children.toArray(children).filter(React.isValidElement).map(child => ({
    value:String(child.props.value ?? ''), label:child.props.children, disabled:child.props.disabled,
  }))
  const selected = options.findIndex(option => option.value === String(value))
  useLayoutEffect(() => {
    setLabel(trigger.current.closest('label')?.querySelector('span')?.textContent ||
      document.querySelector(`label[for="${props.id}"]`)?.textContent || '')
  }, [props.id])
  useEffect(() => { if (props.disabled) setOpen(false) }, [props.disabled])
  useLayoutEffect(() => {
    if (!open) return
    const place = () => {
      const rect = trigger.current.getBoundingClientRect()
      const below = innerHeight - rect.bottom - 12, above = rect.top - 12
      const upward = below < 220 && above > below
      const width = Math.min(Math.max(rect.width, 180), innerWidth - 24)
      setPosition({position:'fixed',width,left:Math.max(12,Math.min(rect.left,innerWidth-width-12)),
        maxHeight:Math.min(360,Math.max(80,upward ? above : below)),
        ...(upward ? {bottom:innerHeight-rect.top+6} : {top:rect.bottom+6})})
    }
    const outside = event => {
      if (!trigger.current.contains(event.target) && !menu.current?.contains(event.target)) setOpen(false)
    }
    place()
    document.addEventListener('pointerdown',outside,true)
    window.addEventListener('resize',place)
    window.addEventListener('scroll',place,true)
    return () => {
      document.removeEventListener('pointerdown',outside,true)
      window.removeEventListener('resize',place)
      window.removeEventListener('scroll',place,true)
    }
  }, [open])
  useLayoutEffect(() => {
    if (!open || !menu.current) return
    const container = menu.current
    const option = container.querySelector(`[data-index="${active}"]`)
    if (!option) return
    // Rola apenas as opções: scrollIntoView também deslocava a página da lista.
    const top = option.offsetTop, bottom = top + option.offsetHeight
    if (top < container.scrollTop) container.scrollTop = top
    else if (bottom > container.scrollTop + container.clientHeight)
      container.scrollTop = bottom - container.clientHeight
  }, [open,active])
  const show = () => { setActive(Math.max(0,selected)); setOpen(true) }
  const choose = index => {
    const option = options[index]
    if (!option || option.disabled) return
    setOpen(false); setInvalid(false)
    onChange?.({target:{name:props.name,value:option.value},currentTarget:{name:props.name,value:option.value}})
    trigger.current.focus()
  }
  const keyboard = event => {
    const key = event.key
    if (key === 'Tab') { setOpen(false); return }
    if (key === 'Escape' && open) { event.preventDefault(); event.stopPropagation(); setOpen(false); return }
    if (['Enter',' '].includes(key)) { event.preventDefault(); open ? choose(active) : show(); return }
    if (['ArrowDown','ArrowUp','Home','End'].includes(key)) {
      event.preventDefault()
      let index = key === 'Home' ? 0 : key === 'End' ? options.length-1 :
        ((open ? active : Math.max(0,selected)) + (key === 'ArrowUp' ? -1 : 1) + options.length) % options.length
      for (let count=0;count<options.length && options[index]?.disabled;count++) index=(index+(key==='ArrowUp'?-1:1)+options.length)%options.length
      setActive(index); setOpen(true); return
    }
    if (key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
      const now = Date.now()
      typed.current={text:(now-typed.current.time < 700 ? typed.current.text : '')+key.toLocaleLowerCase(),time:now}
      const index=options.findIndex(option=>!option.disabled && String(option.label).toLocaleLowerCase().startsWith(typed.current.text))
      if(index>=0) { setActive(index); setOpen(true) }
    }
  }
  return <span className="select-control">
    <select ref={native} hidden aria-hidden="true" tabIndex={-1} name={props.name} value={value} required={props.required} disabled={props.disabled}
      onChange={onChange} onInvalid={event=>{event.preventDefault();setInvalid(true);show();trigger.current.focus()}}>{children}</select>
    <button ref={trigger} id={props.id} type="button" className={`dropdown-trigger ${props.className || ''}`} role="combobox"
      aria-label={props['aria-label'] || label} aria-required={props.required || undefined} aria-invalid={invalid || undefined}
      aria-haspopup="listbox" aria-expanded={open} aria-controls={open ? id : undefined}
      aria-activedescendant={open ? `${id}-${active}` : undefined} disabled={props.disabled}
      onKeyDown={keyboard} onClick={()=>open ? setOpen(false) : show()} onBlur={()=>setOpen(false)}>
      <span className="dropdown-value" title={typeof options[selected]?.label === 'string' ? options[selected].label : undefined}>{options[selected]?.label || 'Selecione'}</span><span className="dropdown-chevron" aria-hidden="true" />
    </button>
    {invalid && <small role="alert">Selecione uma opção.</small>}
    {open && createPortal(<div ref={menu} id={id} className="select-options dropdown-surface" role="listbox" aria-label={props['aria-label'] || label} style={position}
      onPointerDown={event=>event.preventDefault()}>
      {options.map((option,index)=><div key={option.value} id={`${id}-${index}`} data-index={index} role="option"
        aria-selected={index===selected} aria-disabled={option.disabled || undefined}
        className={`dropdown-option ${index===active ? 'option-focused' : ''}`}
        onPointerMove={()=>setActive(index)} onClick={()=>choose(index)}>
        <span>{option.label}</span>{index===selected && <span className="dropdown-check" aria-hidden="true">✓</span>}
      </div>)}
    </div>,document.body)}
  </span>
}
