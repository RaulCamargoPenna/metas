# Metas — frontend

SPA em React, Vite e Tailwind CSS. O visual usa utilitários Tailwind no JSX, com transparência, desfoque e reflexos para o efeito liquid glass. `src/global.css` define fonte e cores do tema; `src/lib/ui.js` reúne estilos reutilizáveis de superfícies, campos, ações e feedback. A página `/design-system` documenta as decisões visuais e de interação para o frontend. As rotas incluem landing page (`/`), cadastro (`/cadastro`), login (`/login`), perfil (`/perfil`), minhas metas (`/metas`), criação de meta (`/metas/nova`), detalhes e tarefas (`/metas/:goalId`), feed (`/feed`), detalhe público (`/feed/:goalId`), sobre (`/about`) e página 404.

## Desenvolvimento

```bash
npm install
npm run dev
```

O Vite encaminha `/api` e `/media` para `http://127.0.0.1:8000` durante o desenvolvimento. Inicie o backend separadamente nessa porta para usar o login e carregar imagens. `VITE_API_URL` é opcional: sem ela, o frontend usa `/api/v1`. Veja `.env.example` e defina a variável em `.env.local` apenas se a API estiver em outra base. Nesse caso, o backend precisa permitir a origem do frontend.

O login envia `username` e `password` para `/api/v1/token`. Os tokens ficam em `localStorage` para manter a sessão ao abrir outra aba ou página na mesma origem, e o acesso é renovado por `/api/v1/token/refresh` quando necessário. Abas já abertas reagem ao login e ao logout. Sessões antigas em `sessionStorage` são migradas automaticamente. Sair da conta remove os tokens. Após entrar, o usuário vai para `/perfil`.

O cadastro envia `username`, `first_name`, `last_name`, `email` e `password` para `POST /api/v1/register`. Depois de criar a conta, o frontend tenta entrar automaticamente; se o login não estiver disponível, encaminha a pessoa para `/login` com uma confirmação do cadastro.

A página de perfil usa `GET /api/v1/user` e `PATCH /api/v1/user` para consultar e editar nome de usuário, nome, sobrenome, e-mail, bio e imagem. A troca de senha usa `POST /api/v1/change/password`.

O feed usa `GET /api/v1/feed` e mostra publicações em uma coluna central, com ações no próprio post. Ao abrir a conversa, consulta `GET /api/v1/public/comment?goal=:id`; comentários novos são enviados por `POST /api/v1/public/comment` e aparecem no mesmo post. A conversa é carregada somente quando aberta, com nova tentativa em caso de erro. O detalhe público usa `GET /api/v1/public/goal/:id`. Ambos mostram a foto do autor vinda em `image`, com iniciais como alternativa. Esses endpoints seguem a autenticação padrão da API, então as páginas exigem login.

## Design system

Use `/design-system` como referência para cores, tipografia, superfícies, botões, campos, estados e anatomia das publicações. Os tokens de cor ficam em `src/global.css`; as classes compartilhadas em `src/lib/ui.js`. Em áreas sociais, mantenha posts em uma coluna de leitura, ações junto ao conteúdo e comentários no contexto da publicação. Em telas pequenas, o feed ocupa a largura disponível e oculta as barras laterais. Preserve foco visível, rótulos de campos e mensagens de carregamento e erro.

As metas usam `GET/POST /api/v1/goals`. A página de detalhes consulta `GET /api/v1/goals/:id` e permite editar nome, descrição e visibilidade com `PATCH /api/v1/goals/:id`, além de excluir a meta. Ela lista as tarefas da meta aberta por `GET /api/v1/tasks?goal=:id`. A criação usa `POST /api/v1/tasks`; edição e conclusão usam `PATCH /api/v1/tasks/:id`; exclusão usa `DELETE /api/v1/tasks/:id`. As listagens percorrem as páginas retornadas pela API.

Em **Minhas metas**, o painel expansível de análise consulta `GET /api/v1/ia/insights` quando aberto. O objeto em `detail` (ou `details`) contém `analise_progresso`, exibida como Markdown, e `metas_sugeridas`, apresentada em uma lista separada. HTML embutido é ignorado. A análise carregada permanece ao recolher e reabrir o painel; após erro, é possível repetir a chamada. Os filtros dessa página cobrem nome e descrição; o feed mantém também o filtro por usuário.

```bash
npm run lint
npm run build
npm test
```

Os testes usam Vitest, Testing Library e jsdom. Eles simulam as respostas da API para verificar as rotas públicas, cadastro e login, persistência da sessão entre abas, edição do perfil, foto, troca de senha, listagem e criação de metas, visibilidade pública, tarefas, progresso e erros devolvidos pelo servidor. Use `npm run test:watch` durante o desenvolvimento.
