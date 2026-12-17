import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { fetchChatPage, streamChat } from '../lib/chat'
import { fetchAIModels } from '../lib/aiModels'
import { AIModelSelect } from './AIModelSelect'
import { SessionExpiredError } from '../lib/api'
import { glassSoft } from '../lib/ui'

const timeFormatter = new Intl.DateTimeFormat('pt-BR', { hour: '2-digit', minute: '2-digit' })
const toolLabels = {
  tool_goals_information: 'Consultando suas metas',
  retrieve_chat_history: 'Consultando o histórico da conversa',
  retrieve_comments_information: 'Consultando comentários',
}

function addToolCall(calls = [], detail) {
  const name = String(detail || '').split('(')[0].trim() || 'Ferramenta'
  const existing = calls.find((call) => call.name === name)
  return existing
    ? calls.map((call) => call.name === name ? { ...call, count: call.count + 1 } : call)
    : [...calls, { name, count: 1 }]
}

function mergeMessages(older, current) {
  const ids = new Set(older.map((message) => message.id))
  return [...older, ...current.filter((message) => !ids.has(message.id))]
}

export function AIChat() {
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [messages, setMessages] = useState([])
  const [nextCursor, setNextCursor] = useState(null)
  const [showOlder, setShowOlder] = useState(false)
  const [loading, setLoading] = useState(false)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [sending, setSending] = useState(false)
  const [draft, setDraft] = useState('')
  const [error, setError] = useState('')
  const [models, setModels] = useState([])
  const [selectedModel, setSelectedModel] = useState('')
  const [modelsLoading, setModelsLoading] = useState(false)
  const [modelsError, setModelsError] = useState('')
  const listRef = useRef(null)
  const scrollMode = useRef(null)
  const textareaRef = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    function onEscape(event) {
      if (event.key === 'Escape') setOpen(false)
    }
    window.addEventListener('keydown', onEscape)
    return () => window.removeEventListener('keydown', onEscape)
  }, [open])

  useEffect(() => {
    const list = listRef.current
    if (!list || !scrollMode.current) return
    if (scrollMode.current.type === 'older') {
      list.scrollTop = list.scrollHeight - scrollMode.current.height + scrollMode.current.top
    } else {
      list.scrollTop = list.scrollHeight
    }
    scrollMode.current = null
  }, [messages, open])

  async function loadMessages() {
    if (loading) return
    setLoading(true)
    setError('')
    try {
      const page = await fetchChatPage()
      scrollMode.current = { type: 'bottom' }
      setMessages(page.messages)
      setNextCursor(page.next)
      setShowOlder(false)
      setLoaded(true)
    } catch (caught) {
      if (caught instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setError(caught.message)
    } finally { setLoading(false) }
  }

  async function loadOlder() {
    if (!nextCursor || loadingOlder) return
    setLoadingOlder(true)
    setError('')
    try {
      const page = await fetchChatPage(nextCursor)
      const list = listRef.current
      scrollMode.current = { type: 'older', height: list?.scrollHeight || 0, top: list?.scrollTop || 0 }
      setMessages((current) => mergeMessages(page.messages, current))
      setNextCursor(page.next)
      setShowOlder(Boolean(page.next))
    } catch (caught) {
      if (caught instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setError(caught.message)
    } finally { setLoadingOlder(false) }
  }

  async function loadModels() {
    if (modelsLoading) return
    setModelsLoading(true)
    setModelsError('')
    try {
      const available = await fetchAIModels()
      setModels(available)
      setSelectedModel(available[0].id)
    } catch (caught) {
      if (caught instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setModelsError(caught.message)
    } finally { setModelsLoading(false) }
  }

  function toggleChat() {
    if (open) { setOpen(false); return }
    setOpen(true)
    if (!loaded) loadMessages()
    else scrollMode.current = { type: 'bottom' }
    if (models.length === 0 && !modelsLoading && !modelsError) loadModels()
    setTimeout(() => textareaRef.current?.focus(), 0)
  }

  async function sendMessage(event) {
    event.preventDefault()
    const content = draft.trim()
    if (!content || sending || !loaded || !selectedModel) return
    const humanId = `local-human-${Date.now()}`
    const aiId = `local-ai-${Date.now()}`
    setDraft('')
    setError('')
    setSending(true)
    scrollMode.current = { type: 'bottom' }
    setMessages((current) => [...current, { id: humanId, role: 'HUMAN', message: content }, { id: aiId, role: 'AI', message: '', pending: true }])
    try {
      await streamChat(content, selectedModel, (item) => {
        scrollMode.current = { type: 'bottom' }
        setMessages((current) => current.map((message) => message.id === aiId ? {
          ...message,
          ...(item.type === 'tool' ? { toolCalls: addToolCall(message.toolCalls, item.detail) } : {
            message: item.type === 'done' ? item.detail : message.message + item.detail,
            pending: item.type !== 'done',
          }),
        } : message))
      })
    } catch (caught) {
      setMessages((current) => current.flatMap((message) => message.id !== aiId ? [message] : message.message || message.toolCalls?.length ? [{ ...message, pending: false }] : []))
      if (caught instanceof SessionExpiredError) navigate('/login', { replace: true })
      else setError(`${caught.message} Sua mensagem pode ter sido salva. Recarregue a conversa para conferir.`)
    } finally { setSending(false) }
  }

  return <div className="fixed bottom-4 left-4 z-[70] sm:bottom-6 sm:left-6">
    {open && <section id="ai-chat-panel" className={`${glassSoft} mb-3 flex h-[min(38rem,calc(100dvh-6.5rem))] w-[min(24rem,calc(100vw-2rem))] flex-col overflow-hidden bg-white/85 shadow-[0_24px_70px_-20px_rgba(20,69,48,0.38)]`} aria-label="Conversa com a IA">
      <header className="flex items-center justify-between gap-3 border-b border-emerald-900/10 bg-emerald-50/70 px-4 py-3"><div className="flex items-center gap-2.5"><span className="grid h-9 w-9 place-items-center rounded-xl bg-emerald-900 text-lg text-white" aria-hidden="true">✦</span><div><h2 className="text-sm font-extrabold text-emerald-950">Assistente de metas</h2><p className="text-[11px] text-slate-500">Converse sobre sua jornada</p></div></div><button type="button" onClick={() => setOpen(false)} className="grid h-8 w-8 place-items-center rounded-lg text-xl text-slate-500 hover:bg-white/70" aria-label="Fechar chat">×</button></header>
      <div className="border-b border-emerald-900/10 bg-white/55 px-4 py-2"><AIModelSelect id="chat-model" models={models} value={selectedModel} onChange={setSelectedModel} disabled={sending || modelsLoading} />{modelsLoading && <p className="mt-1 text-[11px] text-slate-500" role="status">Carregando modelos</p>}{modelsError && <p className="mt-1 text-[11px] text-rose-700" role="alert">{modelsError} <button type="button" onClick={loadModels} className="font-bold underline">Tentar novamente</button></p>}</div>
      <div ref={listRef} onScroll={(event) => { if (nextCursor && event.currentTarget.scrollTop < 80) setShowOlder(true) }} className="min-h-0 flex-1 space-y-3 overflow-y-auto px-3 py-4 sm:px-4" role="log" aria-label="Mensagens do chat" aria-live="polite">
        {nextCursor && showOlder && <div className="text-center"><button type="button" disabled={loadingOlder} onClick={loadOlder} className="rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-800 hover:bg-emerald-100 disabled:opacity-60">{loadingOlder ? 'Carregando' : 'Carregar mensagens anteriores'}</button></div>}
        {loading && <p className="py-5 text-center text-xs text-slate-500" role="status">Carregando conversa</p>}
        {!loading && loaded && messages.length === 0 && <div className="py-12 text-center"><p className="text-2xl text-emerald-700" aria-hidden="true">✦</p><p className="mt-2 text-sm font-bold text-emerald-950">Vamos conversar?</p><p className="mt-1 text-xs text-slate-500">Pergunte sobre suas metas e seus próximos passos.</p></div>}
        {messages.map((message) => <div key={message.id} className={`flex ${message.role === 'HUMAN' ? 'justify-end' : 'justify-start'}`}><div className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-sm leading-6 shadow-sm ${message.role === 'HUMAN' ? 'rounded-br-sm bg-emerald-900 text-white' : 'rounded-bl-sm border border-emerald-900/5 bg-white/90 text-slate-700'}`}>
          {message.toolCalls?.length > 0 && <div className="mb-2 border-b border-emerald-900/10 pb-2"><p className="mb-1 text-[10px] font-bold uppercase tracking-wide text-emerald-800">Chamadas às ferramentas</p><ul className="space-y-1">{message.toolCalls.map((call) => <li key={call.name} className="flex items-center gap-1.5 text-xs text-slate-600"><span className="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" aria-hidden="true" /><span className="min-w-0 break-words">{toolLabels[call.name] || call.name} <code className="text-[10px] text-slate-400">{call.name}</code></span>{call.count > 1 && <span className="shrink-0 font-bold text-emerald-800">×{call.count}</span>}</li>)}</ul></div>}
          {(message.message || (message.pending && !message.toolCalls?.length)) && <p className="whitespace-pre-wrap break-words">{message.message || 'Aguardando resposta da IA'}</p>}
          {message.created_at && <time dateTime={message.created_at} className={`mt-1 block text-[10px] ${message.role === 'HUMAN' ? 'text-emerald-100' : 'text-slate-400'}`}>{timeFormatter.format(new Date(message.created_at))}</time>}
        </div></div>)}
      </div>
      {error && <div className="border-t border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-700" role="alert">{error} <button type="button" onClick={loadMessages} className="font-bold underline">Recarregar conversa</button></div>}
      <form onSubmit={sendMessage} className="flex items-end gap-2 border-t border-emerald-900/10 bg-white/70 p-3"><textarea ref={textareaRef} value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form?.requestSubmit() } }} rows={1} maxLength={4000} placeholder="Escreva sua mensagem" aria-label="Mensagem para a IA" disabled={!loaded || sending || !selectedModel} className="max-h-28 min-h-10 flex-1 resize-y rounded-xl border border-emerald-900/10 bg-white px-3 py-2 text-sm outline-none placeholder:text-slate-400 focus:border-emerald-500" /><button type="submit" disabled={!draft.trim() || !loaded || sending || !selectedModel} aria-label="Enviar mensagem" className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-emerald-900 text-white transition hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-40"><svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="m4 12 16-8-4 16-4-7-8-1Zm8 1 8-9" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" /></svg></button></form>
    </section>}
    <button type="button" onClick={toggleChat} aria-label={open ? 'Recolher chat com IA' : 'Abrir chat com IA'} aria-expanded={open} aria-controls="ai-chat-panel" className="grid h-14 w-14 place-items-center rounded-2xl border border-white/50 bg-emerald-900 text-2xl text-white shadow-[0_12px_30px_-8px_rgba(9,72,48,0.55)] transition hover:-translate-y-0.5 hover:bg-emerald-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-700">{open ? '↓' : '✦'}</button>
  </div>
}
