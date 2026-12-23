import { useEffect, useState } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import { DashboardHeader } from '../components/DashboardHeader'
import { FollowButton } from '../components/FollowButton'
import { UserAvatar } from '../components/UserAvatar'
import { apiRequest, fetchCollection, hasSession, readApiError, SessionExpiredError } from '../lib/api'
import { formError, glass, kicker, pageWidth, socialSurface } from '../lib/ui'

export function PublicProfile() {
  const { username } = useParams()
  return <PublicProfileContent key={username} username={username} />
}

function PublicProfileContent({ username }) {
  const navigate = useNavigate()
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [list, setList] = useState(null)
  const [people, setPeople] = useState([])
  const [listError, setListError] = useState('')
  const [listLoading, setListLoading] = useState(false)

  useEffect(() => {
    let active = true
    async function loadProfile() {
      try {
        const response = await apiRequest(`/users/${encodeURIComponent(username)}`)
        if (!response.ok) throw new Error(response.status === 404 ? 'Este perfil não foi encontrado.' : await readApiError(response, 'Não foi possível carregar o perfil.'))
        const data = await response.json()
        if (active) setProfile(data)
      } catch (caughtError) {
        if (!active) return
        if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true })
        else setError(caughtError.message)
      } finally { if (active) setLoading(false) }
    }
    if (hasSession()) loadProfile()
    return () => { active = false }
  }, [username, navigate])

  if (!hasSession()) return <Navigate to="/login" replace />

  async function showList(relation) {
    if (list === relation) { setList(null); return }
    setList(relation)
    setPeople([])
    setListError('')
    setListLoading(true)
    try {
      setPeople(await fetchCollection(`/users/${encodeURIComponent(username)}/${relation}`))
    } catch (caughtError) {
      if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setListError(caughtError.message)
    } finally { setListLoading(false) }
  }

  const name = [profile?.first_name, profile?.last_name].filter(Boolean).join(' ') || profile?.username

  return <div className="min-h-screen pb-20"><DashboardHeader /><main className={`${pageWidth} pt-9`}>
    <Link to="/feed" className="text-xs font-bold text-emerald-700 hover:text-emerald-900">← Voltar para o feed</Link>
    {loading ? <div className={`${glass} mt-8 p-8 text-sm text-slate-500`} role="status">Carregando perfil...</div> : error ? <p className={`${formError} mt-8`} role="alert">{error}</p> : profile && <div className={`${socialSurface} mx-auto mt-8 max-w-2xl p-6 sm:p-8`}>
      <span className={kicker}>PESSOA DA COMUNIDADE</span>
      <div className="mt-5 flex flex-wrap items-center gap-4"><UserAvatar username={profile.username} image={profile.image} className="h-20 w-20 text-xl" /><div className="min-w-0 flex-1"><h1 className="text-2xl font-extrabold text-emerald-950">{name}</h1><p className="text-sm text-slate-500">@{profile.username}</p></div>{!profile.is_self && <FollowButton username={profile.username} following={profile.is_following} onChange={(following) => setProfile((current) => ({ ...current, is_following: following, followers_count: Math.max(0, current.followers_count + (following ? 1 : -1)) }))} />}</div>
      {profile.bio && <p className="mt-6 whitespace-pre-wrap text-sm leading-6 text-slate-700">{profile.bio}</p>}
      <div className="mt-6 flex flex-wrap gap-3 border-t border-emerald-900/10 pt-5"><button type="button" className="text-sm font-bold text-emerald-800 hover:underline" onClick={() => showList('followers')}>{profile.followers_count} {profile.followers_count === 1 ? 'seguidor' : 'seguidores'}</button><button type="button" className="text-sm font-bold text-emerald-800 hover:underline" onClick={() => showList('following')}>{profile.following_count} seguindo</button></div>
      {list && <section className="mt-5" aria-label={list === 'followers' ? 'Seguidores' : 'Seguindo'}><h2 className="text-sm font-extrabold text-emerald-950">{list === 'followers' ? 'Seguidores' : 'Seguindo'}</h2>{listLoading ? <p className="mt-3 text-sm text-slate-500" role="status">Carregando pessoas...</p> : listError ? <p className={`${formError} mt-3`} role="alert">{listError}</p> : people.length === 0 ? <p className="mt-3 text-sm text-slate-500">Nenhuma pessoa nesta lista.</p> : <ul className="mt-3 space-y-2">{people.map((person) => <li key={person.username}><Link to={`/p/${encodeURIComponent(person.username)}`} className="flex items-center gap-3 rounded-xl bg-white/60 p-2 text-sm font-bold text-emerald-900 hover:bg-white"><UserAvatar username={person.username} image={person.image} className="h-9 w-9 text-xs" />@{person.username}</Link></li>)}</ul>}</section>}
    </div>}
  </main></div>
}
