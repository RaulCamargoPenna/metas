import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { json, mockFetch, renderAt, signedIn } from './helpers'

describe('links de conta', () => {
  it('ativa a conta ao abrir o link recebido', async () => {
    const fetchMock = mockFetch({
      'POST /api/v1/activate': (options) => {
        expect(JSON.parse(options.body)).toEqual({ uid: 'MQ', token: 'abc-123' })
        return json({ detail: 'Conta ativada com sucesso.' })
      },
    })
    renderAt('/ativar-conta/MQ/abc-123')
    expect(await screen.findByText('Conta ativada! Agora você pode entrar.')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('link', { name: 'Ir para o login' })).toHaveAttribute('href', '/login')
  })

  it('mostra erro quando o link de ativação expirou', async () => {
    mockFetch({ 'POST /api/v1/activate': json({ detail: 'Link de ativação inválido ou expirado.' }, 400) })
    renderAt('/ativar-conta/MQ/invalid')
    expect(await screen.findByRole('alert')).toHaveTextContent('Link de ativação inválido ou expirado.')
    expect(screen.getByRole('link', { name: 'Pedir novo link de ativação' })).toHaveAttribute('href', '/reenviar-ativacao')
  })

  it('reenvia o link de ativação para uma conta pendente', async () => {
    const browser = userEvent.setup()
    mockFetch({
      'POST /api/v1/activate/resend': (options) => {
        expect(JSON.parse(options.body)).toEqual({ email: 'ana@example.com' })
        return json({ detail: 'Se houver uma conta pendente com esse e-mail, enviaremos um novo link de ativação.' })
      },
    })
    renderAt('/reenviar-ativacao')
    await browser.type(screen.getByLabelText('E-mail da conta'), 'ana@example.com')
    await browser.click(screen.getByRole('button', { name: 'Enviar novo link' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Se houver uma conta pendente')
  })

  it('solicita recuperação com resposta sem revelar a existência da conta', async () => {
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'POST /api/v1/password/reset': (options) => {
        expect(JSON.parse(options.body)).toEqual({ email: 'ana@example.com' })
        return json({ detail: 'Se houver uma conta ativa com esse e-mail, enviaremos um link de recuperação.' })
      },
    })
    renderAt('/login')
    await browser.click(screen.getByRole('link', { name: 'Esqueci minha senha' }))
    await browser.type(screen.getByLabelText('E-mail da conta'), 'ana@example.com')
    await browser.click(screen.getByRole('button', { name: 'Enviar link de recuperação' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Se houver uma conta ativa')
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('redefine a senha apenas após confirmar os dois campos', async () => {
    signedIn()
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'POST /api/v1/password/reset/confirm': (options) => {
        expect(JSON.parse(options.body)).toEqual({ uid: 'MQ', token: 'abc-123', new_password: 'NovaSenha123@!' })
        return json({ detail: 'Senha redefinida com sucesso.' })
      },
    })
    renderAt('/redefinir-senha/MQ/abc-123')
    await browser.type(screen.getByLabelText('Nova senha'), 'NovaSenha123@!')
    await browser.type(screen.getByLabelText('Confirmar nova senha'), 'Diferente123@!')
    await browser.click(screen.getByRole('button', { name: 'Salvar nova senha' }))
    expect(screen.getByRole('alert')).toHaveTextContent('A confirmação não corresponde')
    expect(fetchMock).not.toHaveBeenCalled()
    await browser.clear(screen.getByLabelText('Confirmar nova senha'))
    await browser.type(screen.getByLabelText('Confirmar nova senha'), 'NovaSenha123@!')
    await browser.click(screen.getByRole('button', { name: 'Salvar nova senha' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Senha redefinida com sucesso')
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(localStorage.getItem('metas_refresh_token')).toBeNull()
  })
})
