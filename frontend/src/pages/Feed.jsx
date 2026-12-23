import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { DashboardHeader } from '../components/DashboardHeader'
import { GoalFilters } from '../components/GoalFilters'
import { GoalLikeButton } from '../components/GoalLikeButton'
import { ArrowIcon } from '../components/Navbar'
import { UserAvatar } from '../components/UserAvatar'
import { apiRequest, fetchCollection, hasSession, readApiError, SessionExpiredError } from '../lib/api'
import { buildGoalFilterQuery, emptyGoalFilters } from '../lib/goalFilters'
import { formError, kicker, pageWidth, primaryButton, socialAction, socialInset, socialSurface } from '../lib/ui'

const dateFormatter = new Intl.DateTimeFormat('pt-BR', { day: 'numeric', month: 'short', year: 'numeric' })

async function fetchFeedPage(query = '') {
  const response = await apiRequest(`/feed${query}`)
  if (!response.ok) throw new Error(await readApiError(response, 'Não foi possível carregar o feed.'))
  const data = await response.json()
  if (!Array.isArray(data.results)) throw new Error('A resposta do feed está incompleta.')
  if (data.results.some((goal) => !goal.id || !goal.name)) throw new Error('A resposta do feed está sem o identificador ou o nome das metas.')
  return { results: data.results, next: data.next ? new URL(data.next, window.location.origin).search : null }
}

function appendGoals(current, incoming) {
  const knownIds = new Set(current.map((goal) => goal.id))
  return [...current, ...incoming.filter((goal) => !knownIds.has(goal.id))]
}

