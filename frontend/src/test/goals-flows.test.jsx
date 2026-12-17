import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { json, mockFetch, renderAt, signedIn } from './helpers'

const goal = { id: 'g1', name: 'Correr 10 km', description: 'Treinar com constância', public: false, progress: 0, created_at: '2026-11-12T12:00:00Z' }
const listedGoal = { id: 'g1', name: 'Correr 10 km', description: 'Treinar com constância', owner: 'ana', image: null, progress: 0, total_tasks: 2, total_likes: 0, already_liked: false, created_at: '2026-11-12T12:00:00Z' }
const firstTask = { id: 't1', goal: 'g1', name: 'Correr 3 km', description: 'Começar leve', completed: false, created_at: '2026-11-12T12:00:00Z' }

describe('minhas metas', () => {
  it('mostra só a primeira página e carrega a próxima quando solicitado', async () => {
    signedIn()
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/v1/goals': json({ count: 2, results: [listedGoal], next: 'http://localhost/api/v1/goals?page=2' }),
      'GET /api/v1/goals?page=2': json({ count: 2, results: [{ ...listedGoal, id: 'g2', name: 'Ler mais livros', progress: 50, total_tasks: 1 }], next: null }),
    })
    renderAt('/metas')
    expect(await screen.findByRole('heading', { name: 'Correr 10 km' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Ler mais livros' })).not.toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledOnce()
    expect(screen.queryByRole('searchbox', { name: 'Usuário' })).not.toBeInTheDocument()
    expect(screen.queryByText(/metas criadas|metas concluídas carregadas/)).not.toBeInTheDocument()
    expect(screen.getByText('2 tarefas')).toBeInTheDocument()
    expect(screen.queryByText('◌ Privada')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Correr 10 km/ })).toHaveAttribute('href', '/metas/g1')
    await browser.click(screen.getByRole('button', { name: 'Carregar mais metas' }))
    expect(await screen.findByRole('heading', { name: 'Ler mais livros' })).toBeInTheDocument()
    expect(screen.getByText('50%')).toBeInTheDocument()
    expect(screen.getByText('1 tarefa')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(screen.queryByRole('button', { name: 'Carregar mais metas' })).not.toBeInTheDocument()
  })

  it('mostra a visibilidade quando public vier na listagem', async () => {
    signedIn()
    mockFetch({
      'GET /api/v1/goals': json({ count: 2, results: [
        { ...listedGoal, public: false },
        { ...listedGoal, id: 'g2', name: 'Ler mais livros', public: true },
      ], next: null }),
    })
    renderAt('/metas')
    await screen.findByRole('heading', { name: 'Correr 10 km' })
    expect(screen.getByText('◌ Privada')).toBeInTheDocument()
    expect(screen.getByText('✦ Pública')).toBeInTheDocument()
  })

  it('busca no servidor entre todas as metas e preserva o filtro nas páginas seguintes', async () => {
    signedIn()
    const browser = userEvent.setup()
    const otherGoal = { ...listedGoal, id: 'g2', name: 'Ler 20 livros', description: 'Leitura diária' }
    const fetchMock = mockFetch({
      'GET /api/v1/goals': json({ count: 2, results: [listedGoal], next: 'http://localhost/api/v1/goals?page=2' }),
      'GET /api/v1/goals?description=&name=livr': json({ count: 2, results: [otherGoal], next: 'http://localhost/api/v1/goals?description=&name=livr&page=2' }),
      'GET /api/v1/goals?description=&name=livr&page=2': json({ count: 2, results: [{ ...otherGoal, id: 'g3', name: 'Ler mais livros' }], next: null }),
      'GET /api/v1/goals?description=const&name=': json({ count: 1, results: [listedGoal], next: null }),
    })
    renderAt('/metas')
    await screen.findByRole('heading', { name: 'Correr 10 km' })
    await browser.type(screen.getByRole('searchbox', { name: 'Nome da meta' }), 'livr')
    expect(await screen.findByRole('heading', { name: 'Ler 20 livros' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Correr 10 km' })).not.toBeInTheDocument()
    await browser.click(screen.getByRole('button', { name: 'Carregar mais metas' }))
    expect(await screen.findByRole('heading', { name: 'Ler mais livros' })).toBeInTheDocument()
    act(() => {
      fireEvent.change(screen.getByRole('searchbox', { name: 'Descrição' }), { target: { value: 'const' } })
      fireEvent.change(screen.getByRole('searchbox', { name: 'Nome da meta' }), { target: { value: '' } })
    })
    expect(await screen.findByRole('heading', { name: 'Correr 10 km' })).toBeInTheDocument()
    expect(fetchMock.mock.calls.map(([input]) => new URL(input, window.location.origin).search)).toContain('?description=&name=livr&page=2')
    expect(fetchMock.mock.calls.map(([input]) => new URL(input, window.location.origin).search)).toContain('?description=const&name=')
    act(() => {
      fireEvent.change(screen.getByRole('searchbox', { name: 'Descrição' }), { target: { value: '' } })
    })
    await waitFor(() => expect(fetchMock.mock.calls.map(([input]) => new URL(input, window.location.origin).search).filter((search) => search === '')).toHaveLength(2))
  })

  it('carrega mais metas ao rolar até o fim da lista', async () => {
    signedIn()
    let onIntersection
    vi.stubGlobal('IntersectionObserver', class {
      constructor(callback) { onIntersection = callback }
      observe() {}
      disconnect() {}
    })
    const fetchMock = mockFetch({
      'GET /api/v1/goals': json({ count: 2, results: [listedGoal], next: 'http://localhost/api/v1/goals?page=2' }),
      'GET /api/v1/goals?page=2': json({ count: 2, results: [{ ...listedGoal, id: 'g2', name: 'Ler mais livros' }], next: null }),
    })
    renderAt('/metas')
    await screen.findByRole('heading', { name: 'Correr 10 km' })
    expect(fetchMock).toHaveBeenCalledOnce()
    expect(onIntersection).toBeUndefined()
    fireEvent.scroll(window)
    expect(onIntersection).toBeTypeOf('function')
    await act(async () => { onIntersection([{ isIntersecting: true }]) })
    expect(await screen.findByRole('heading', { name: 'Ler mais livros' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('preserva a primeira página e permite repetir uma página que falhou', async () => {
    signedIn()
    const browser = userEvent.setup()
    let attempts = 0
    mockFetch({
      'GET /api/v1/goals': json({ count: 2, results: [listedGoal], next: 'http://localhost/api/v1/goals?page=2' }),
      'GET /api/v1/goals?page=2': () => ++attempts === 1
        ? json({ detail: 'Falha temporária.' }, 503)
        : json({ count: 2, results: [{ ...listedGoal, id: 'g2', name: 'Ler mais livros' }], next: null }),
    })
    renderAt('/metas')
    await screen.findByRole('heading', { name: 'Correr 10 km' })
    await browser.click(screen.getByRole('button', { name: 'Carregar mais metas' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Falha temporária.')
    expect(screen.getByRole('heading', { name: 'Correr 10 km' })).toBeInTheDocument()
    await browser.click(screen.getByRole('button', { name: 'Tentar novamente' }))
    expect(await screen.findByRole('heading', { name: 'Ler mais livros' })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('oferece criar a primeira meta quando a lista está vazia', async () => {
    signedIn()
    mockFetch({ 'GET /api/v1/goals': json({ results: [], next: null }) })
    renderAt('/metas')
    expect(await screen.findByRole('heading', { name: 'O primeiro passo é seu.' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Criar minha primeira meta/ })).toHaveAttribute('href', '/metas/nova')
  })

  it('carrega a análise ao expandir e formata o Markdown sem executar HTML', async () => {
    signedIn()
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/v1/goals': json({ results: [listedGoal], next: null }),
      'GET /api/v1/ia/models': json({ 'modelo/gratis:free': { name: 'Modelo grátis' } }),
      'GET /api/v1/ia/insights?model=modelo%2Fgratis%3Afree': json({ detail: {
        progress_analyses: '## Seu progresso\n\nVocê concluiu **2 tarefas**.\n\n- Continue treinando\n- Descanse bem\n\n| Meta | Status |\n| --- | --- |\n| Correr | Em andamento |\n\n<script>alert(1)</script>',
        suggested_goals: ['Caminhar duas vezes por semana', '**Alongar** após o treino', 'Participar de uma corrida'],
      } }),
    })
    renderAt('/metas')
    await screen.findByRole('heading', { name: 'Correr 10 km' })
    expect(fetchMock).toHaveBeenCalledOnce()
    await browser.click(screen.getByRole('button', { name: /Ver análise/ }))
    expect(await screen.findByRole('combobox', { name: 'Modelo de IA' })).toHaveValue('modelo/gratis:free')
    expect(await screen.findByRole('heading', { name: 'Seu progresso' }, { timeout: 10000 })).toBeInTheDocument()
    expect(screen.getByText('2 tarefas', { selector: 'strong' })).toBeInTheDocument()
    expect(screen.getByText('Continue treinando').closest('li')).toBeInTheDocument()
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Metas sugeridas para você' })).toBeInTheDocument()
    expect(screen.getByText('Caminhar duas vezes por semana')).toBeInTheDocument()
    expect(screen.getByText('Alongar', { selector: 'strong' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Atualizar análise' })).not.toBeInTheDocument()
    expect(document.querySelector('script')).toBeNull()
    expect(fetchMock.mock.calls.map(([input]) => new URL(input, window.location.origin).searchParams.get('model'))).toContain('modelo/gratis:free')
    await browser.click(screen.getByRole('button', { name: /Recolher análise/ }))
    expect(screen.queryByRole('heading', { name: 'Seu progresso' })).not.toBeInTheDocument()
    await browser.click(screen.getByRole('button', { name: /Ver análise/ }))
    expect(screen.getByRole('heading', { name: 'Seu progresso' })).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(3)
  }, 15000)

  it('mostra erro na análise e permite tentar novamente', async () => {
    signedIn()
    const browser = userEvent.setup()
    let attempts = 0
    mockFetch({
      'GET /api/v1/goals': json({ results: [], next: null }),
      'GET /api/v1/ia/models': json({ 'modelo/gratis:free': { name: 'Modelo grátis' } }),
      'GET /api/v1/ia/insights?model=modelo%2Fgratis%3Afree': () => ++attempts === 1 ? json({ detail: 'Serviço indisponível.' }, 503) : json({ details: JSON.stringify({ analise_progresso: '### Próximos passos\n\nSiga em frente.', metas_sugeridas: ['Ler mais', 'Treinar mais', 'Descansar melhor'] }) }),
    })
    renderAt('/metas')
    await browser.click(screen.getByRole('button', { name: /Ver análise/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Serviço indisponível.')
    await browser.click(screen.getByRole('button', { name: 'Tentar novamente' }))
    expect(await screen.findByRole('heading', { name: 'Próximos passos' })).toBeInTheDocument()
    expect(screen.getByText('Descansar melhor')).toBeInTheDocument()
    expect(attempts).toBe(2)
  })

  it('gera a análise com o modelo escolhido', async () => {
    signedIn()
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/v1/goals': json({ results: [], next: null }),
      'GET /api/v1/ia/models': json({ 'modelo/a:free': { name: 'Modelo A' }, 'modelo/b:free': { name: 'Modelo B' } }),
      'GET /api/v1/ia/insights?model=modelo%2Fa%3Afree': json({ detail: { progress_analyses: 'Análise A', suggested_goals: [] } }),
      'GET /api/v1/ia/insights?model=modelo%2Fb%3Afree': json({ detail: { progress_analyses: 'Análise B', suggested_goals: [] } }),
    })
    renderAt('/metas')
    await browser.click(screen.getByRole('button', { name: /Ver análise/ }))
    expect(await screen.findByText('Análise A')).toBeInTheDocument()
    await browser.selectOptions(screen.getByRole('combobox', { name: 'Modelo de IA' }), 'modelo/b:free')
    expect(await screen.findByText('Análise B')).toBeInTheDocument()
    expect(screen.queryByText('Análise A')).not.toBeInTheDocument()
    expect(fetchMock.mock.calls.map(([input]) => new URL(input, window.location.origin).searchParams.get('model'))).toEqual([null, null, 'modelo/a:free', 'modelo/b:free'])
  })

  it('cria uma meta pública e abre sua página de tarefas', async () => {
    signedIn()
    const browser = userEvent.setup()
    const created = { ...goal, name: 'Aprender React', description: 'Estudar componentes', public: true }
    mockFetch({
      'POST /api/v1/goals': (options) => {
        expect(JSON.parse(options.body)).toEqual({ name: 'Aprender React', description: 'Estudar componentes', public: true })
        return json(created, 201)
      },
      'GET /api/v1/goals/g1': json(created),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
    })
    renderAt('/metas/nova')
    await browser.type(screen.getByLabelText('Nome da meta'), 'Aprender React')
    await browser.type(screen.getByLabelText('Descrição'), 'Estudar componentes')
    await browser.click(screen.getByLabelText(/Compartilhar com a comunidade/))
    await browser.click(screen.getByRole('button', { name: 'Criar meta' }))
    expect(await screen.findByRole('heading', { name: 'Aprender React' })).toBeInTheDocument()
    expect(screen.getByText('Meta criada! Agora adicione os passos para chegar lá.')).toBeInTheDocument()
  })

  it('cria metas privadas por padrão e mostra falhas do servidor', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({ 'POST /api/v1/goals': (options) => {
      expect(JSON.parse(options.body).public).toBe(false)
      return json({ name: ['Nome inválido.'] }, 400)
    } })
    renderAt('/metas/nova')
    await browser.type(screen.getByLabelText('Nome da meta'), 'Teste')
    await browser.type(screen.getByLabelText('Descrição'), 'Uma descrição')
    await browser.click(screen.getByRole('button', { name: 'Criar meta' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Nome: Nome inválido.')
  })
})

describe('tarefas e visibilidade de uma meta', () => {
  it('edita nome e descrição e mostra os dados salvos pela API', async () => {
    signedIn()
    const browser = userEvent.setup()
    const updatedGoal = { ...goal, name: 'Correr meia maratona', description: 'Treinar quatro vezes por semana' }
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
      'PATCH /api/v1/goals/g1': (options) => {
        expect(JSON.parse(options.body)).toEqual({ name: updatedGoal.name, description: updatedGoal.description })
        return json(updatedGoal)
      },
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Editar nome e descrição' }))
    await browser.clear(screen.getByLabelText('Nome da meta'))
    await browser.type(screen.getByLabelText('Nome da meta'), updatedGoal.name)
    await browser.clear(screen.getByLabelText('Descrição da meta'))
    await browser.type(screen.getByLabelText('Descrição da meta'), updatedGoal.description)
    await browser.click(screen.getByRole('button', { name: 'Salvar alterações' }))
    expect(await screen.findByRole('heading', { name: updatedGoal.name })).toBeInTheDocument()
    expect(screen.getByText(updatedGoal.description)).toBeInTheDocument()
    expect(screen.getByText('Meta atualizada com sucesso.')).toBeInTheDocument()
  })

  it('cancela a edição sem salvar os campos', async () => {
    signedIn()
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Editar nome e descrição' }))
    await browser.clear(screen.getByLabelText('Nome da meta'))
    await browser.type(screen.getByLabelText('Nome da meta'), 'Outro nome')
    await browser.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByRole('heading', { name: goal.name })).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([, options]) => options?.method === 'PATCH')).toBe(false)
  })

  it('mantém os campos abertos e mostra o erro quando a API rejeita a edição', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
      'PATCH /api/v1/goals/g1': json({ name: ['Nome já existe.'] }, 400),
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Editar nome e descrição' }))
    await browser.clear(screen.getByLabelText('Nome da meta'))
    await browser.type(screen.getByLabelText('Nome da meta'), 'Meta repetida')
    await browser.click(screen.getByRole('button', { name: 'Salvar alterações' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Nome: Nome já existe.')
    expect(screen.getByLabelText('Nome da meta')).toHaveValue('Meta repetida')
  })

  it('pede confirmação antes de excluir a meta e volta para a lista após sucesso', async () => {
    signedIn()
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
      'DELETE /api/v1/goals/g1': new Response(null, { status: 204 }),
      'GET /api/v1/goals': json({ results: [], next: null }),
    })
    renderAt('/metas/g1')
    await screen.findByRole('heading', { name: 'Correr 10 km' })
    await browser.click(screen.getByRole('button', { name: 'Excluir meta' }))
    const dialog = screen.getByRole('alertdialog')
    expect(dialog).toHaveTextContent('A meta “Correr 10 km” e suas tarefas serão removidas.')
    expect(fetchMock.mock.calls.some(([, options]) => options?.method === 'DELETE')).toBe(false)
    await browser.click(within(dialog).getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    await browser.click(screen.getByRole('button', { name: 'Excluir meta' }))
    await browser.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Excluir meta' }))
    expect(await screen.findByRole('heading', { name: 'O primeiro passo é seu.' })).toBeInTheDocument()
    expect(fetchMock.mock.calls.filter(([, options]) => options?.method === 'DELETE')).toHaveLength(1)
  })

  it('mantém a meta aberta e mostra o erro quando a exclusão falha', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
      'DELETE /api/v1/goals/g1': json({ detail: 'Não é possível excluir esta meta.' }, 400),
    })
    renderAt('/metas/g1')
    await screen.findByRole('heading', { name: 'Correr 10 km' })
    await browser.click(screen.getByRole('button', { name: 'Excluir meta' }))
    const dialog = screen.getByRole('alertdialog')
    await browser.click(within(dialog).getByRole('button', { name: 'Excluir meta' }))
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('Não é possível excluir esta meta.')
    expect(screen.getByRole('heading', { name: 'Correr 10 km' })).toBeInTheDocument()
  })

  it('busca tarefas filtradas pela meta aberta', async () => {
    signedIn()
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [firstTask], next: null }),
    })
    renderAt('/metas/g1')
    expect(await screen.findByRole('heading', { name: 'Correr 3 km' })).toBeInTheDocument()
    expect(screen.queryByText('Tarefa de outra meta')).not.toBeInTheDocument()
  })

  it('cria uma tarefa com o ID da meta e atualiza o progresso', async () => {
    signedIn()
    const browser = userEvent.setup()
    let goalReads = 0
    mockFetch({
      'GET /api/v1/goals/g1': () => json({ ...goal, progress: goalReads++ ? 50 : 0 }),
      'GET /api/v1/tasks?goal=g1': json({ results: [firstTask], next: null }),
      'POST /api/v1/tasks': (options) => {
        expect(JSON.parse(options.body)).toEqual({ goal: 'g1', name: 'Correr 5 km', description: 'Aumentar a distância' })
        return json({ ...firstTask, id: 't2', name: 'Correr 5 km', description: 'Aumentar a distância' }, 201)
      },
    })
    renderAt('/metas/g1')
    await screen.findByRole('heading', { name: 'Correr 3 km' })
    await browser.type(screen.getByLabelText('Nome da tarefa'), 'Correr 5 km')
    await browser.type(screen.getByLabelText('Descrição'), 'Aumentar a distância')
    await browser.click(screen.getByRole('button', { name: 'Adicionar tarefa' }))
    expect(await screen.findByRole('heading', { name: 'Correr 5 km' })).toBeInTheDocument()
    expect(await screen.findByText('Tarefa adicionada à sua meta.')).toBeInTheDocument()
    expect(screen.getByLabelText('Nome da tarefa')).toHaveValue('')
  })

  it('mostra o erro de criação sem inserir uma tarefa rejeitada', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
      'POST /api/v1/tasks': json({ name: ['Nome inválido.'] }, 400),
    })
    renderAt('/metas/g1')
    await screen.findByRole('heading', { name: 'Ainda não há tarefas' })
    await browser.type(screen.getByLabelText('Nome da tarefa'), 'Teste')
    await browser.type(screen.getByLabelText('Descrição'), 'Descrição')
    await browser.click(screen.getByRole('button', { name: 'Adicionar tarefa' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Nome: Nome inválido.')
    expect(screen.getByRole('heading', { name: 'Ainda não há tarefas' })).toBeInTheDocument()
  })

  it('conclui uma tarefa com PATCH e recarrega o progresso da meta', async () => {
    signedIn()
    const browser = userEvent.setup()
    let goalReads = 0
    mockFetch({
      'GET /api/v1/goals/g1': () => json({ ...goal, progress: goalReads++ ? 100 : 0 }),
      'GET /api/v1/tasks?goal=g1': json({ results: [firstTask], next: null }),
      'PATCH /api/v1/tasks/t1': (options) => {
        expect(JSON.parse(options.body)).toEqual({ completed: true })
        return json({ ...firstTask, completed: true })
      },
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Concluir Correr 3 km' }))
    expect(await screen.findByText('100%')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Marcar Correr 3 km como pendente' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('edita nome e descrição de uma tarefa', async () => {
    signedIn()
    const browser = userEvent.setup()
    const updatedTask = { ...firstTask, name: 'Correr 5 km', description: 'Aumentar a distância' }
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [firstTask], next: null }),
      'PATCH /api/v1/tasks/t1': (options) => {
        expect(JSON.parse(options.body)).toEqual({ name: updatedTask.name, description: updatedTask.description })
        return json(updatedTask)
      },
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Editar Correr 3 km' }))
    const form = screen.getByRole('button', { name: 'Salvar tarefa' }).closest('form')
    await browser.clear(within(form).getByLabelText('Nome da tarefa'))
    await browser.type(within(form).getByLabelText('Nome da tarefa'), updatedTask.name)
    await browser.clear(within(form).getByLabelText('Descrição da tarefa'))
    await browser.type(within(form).getByLabelText('Descrição da tarefa'), updatedTask.description)
    await browser.click(within(form).getByRole('button', { name: 'Salvar tarefa' }))
    expect(await screen.findByRole('heading', { name: updatedTask.name })).toBeInTheDocument()
    expect(screen.getByText(updatedTask.description)).toBeInTheDocument()
  })

  it('cancela a edição de uma tarefa sem enviar alterações', async () => {
    signedIn()
    const browser = userEvent.setup()
    const fetchMock = mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [firstTask], next: null }),
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Editar Correr 3 km' }))
    const form = screen.getByRole('button', { name: 'Salvar tarefa' }).closest('form')
    await browser.clear(within(form).getByLabelText('Nome da tarefa'))
    await browser.type(within(form).getByLabelText('Nome da tarefa'), 'Outro nome')
    await browser.click(within(form).getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByRole('heading', { name: firstTask.name })).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([, options]) => options?.method === 'PATCH')).toBe(false)
  })

  it('mantém a edição aberta quando a API rejeita a tarefa', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [firstTask], next: null }),
      'PATCH /api/v1/tasks/t1': json({ name: ['Nome inválido.'] }, 400),
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Editar Correr 3 km' }))
    const form = screen.getByRole('button', { name: 'Salvar tarefa' }).closest('form')
    await browser.click(within(form).getByRole('button', { name: 'Salvar tarefa' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('Nome: Nome inválido.')
    expect(within(form).getByLabelText('Nome da tarefa')).toHaveValue(firstTask.name)
  })

  it('confirma antes de excluir uma tarefa e atualiza a lista e o progresso', async () => {
    signedIn()
    const browser = userEvent.setup()
    let goalReads = 0
    const fetchMock = mockFetch({
      'GET /api/v1/goals/g1': () => json({ ...goal, progress: goalReads++ ? 0 : 100 }),
      'GET /api/v1/tasks?goal=g1': json({ results: [{ ...firstTask, completed: true }], next: null }),
      'DELETE /api/v1/tasks/t1': new Response(null, { status: 204 }),
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Excluir Correr 3 km' }))
    const dialog = screen.getByRole('alertdialog')
    expect(dialog).toHaveTextContent('A tarefa “Correr 3 km” será removida')
    expect(fetchMock.mock.calls.some(([, options]) => options?.method === 'DELETE')).toBe(false)
    await browser.click(within(dialog).getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByRole('heading', { name: firstTask.name })).toBeInTheDocument()
    await browser.click(screen.getByRole('button', { name: 'Excluir Correr 3 km' }))
    await browser.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Excluir tarefa' }))
    expect(await screen.findByText('Tarefa excluída com sucesso.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Ainda não há tarefas' })).toBeInTheDocument()
    expect(screen.getByText('0%')).toBeInTheDocument()
    expect(fetchMock.mock.calls.filter(([, options]) => options?.method === 'DELETE')).toHaveLength(1)
  })

  it('mantém a tarefa quando a exclusão falha', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [firstTask], next: null }),
      'DELETE /api/v1/tasks/t1': json({ detail: 'Não foi possível excluir.' }, 400),
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByRole('button', { name: 'Excluir Correr 3 km' }))
    const dialog = screen.getByRole('alertdialog')
    await browser.click(within(dialog).getByRole('button', { name: 'Excluir tarefa' }))
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('Não foi possível excluir.')
    expect(screen.getByRole('heading', { name: firstTask.name })).toBeInTheDocument()
  })

  it('altera a visibilidade por PATCH e reflete o retorno da API', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
      'PATCH /api/v1/goals/g1': (options) => {
        expect(JSON.parse(options.body)).toEqual({ public: true })
        return json({ ...goal, public: true })
      },
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByLabelText(/Compartilhar com a comunidade/))
    expect(await screen.findByText('Agora sua meta é pública.')).toBeInTheDocument()
    expect(screen.getByLabelText(/Compartilhar com a comunidade/)).toBeChecked()
  })

  it('mantém a visibilidade anterior quando a API rejeita a alteração', async () => {
    signedIn()
    const browser = userEvent.setup()
    mockFetch({
      'GET /api/v1/goals/g1': json(goal),
      'GET /api/v1/tasks?goal=g1': json({ results: [], next: null }),
      'PATCH /api/v1/goals/g1': json({ public: ['Alteração recusada.'] }, 400),
    })
    renderAt('/metas/g1')
    await browser.click(await screen.findByLabelText(/Compartilhar com a comunidade/))
    expect(await screen.findByText('Visibilidade: Alteração recusada.')).toBeInTheDocument()
    expect(screen.getByLabelText(/Compartilhar com a comunidade/)).not.toBeChecked()
  })
})
