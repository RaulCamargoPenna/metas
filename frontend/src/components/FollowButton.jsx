import { useState } from 'react'
import { useNavigate } from 'react-router'
import { apiRequest, readApiError, SessionExpiredError } from '../lib/api'
import { formError, primaryButton } from '../lib/ui'

export function FollowButton({ username, following, onChange }) {
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function toggle() {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const next = !following
      const response = await apiRequest(`/users/${encodeURIComponent(username)}/follow`, { method: next ? 'POST' : 'DELETE' })
      if (!response.ok) throw new Error(await readApiError(response, 'Não foi possível atualizar quem você segue.'))
      onChange(next)
    } catch (caughtError) {
      if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setError(caughtError.message)
    } finally { setBusy(false) }
  }

  return <div><button type="button" className={primaryButton} aria-pressed={following} disabled={busy} onClick={toggle}>{busy ? 'Aguarde...' : following ? 'Seguindo · Deixar de seguir' : 'Seguir'}</button>{error && <p className={`${formError} mt-2`} role="alert">{error}</p>}</div>
}