export function PublicGoalPost({ goal }) {
  const navigate = useNavigate()
  const [commentsOpen, setCommentsOpen] = useState(false)
  const [commentsLoaded, setCommentsLoaded] = useState(false)
  const [commentsLoading, setCommentsLoading] = useState(false)
  const [commentsError, setCommentsError] = useState('')
  const [comments, setComments] = useState([])
  const [commentText, setCommentText] = useState('')
  const [submittingComment, setSubmittingComment] = useState(false)
  const [commentError, setCommentError] = useState('')
  const progress = Math.max(0, Math.min(100, Number(goal.progress) || 0))
  const taskCount = Math.max(0, Number(goal.total_tasks ?? (Array.isArray(goal.tasks) ? goal.tasks.length : goal.tasks)) || 0)
  const owner = goal.owner ?? goal.user

  async function loadComments() {
    if (commentsLoading) return
    setCommentsLoading(true)
    setCommentsError('')
    try {
      const data = await fetchCollection(`/public/comment?goal=${encodeURIComponent(goal.id)}`)
      setComments(data)
      setCommentsLoaded(true)
    } catch (caughtError) {
      if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setCommentsError(caughtError.message)
    } finally { setCommentsLoading(false) }
  }

  function toggleComments() {
    setCommentsOpen((open) => !open)
    if (!commentsOpen && !commentsLoaded) loadComments()
  }

  async function submitComment(event) {
    event.preventDefault()
    if (!commentText.trim() || submittingComment) return
    setSubmittingComment(true)
    setCommentError('')
    try {
      const response = await apiRequest('/public/comment', { method: 'POST', body: { goal: goal.id, comment: commentText.trim() } })
      if (!response.ok) throw new Error(await readApiError(response, 'Não foi possível publicar o comentário.'))
      const created = await response.json()
      setComments((current) => [...current, created])
      setCommentText('')
    } catch (caughtError) {
      if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setCommentError(caughtError.message)
    } finally { setSubmittingComment(false) }
  }

  return (
    <article className={`${socialSurface} overflow-hidden`} aria-label={`Publicação de ${owner}: ${goal.name}`}>
      <div className="flex items-center gap-3 px-5 pt-5 sm:px-6 sm:pt-6">
        <UserAvatar username={owner} image={goal.image} className="h-11 w-11 text-sm" />
        <div className="min-w-0 flex-1"><Link to={`/p/${encodeURIComponent(owner)}`} className="truncate text-sm font-extrabold text-emerald-950 hover:underline">{owner}</Link><p className="mt-0.5 text-xs text-slate-500">Compartilhou uma meta{goal.created_at && <> · <time dateTime={goal.created_at}>{dateFormatter.format(new Date(goal.created_at))}</time></>}</p></div>
        <span className="rounded-full bg-emerald-100/75 px-3 py-1 text-[10px] font-extrabold text-emerald-800">Pública</span>
      </div>
      <div className="px-5 py-5 sm:px-6">
        <h2 className="text-xl font-extrabold leading-snug tracking-[-0.04em] text-emerald-950 sm:text-2xl">{goal.name}</h2>
        <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">{goal.description}</p>
        <div className={`${socialInset} mt-5 p-4`}>
          <div className="flex items-center justify-between gap-3 text-xs"><span className="font-bold text-emerald-900">{taskCount} {taskCount === 1 ? 'tarefa' : 'tarefas'}</span><span className="font-semibold text-slate-600">Progresso <strong className="ml-1 text-emerald-700">{Math.round(progress)}%</strong></span></div>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-emerald-100"><span className="block h-full rounded-full bg-gradient-to-r from-emerald-300 to-emerald-600" style={{ width: `${progress}%` }} /></div>
        </div>
      </div>
      <div className="mx-5 flex items-center justify-between border-t border-emerald-900/10 py-2 text-xs text-slate-500 sm:mx-6">
        <span>{commentsLoaded ? `${comments.length} ${comments.length === 1 ? 'comentário' : 'comentários'}` : 'Converse sobre esta meta'}</span>
        <Link to={`/feed/${goal.id}`} className="font-bold text-emerald-800 hover:underline">Ver detalhes</Link>
      </div>
      <div className="mx-5 flex items-center gap-2 border-t border-emerald-900/10 py-2 sm:mx-6">
        <GoalLikeButton goalId={goal.id} totalLikes={goal.total_likes} alreadyLiked={goal.already_liked} variant="social" />
        <button type="button" className={`${socialAction} flex-1`} aria-expanded={commentsOpen} aria-controls={`comments-${goal.id}`} onClick={toggleComments}><span aria-hidden="true">▤</span> Comentar</button>
        <Link to={`/feed/${goal.id}`} className={`${socialAction} flex-1`}>Ver meta <ArrowIcon diagonal /></Link>
      </div>
      {commentsOpen && <section id={`comments-${goal.id}`} className="border-t border-emerald-900/10 bg-emerald-50/30 px-5 py-5 sm:px-6" aria-label={`Comentários de ${goal.name}`}>
        <div className="flex items-center justify-between gap-3"><h3 className="text-sm font-extrabold text-emerald-950">Comentários</h3>{commentsLoaded && <button type="button" className="text-xs font-bold text-emerald-700 hover:underline" onClick={loadComments} disabled={commentsLoading}>Atualizar</button>}</div>
        {commentsLoading ? <p className="mt-4 text-sm text-slate-500" role="status">Carregando comentários...</p> : commentsError ? <div className="mt-4"><p className={formError} role="alert">{commentsError}</p><button type="button" className="mt-3 text-xs font-bold text-emerald-700 hover:underline" onClick={loadComments}>Tentar novamente</button></div> : commentsLoaded && (comments.length === 0 ? <p className="mt-4 text-sm text-slate-500">Seja a primeira pessoa a comentar.</p> : <div className="mt-4 space-y-4">{comments.map((comment) => <div key={comment.id} className="flex items-start gap-2.5"><UserAvatar username={comment.user} className="h-8 w-8 shrink-0 text-[10px]" /><div className="min-w-0 rounded-2xl bg-white/75 px-3.5 py-2.5"><div className="flex flex-wrap items-baseline gap-x-2"><strong className="text-xs text-emerald-950">{comment.user}</strong>{comment.created_at && <time dateTime={comment.created_at} className="text-[10px] text-slate-500">{dateFormatter.format(new Date(comment.created_at))}</time>}</div><p className="mt-1 whitespace-pre-wrap text-sm leading-5 text-slate-700">{comment.comment}</p></div></div>)}</div>)}
        {commentsLoaded && <form className="mt-5 flex items-end gap-2" onSubmit={submitComment}><label className="sr-only" htmlFor={`comment-${goal.id}`}>Escreva um comentário em {goal.name}</label><textarea id={`comment-${goal.id}`} className="min-h-11 min-w-0 flex-1 resize-y rounded-2xl border border-emerald-900/10 bg-white/80 px-4 py-3 text-sm text-slate-800 outline-none placeholder:text-slate-400 focus:border-emerald-400 focus:ring-4 focus:ring-emerald-200/50" rows={1} maxLength={250} value={commentText} onChange={(event) => setCommentText(event.target.value)} placeholder="Escreva um comentário..." /><button type="submit" className={primaryButton} disabled={submittingComment || !commentText.trim()}>{submittingComment ? 'Enviando...' : 'Publicar'}</button></form>}
        {commentError && <p className={`${formError} mt-3`} role="alert">{commentError}</p>}
      </section>}
    </article>
  )
}

