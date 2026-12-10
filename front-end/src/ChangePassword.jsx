import React, { useState } from 'react'
import { api } from './api'

export default function ChangePassword({ token, onSuccess, onCancel }) {
  const [form,setForm] = useState({senhaAtual:'',novaSenha:'',confirmacaoSenha:''})
  const [busy,setBusy] = useState(false), [error,setError] = useState('')
  const submit = async event => {
    event.preventDefault();setError('')
    if(form.novaSenha!==form.confirmacaoSenha) { setError('A nova senha e a confirmação não conferem');return }
    setBusy(true)
    try {
      await api('/auth/senha',{method:'PUT',token,data:form})
      setForm({senhaAtual:'',novaSenha:'',confirmacaoSenha:''});onSuccess()
    } catch(cause) { setError(cause.message) }
    finally { setBusy(false) }
  }
  return <section className="panel narrow password-panel"><h2>Alterar senha de acesso</h2>
    <p>Use de 8 a 12 caracteres, com maiúscula, minúscula, número e caractere especial. Após salvar, entre novamente com a nova senha.</p>
    <form onSubmit={submit}>
      {[['senhaAtual','Senha atual','current-password'],['novaSenha','Nova senha','new-password'],['confirmacaoSenha','Confirme a nova senha','new-password']].map(([name,label,autoComplete])=><label className="field" key={name}><span>{label}</span><input type="password" name={name} autoComplete={autoComplete} required disabled={busy}
        minLength={name==='senhaAtual'?undefined:8} maxLength={name==='senhaAtual'?1024:12} value={form[name]}
        onChange={event=>setForm(previous=>({...previous,[name]:event.target.value}))} /></label>)}
      {error && <p className="alert error" role="alert">{error}</p>}
      <div className="actions"><button type="button" className="button secondary" disabled={busy} onClick={onCancel}>Cancelar</button><button className="button primary" disabled={busy}>Salvar nova senha</button></div>
    </form>
  </section>
}
