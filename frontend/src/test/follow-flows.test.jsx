import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { json, mockFetch, renderAt, signedIn } from './helpers'

const person = { username: 'bruno', first_name: 'Bruno', last_name: '', image: null, bio: 'Minhas metas', followers_count: 2, following_count: 1, is_following: false, is_self: false }
const goal = { id: 'goal-1', name: 'Correr', owner: 'bruno', description: '', progress: 0, total_tasks: 0, total_likes: 0, already_liked: false }

describe('seguir pessoas', () => {
  it('abre o perfil pelo feed e permite seguir e deixar de seguir', async () => {
    signedIn()
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/v1/feed': json({ results: [goal], next: null }),
      'GET /api/v1/users/bruno': json(person),
      'POST /api/v1/users/bruno/follow': json({ following: true }, 201),
      'DELETE /api/v1/users/bruno/follow': new Response(null, { status: 204 }),
    })

    renderAt('/feed')
    await browser.click(await screen.findByRole('link', { name: 'bruno' }))
    expect(await screen.findByRole('heading', { name: 'Bruno' })).toBeInTheDocument()
    await browser.click(screen.getByRole('button', { name: 'Seguir', exact: true }))
    expect(await screen.findByRole('button', { name: /Seguindo · Deixar de seguir/ })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: '3 seguidores' })).toBeInTheDocument()
    await browser.click(screen.getByRole('button', { name: /Seguindo · Deixar de seguir/ }))
    expect(await screen.findByRole('button', { name: 'Seguir', exact: true })).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByRole('button', { name: '2 seguidores' })).toBeInTheDocument()
    expect(fetchMock.mock.calls.filter(([, options]) => options?.method === 'POST')).toHaveLength(1)
    expect(fetchMock.mock.calls.filter(([, options]) => options?.method === 'DELETE')).toHaveLength(1)
  })

  it('não mostra seguir no próprio perfil e lista as conexões', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/users/ana': json({ ...person, username: 'ana', first_name: 'Ana', is_self: true }),
      'GET /api/v1/users/ana/followers': json({ results: [{ ...person, username: 'carla' }], next: null }),
    })

    renderAt('/p/ana')
    expect(await screen.findByRole('heading', { name: 'Ana' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Seguir', exact: true })).not.toBeInTheDocument()
    await browser.click(screen.getByRole('button', { name: '2 seguidores' }))
    expect(await screen.findByRole('link', { name: /@carla/ })).toHaveAttribute('href', '/p/carla')
  })

  it('mantém o estado e informa erro quando seguir falha', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/users/bruno': json(person),
      'POST /api/v1/users/bruno/follow': json({ detail: 'Tente novamente.' }, 503),
    })

    renderAt('/p/bruno')
    await browser.click(await screen.findByRole('button', { name: 'Seguir', exact: true }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Tente novamente.')
    expect(screen.getByRole('button', { name: '2 seguidores' })).toBeInTheDocument()
  })
})
