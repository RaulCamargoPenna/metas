import { fireEvent, screen, waitFor } from '@testing-library/react'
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
      'GET /api/v1/chat/messages': json({ messages: [recent], next: 'http://localhost/api/v1/chat/messages?cursor=abc%3D' }),
      'GET /api/v1/chat/messages?cursor=abc%3D': json({ messages: [older], next: null }),
      'POST /api/v1/chat/ia/stream': (options) => {
        expect(JSON.parse(options.body)).toEqual({ message: 'Como estão minhas metas?' })
        return ndjson(['{"type":"text","detail":"Olá, "}\n{"type":"te', 'xt","detail":"vamos lá"}\n{"type":"done","detail":"Olá, vamos lá!"}\n'])
      },
    })
    renderAt('/feed')
    expect(fetchMock).not.toHaveBeenCalledWith(expect.stringContaining('/chat/messages'), expect.anything())
    await user.click(screen.getByRole('button', { name: 'Abrir chat com IA' }))
    expect(await screen.findByText('Resposta recente')).toBeInTheDocument()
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
})
