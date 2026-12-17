import { apiRequest, readApiError } from './api'

export async function fetchChatPage(cursor = '') {
  const path = cursor ? `/chat/messages?cursor=${encodeURIComponent(cursor)}` : '/chat/messages'
  const response = await apiRequest(path)
  if (!response.ok) throw new Error(await readApiError(response, 'Não foi possível carregar a conversa.'))
  const data = await response.json()
  if (!Array.isArray(data.messages)) throw new Error('O histórico da conversa veio incompleto.')
  const next = data.next ? new URL(data.next, window.location.origin).searchParams.get('cursor') : null
  return { messages: data.messages, next }
}

export async function streamChat(message, model, onEvent) {
  const response = await apiRequest('/chat/ia/stream', { method: 'POST', body: { message, model } })
  if (!response.ok) throw new Error(await readApiError(response, 'Não foi possível enviar a mensagem.'))
  if (!response.body) throw new Error('O servidor não iniciou a resposta em tempo real.')

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let pending = ''
  let completed = false

  function handleLine(line) {
    if (!line.trim()) return
    let event
    try { event = JSON.parse(line) }
    catch { throw new Error('A resposta do chat veio em formato inválido.') }
    if (event.type === 'error') throw new Error(event.detail || 'A IA não conseguiu responder agora.')
    if (event.type === 'done') completed = true
    if (event.type === 'text' || event.type === 'tool' || event.type === 'done') onEvent(event)
  }

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      pending += decoder.decode(value, { stream: true })
      const lines = pending.split('\n')
      pending = lines.pop()
      lines.forEach(handleLine)
    }
    pending += decoder.decode()
    handleLine(pending)
    if (!completed) throw new Error('A resposta foi interrompida. Abra o chat novamente para conferir a conversa.')
  } finally {
    reader.releaseLock()
  }
}
