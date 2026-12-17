import { lazy, Suspense, useState } from 'react'
import { useNavigate } from 'react-router'
import { apiRequest, readApiError, SessionExpiredError } from '../lib/api'
import { fetchAIModels } from '../lib/aiModels'
import { AIModelSelect } from './AIModelSelect'
import { formError, socialSurface } from '../lib/ui'

const InsightMarkdown = lazy(() => import('./InsightMarkdown'))

function LoadingMessage({ children }) {
  return <p className="flex items-center gap-2.5 text-sm text-slate-600" role="status"><span className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-emerald-200 border-t-emerald-700" aria-hidden="true" />{children}</p>
}

function parseInsightResponse(data) {
  let content = data.details ?? data.detail
  if (typeof content === 'string') {
    const text = content.trim()
    if (!text) throw new Error('A análise retornou vazia. Tente novamente.')
    if (!text.startsWith('{')) return { analysis: text, suggestions: [] }
    try { content = JSON.parse(text) }
    catch { throw new Error('A análise retornou em formato inválido. Tente novamente.') }
  }
  const analysis = content?.progress_analyses ?? content?.analise_progresso
  const suggestions = content?.suggested_goals ?? content?.metas_sugeridas
  if (!content || typeof content !== 'object' || Array.isArray(content) || typeof analysis !== 'string' || !analysis.trim() || !Array.isArray(suggestions) || !suggestions.every((item) => typeof item === 'string' && item.trim())) {
    throw new Error('A análise retornou incompleta. Tente novamente.')
  }
  return { analysis: analysis.trim(), suggestions: suggestions.map((item) => item.trim()) }
}

export function GoalInsights() {
  const navigate = useNavigate()
  const [expanded, setExpanded] = useState(false)
  const [insight, setInsight] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [models, setModels] = useState([])
  const [selectedModel, setSelectedModel] = useState('')
  const [modelsLoading, setModelsLoading] = useState(false)
  const [modelsError, setModelsError] = useState('')

  async function loadInsight(model = selectedModel) {
    if (loading) return
    setLoading(true)
    setError('')
    setInsight(null)
    try {
      const response = await apiRequest(`/ia/insights?model=${encodeURIComponent(model)}`)
      if (!response.ok) throw new Error(await readApiError(response, 'Não foi possível carregar a análise.'))
      const data = await response.json()
      setInsight(parseInsightResponse(data))
    } catch (caughtError) {
      if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setError(caughtError.message)
    } finally { setLoading(false) }
  }

  async function loadModels() {
    if (modelsLoading) return
    setModelsLoading(true)
    setModelsError('')
    try {
      const available = await fetchAIModels()
      setModels(available)
      setSelectedModel(available[0].id)
      loadInsight(available[0].id)
    } catch (caughtError) {
      if (caughtError instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setModelsError(caughtError.message)
    } finally { setModelsLoading(false) }
  }

  function changeModel(model) {
    setSelectedModel(model)
    loadInsight(model)
  }

  function toggleExpanded() {
    setExpanded((current) => !current)
    if (!expanded && models.length === 0 && !modelsLoading && !modelsError) loadModels()
  }

  return <section className={`${socialSurface} mb-5 overflow-hidden`} aria-labelledby="goal-insights-title">
    <div className="flex flex-wrap items-center justify-between gap-3 px-3 py-2 sm:px-4">
      <div className="flex min-w-0 items-center gap-3"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-emerald-100 text-lg text-emerald-700" aria-hidden="true">✦</span><div className="min-w-0"><span className="text-[10px] font-extrabold uppercase tracking-[0.15em] text-emerald-700">LEITURA DA SUA JORNADA</span><h2 id="goal-insights-title" className="text-sm font-extrabold text-emerald-950">Análise das suas metas</h2></div></div>
      <button type="button" className="shrink-0 rounded-xl border border-emerald-200/75 bg-emerald-50/75 px-3 py-2 text-xs font-bold text-emerald-800 transition hover:bg-emerald-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-700" aria-expanded={expanded} aria-controls="goal-insights-content" onClick={toggleExpanded}>{expanded ? 'Recolher análise' : 'Ver análise'} <span aria-hidden="true">{expanded ? '↑' : '↓'}</span></button>
    </div>
    {expanded && <div id="goal-insights-content" className="border-t border-emerald-900/10 px-3 py-3 sm:px-4">
      {modelsLoading ? <LoadingMessage>Carregando modelos</LoadingMessage> : modelsError ? <div><p className={formError} role="alert">{modelsError}</p><button type="button" className="mt-3 text-xs font-bold text-emerald-700 hover:underline" onClick={loadModels}>Tentar novamente</button></div> : models.length > 0 && <>
        <div className="mb-3 max-w-sm"><AIModelSelect id="insights-model" models={models} value={selectedModel} onChange={changeModel} disabled={loading} /></div>
        {loading ? <LoadingMessage>Gerando sua análise</LoadingMessage> : error ? <div><p className={formError} role="alert">{error}</p><button type="button" className="mt-3 text-xs font-bold text-emerald-700 hover:underline" onClick={() => loadInsight()}>Tentar novamente</button></div> : insight && <Suspense fallback={<LoadingMessage>Formatando análise</LoadingMessage>}>
          <div className="rounded-2xl border border-emerald-200/70 border-l-4 border-l-emerald-500 bg-emerald-50/80 p-3 shadow-sm sm:p-4" aria-label="Análise de progresso"><span className="text-[10px] font-extrabold uppercase tracking-[0.16em] text-emerald-700">SUA ANÁLISE</span><div className="mt-3"><InsightMarkdown content={insight.analysis} /></div></div>
          {insight.suggestions.length > 0 && <div className="mt-5"><h3 className="text-sm font-extrabold text-emerald-950">Metas sugeridas para você</h3><ol className="mt-3 space-y-2">{insight.suggestions.map((suggestion, index) => <li key={`${index}-${suggestion}`} className="flex items-start gap-2.5 rounded-xl border border-emerald-900/5 bg-white/55 p-2.5"><span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-emerald-100 text-[11px] font-extrabold text-emerald-800">{index + 1}</span><div className="min-w-0"><InsightMarkdown content={suggestion} /></div></li>)}</ol></div>}
        </Suspense>}
      </>}
    </div>}
  </section>
}