export function Feed() {
  const navigate = useNavigate()
  const [goals, setGoals] = useState([])
  const [filters, setFilters] = useState(emptyGoalFilters)
  const [filterQuery, setFilterQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [nextPage, setNextPage] = useState(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const [pageError, setPageError] = useState('')
  const [hasScrolled, setHasScrolled] = useState(() => window.scrollY > 0)
  const sentinelRef = useRef(null)
  const loadingMoreRef = useRef(false)
  const mountedRef = useRef(false)
  const filterQueryRef = useRef('')

  useEffect(() => {
    mountedRef.current = true
    return () => { mountedRef.current = false }
  }, [])

  useEffect(() => {
    const onScroll = () => setHasScrolled(true)
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      const nextQuery = buildGoalFilterQuery(filters)
      if (nextQuery === filterQuery) return
      filterQueryRef.current = nextQuery
      loadingMoreRef.current = false
      setGoals([])
      setNextPage(null)
      setLoading(true)
      setLoadingMore(false)
      setError('')
      setPageError('')
      setHasScrolled(false)
      setFilterQuery(nextQuery)
    }, 350)
    return () => window.clearTimeout(timeout)
  }, [filters, filterQuery])

  useEffect(() => {
    let active = true
    async function loadFeed() {
      try {
        const page = await fetchFeedPage(filterQuery)
        if (active) {
          setGoals(page.results)
          setNextPage(page.next)
        }
      }
      catch (caughtError) { if (!active) return; if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true }); else setError(caughtError.message) }
      finally { if (active) setLoading(false) }
    }
    if (hasSession()) loadFeed()
    return () => { active = false }
  }, [filterQuery, navigate])

  const loadMore = useCallback(async () => {
    if (!nextPage || loadingMoreRef.current) return
    const requestedFilter = filterQuery
    loadingMoreRef.current = true
    setLoadingMore(true)
    setPageError('')
    try {
      const page = await fetchFeedPage(nextPage)
      if (!mountedRef.current || filterQueryRef.current !== requestedFilter) return
      setGoals((current) => appendGoals(current, page.results))
      setNextPage(page.next)
    } catch (caughtError) {
      if (!mountedRef.current || filterQueryRef.current !== requestedFilter) return
      if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setPageError(caughtError.message)
    } finally {
      if (filterQueryRef.current === requestedFilter) {
        loadingMoreRef.current = false
        if (mountedRef.current) setLoadingMore(false)
      }
    }
  }, [filterQuery, nextPage, navigate])

  useEffect(() => {
    if (!hasScrolled || !nextPage || !sentinelRef.current || typeof IntersectionObserver === 'undefined') return undefined
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        observer.disconnect()
        loadMore()
      }
    }, { rootMargin: '300px' })
    observer.observe(sentinelRef.current)
    return () => observer.disconnect()
  }, [hasScrolled, nextPage, loadMore])

  if (!hasSession()) return <Navigate to="/login" replace />

  function updateFilters(event) {
    const { name, value } = event.target
    setFilters((current) => ({ ...current, [name]: value }))
  }

  return (
    <div className="min-h-screen pb-20"><DashboardHeader /><main className={`${pageWidth} pt-8`}>
      <div className="grid items-start gap-6 lg:grid-cols-[190px_minmax(0,1fr)_220px] xl:grid-cols-[220px_minmax(0,1fr)_240px]">
        <aside className="hidden lg:sticky lg:top-6 lg:block" aria-label="Atalhos da comunidade"><nav className="space-y-1 text-sm font-bold"><Link to="/feed" className={`${socialAction} w-full justify-start bg-emerald-100/70 text-emerald-900`}>✳ <span>Feed</span></Link><Link to="/metas" className={`${socialAction} w-full justify-start`}>◎ <span>Minhas metas</span></Link><Link to="/metas/nova" className={`${socialAction} w-full justify-start`}>＋ <span>Criar meta</span></Link><Link to="/design-system" className={`${socialAction} w-full justify-start`}>◈ <span>Design system</span></Link></nav></aside>
        <div className="min-w-0"><div className="px-1"><span className={kicker}>COMUNIDADE</span><h1 className="mt-2 text-3xl font-extrabold tracking-[-0.05em] text-emerald-950 sm:text-4xl">Feed da comunidade</h1><p className="mt-2 text-sm leading-6 text-slate-600">Acompanhe metas, celebre avanços e converse sem sair do feed.</p></div>
          <div className={`${socialSurface} mt-6 p-4 sm:p-5`}><div className="mb-4 flex items-center justify-between"><h2 className="text-sm font-extrabold text-emerald-950">Encontre uma meta</h2><span className="text-xs text-slate-500">Busque na comunidade</span></div><GoalFilters filters={filters} onChange={updateFilters} /></div>
          {loading ? <div className={`${socialSurface} mt-5 grid min-h-56 place-items-center text-sm text-slate-500`} role="status">Carregando metas da comunidade...</div> : error ? <div className={`${socialSurface} mt-5 flex min-h-56 flex-col items-center justify-center gap-4 p-8 text-center text-sm text-rose-700`} role="alert"><p>{error}</p><button type="button" className={primaryButton} onClick={() => window.location.reload()}>Tentar novamente</button></div> : <>
            {goals.length === 0 ? <div className={`${socialSurface} mt-5 flex min-h-56 flex-col items-center justify-center p-8 text-center`}><span className="text-4xl text-emerald-400">✳</span><h2 className="mt-2 text-lg font-extrabold text-emerald-950">{filterQuery ? 'Nenhuma meta encontrada.' : 'Ainda não há metas públicas.'}</h2><p className="mt-2 text-xs text-slate-500">{filterQuery ? 'Tente ajustar os filtros.' : 'Quando a comunidade compartilhar metas, elas aparecerão aqui.'}</p></div> : <div className="mt-5 space-y-5">{goals.map((goal) => <PublicGoalPost key={goal.id} goal={goal} />)}</div>}
            {nextPage && <div ref={sentinelRef} className="mt-8 flex flex-col items-center gap-3" aria-live="polite">{pageError && <p className={formError} role="alert">{pageError}</p>}<button type="button" className={primaryButton} onClick={loadMore} disabled={loadingMore}>{loadingMore ? 'Carregando mais metas...' : pageError ? 'Tentar novamente' : 'Carregar mais metas'}</button></div>}
          </>}
        </div>
        <aside className="hidden lg:sticky lg:top-6 lg:block" aria-label="Sobre a comunidade"><div className={`${socialSurface} p-5`}><span className={kicker}>SEU PRÓXIMO PASSO</span><h2 className="mt-3 text-lg font-extrabold leading-tight text-emerald-950">Compartilhe uma meta com a comunidade.</h2><p className="mt-3 text-xs leading-5 text-slate-600">Uma jornada fica mais leve quando outras pessoas acompanham você.</p><Link to="/metas/nova" className={`${primaryButton} mt-5 w-full`}>Criar meta</Link></div><Link to="/design-system" className="mt-5 block px-2 text-xs font-bold text-slate-500 hover:text-emerald-800">Conheça o design system →</Link></aside>
      </div>
    </main></div>
  )
}
