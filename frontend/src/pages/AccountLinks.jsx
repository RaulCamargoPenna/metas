import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { AuthArtwork } from '../components/AuthArtwork'
import { Logo } from '../components/Navbar'
import { activateAccount, clearSession, confirmPasswordReset, requestPasswordReset, resendActivation } from '../lib/api'
import { field, fieldLabel, formError, formSuccess, glass, primaryButton } from '../lib/ui'

function AccountLayout({ title, children }) {
  return <main className="grid min-h-screen lg:grid-cols-2"><div className="flex min-h-screen flex-col items-center px-5 py-7 sm:px-10 lg:px-14"><div className="w-full"><Logo /></div><div className={`${glass} my-auto w-full max-w-md p-6 sm:p-9`}><h1 className="text-2xl font-extrabold text-emerald-950">{title}</h1><div className="mt-5">{children}</div></div></div><AuthArtwork /></main>
}

export function ActivateAccount() {
  const { uid, token } = useParams()
  const started = useRef(false)
  const [state, setState] = useState({ loading: true, error: '' })

  useEffect(() => {
    if (started.current) return
    started.current = true
    activateAccount(uid, token)
      .then(() => setState({ loading: false, error: '' }))
      .catch((error) => setState({ loading: false, error: error.message }))
  }, [uid, token])

  return <AccountLayout title="Ativar sua conta">{state.loading ? <p role="status">Ativando sua conta...</p> : state.error ? <p className={formError} role="alert">{state.error}</p> : <p className={formSuccess} role="status">Conta ativada! Agora você pode entrar.</p>}{state.error && <Link to="/reenviar-ativacao" className="mt-5 block text-sm font-bold text-emerald-700 hover:underline">Pedir novo link de ativação</Link>}<Link to="/login" className="mt-5 inline-block text-sm font-bold text-emerald-700 hover:underline">Ir para o login</Link></AccountLayout>
}

export function ResendActivation() {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      await resendActivation(email.trim())
      setSent(true)
    } catch (caught) {
      setError(caught.message)
    } finally {
      setLoading(false)
    }
  }

  return <AccountLayout title="Reenviar ativação">{sent ? <p className={formSuccess} role="status">Se houver uma conta pendente com esse e-mail, enviaremos um novo link de ativação.</p> : <form onSubmit={submit}><label className={fieldLabel} htmlFor="activation-email">E-mail da conta</label><input className={field} id="activation-email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required />{error && <p className={`${formError} mt-4`} role="alert">{error}</p>}<button className={`${primaryButton} mt-5 w-full`} disabled={loading}>{loading ? 'Enviando...' : 'Enviar novo link'}</button></form>}<Link to="/login" className="mt-5 inline-block text-sm font-bold text-emerald-700 hover:underline">Voltar ao login</Link></AccountLayout>
}

export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      await requestPasswordReset(email.trim())
      setSent(true)
    } catch (caught) {
      setError(caught.message)
    } finally {
      setLoading(false)
    }
  }

  return <AccountLayout title="Recuperar senha">{sent ? <p className={formSuccess} role="status">Se houver uma conta ativa com esse e-mail, enviaremos um link de recuperação.</p> : <form onSubmit={submit}><label className={fieldLabel} htmlFor="recovery-email">E-mail da conta</label><input className={field} id="recovery-email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required />{error && <p className={`${formError} mt-4`} role="alert">{error}</p>}<button className={`${primaryButton} mt-5 w-full`} disabled={loading}>{loading ? 'Enviando...' : 'Enviar link de recuperação'}</button></form>}<Link to="/login" className="mt-5 inline-block text-sm font-bold text-emerald-700 hover:underline">Voltar ao login</Link></AccountLayout>
}

export function ResetPassword() {
  const { uid, token } = useParams()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (password !== confirm) { setError('A confirmação não corresponde à nova senha.'); return }
    setLoading(true)
    setError('')
    try {
      await confirmPasswordReset(uid, token, password)
      clearSession()
      setDone(true)
    } catch (caught) {
      setError(caught.message)
    } finally {
      setLoading(false)
    }
  }

  return <AccountLayout title="Definir nova senha">{done ? <p className={formSuccess} role="status">Senha redefinida com sucesso. Entre com sua nova senha.</p> : <form className="space-y-4" onSubmit={submit}><div><label className={fieldLabel} htmlFor="reset-password">Nova senha</label><input className={field} id="reset-password" type="password" autoComplete="new-password" minLength={8} value={password} onChange={(event) => setPassword(event.target.value)} required /></div><div><label className={fieldLabel} htmlFor="reset-confirm">Confirmar nova senha</label><input className={field} id="reset-confirm" type="password" autoComplete="new-password" minLength={8} value={confirm} onChange={(event) => setConfirm(event.target.value)} required /></div>{error && <p className={formError} role="alert">{error}</p>}<button className={`${primaryButton} w-full`} disabled={loading}>{loading ? 'Salvando...' : 'Salvar nova senha'}</button></form>}<Link to="/login" className="mt-5 inline-block text-sm font-bold text-emerald-700 hover:underline">Ir para o login</Link></AccountLayout>
}
