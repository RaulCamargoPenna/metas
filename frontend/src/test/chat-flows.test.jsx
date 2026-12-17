import { act, fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { json, mockFetch, renderAt, signedIn } from './helpers'

const older = { id: 'old', role: 'HUMAN', message: 'Mensagem antiga', created_at: '2026-12-01T12:00:00Z' }
const recent = { id: 'new', role: 'AI', message: 'Resposta recente', created_at: '2026-12-02T12:00:00Z' }

function ndjson(chunks) {
  const encoder = new TextEncoder()
  return new Response(new ReadableStream({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(encoder.encode(chunk)))
      controller.close()
    },
  }), { headers: { 'Content-Type': 'application/x-ndjson' } })
}

describe('chat com IA', () => {
  it('carrega o histórico ao abrir, pagina pelo cursor e exibe o streaming', async () => {
    signedIn()
    const user = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/v1/feed': json({ results: [], next: null }),
      'GET /api/v1/ia/models': json({ 'modelo/a:free': { name: 'Modelo A' }, 'modelo/b:free': { name: 'Modelo B' } }),
      'GET /api/v1/chat/messages': json({ messages: [recent], next: 'http://localhost/api/v1/chat/messages?cursor=abc%3D' }),
      'GET /api/v1/chat/messages?cursor=abc%3D': json({ messages: [older], next: null }),
      'POST /api/v1/chat/ia/stream': (options) => {
        expect(JSON.parse(options.body)).toEqual({ message: 'Como estão minhas metas?', model: 'modelo/b:free' })
        return ndjson(['{"type":"text","detail":"Olá, "}\n{"type":"te', 'xt","detail":"vamos lá"}\n{"type":"done","detail":"Olá, vamos lá!"}\n'])
      },
    })
    renderAt('/feed')
    expect(fetchMock).not.toHaveBeenCalledWith(expect.stringContaining('/chat/messages'), expect.anything())
    await user.click(screen.getByRole('button', { name: 'Abrir chat com IA' }))
    expect(await screen.findByText('Resposta recente')).toBeInTheDocument()
    await user.selectOptions(screen.getByRole('combobox', { name: 'Modelo de IA' }), 'modelo/b:free')
    fireEvent.scroll(screen.getByRole('log', { name: 'Mensagens do chat' }), { target: { scrollTop: 0 } })
    await user.click(screen.getByRole('button', { name: 'Carregar mensagens anteriores' }))
    expect(await screen.findByText('Mensagem antiga')).toBeInTheDocument()
    await user.type(screen.getByRole('textbox', { name: 'Mensagem para a IA' }), 'Como estão minhas metas?')
    await user.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
    expect(await screen.findByText('Olá, vamos lá!')).toBeInTheDocument()
    expect(screen.getByText('Como estão minhas metas?')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Enviar mensagem' })).toBeDisabled())
  })

  it('mostra erro quando o stream termina sem confirmação', async () => {
    signedIn()
    const user = userEvent.setup()
    mockFetch({
      'GET /api/v1/feed': json({ results: [], next: null }),
      'GET /api/v1/ia/models': json({ 'modelo/a:free': { name: 'Modelo A' } }),
      'GET /api/v1/chat/messages': json({ messages: [], next: null }),
      'POST /api/v1/chat/ia/stream': ndjson(['{"type":"text","detail":"Incompleto"}\n']),
    })
    renderAt('/feed')
    await user.click(screen.getByRole('button', { name: 'Abrir chat com IA' }))
    await screen.findByText('Vamos conversar?')
    await user.type(screen.getByRole('textbox', { name: 'Mensagem para a IA' }), 'Oi')
    await user.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('A resposta foi interrompida')
    expect(screen.getByRole('button', { name: 'Recarregar conversa' })).toBeInTheDocument()
  })

  it('mostra as ferramentas durante o stream e agrupa chamadas repetidas', async () => {
    signedIn()
    const user = userEvent.setup()
    const encoder = new TextEncoder()
    let controller
    mockFetch({
      'GET /api/v1/feed': json({ results: [], next: null }),
      'GET /api/v1/ia/models': json({ 'modelo/a:free': { name: 'Modelo A' } }),
      'GET /api/v1/chat/messages': json({ messages: [], next: null }),
      'POST /api/v1/chat/ia/stream': () => new Response(new ReadableStream({ start(streamController) { controller = streamController } }), { headers: { 'Content-Type': 'application/x-ndjson' } }),
    })
    renderAt('/feed')
    await user.click(screen.getByRole('button', { name: 'Abrir chat com IA' }))
    await screen.findByText('Vamos conversar?')
    await user.type(screen.getByRole('textbox', { name: 'Mensagem para a IA' }), 'Como estão minhas metas?')
    await user.click(screen.getByRole('button', { name: 'Enviar mensagem' }))
    await waitFor(() => expect(controller).toBeDefined())

    await act(async () => { controller.enqueue(encoder.encode('{"type":"tool","detail":"tool_goals_information({}"}\n{"type":"tool","detail":"tool_goals_information({}"}\n{"type":"tool","detail":"retrieve_chat_history({}"}\n')) })
    expect(screen.getByText('Chamadas às ferramentas')).toBeInTheDocument()
    expect(screen.getByText(/Consultando suas metas/).closest('li')).toHaveTextContent('×2')
    expect(screen.getByText(/Consultando o histórico da conversa/).closest('li')).toBeInTheDocument()
    expect(screen.queryByText('Pensando…')).not.toBeInTheDocument()

    await act(async () => { controller.enqueue(encoder.encode('{"type":"done","detail":"Você tem uma meta."}\n')); controller.close() })
    expect(await screen.findByText('Você tem uma meta.')).toBeInTheDocument()
  })
})
