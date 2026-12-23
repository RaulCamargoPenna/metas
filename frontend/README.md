# metas frontend

This is a single-page application built with React, Vite, and Tailwind CSS. The interface uses Tailwind utilities in JSX, along with transparency, blur, and reflections for its liquid glass appearance. `src/global.css` defines the theme fonts and colors; `src/lib/ui.js` contains reusable styles for surfaces, fields, actions, and feedback. The `/design-system` page documents the frontend's visual and interaction patterns. Routes include the landing page (`/`), registration (`/cadastro`), login (`/login`), profile (`/perfil`), personal goals (`/metas`), goal creation (`/metas/nova`), goal details and tasks (`/metas/:goalId`), feed (`/feed`), public goal details (`/feed/:goalId`), about page (`/about`), and a 404 page.

## Development

```bash
npm install
npm run dev
```

Vite proxies `/api` and `/media` to `http://backend:8000`, the backend service name in Docker Compose. The recommended way to run the full application is `docker compose up --build` from the repository root. If you run Vite directly on the host, configure the proxy target in `vite.config.js` for a backend address reachable from the host. `VITE_API_URL` is optional; without it, the frontend uses `/api/v1`. See `.env.example` and set the variable in `.env.local` only if the API uses a different base URL. For a cross-origin API, the backend must allow the frontend's origin.

Login accepts a username or email in the same field and sends it as `username`, alongside `password`, to `/api/v1/token`. Email matching is case insensitive. Tokens are stored in `localStorage` to preserve the session across tabs and page loads, and access tokens are refreshed through `/api/v1/token/refresh` when needed. Open tabs respond to login and logout changes. Older sessions in `sessionStorage` are migrated automatically. Logging out removes the tokens. After login, the user goes to `/feed`.

Registration sends `username`, `first_name`, `last_name`, `email`, and `password` to `POST /api/v1/register`. The new account stays inactive until the user opens the activation link sent by email. The link opens `/ativar-conta/:uid/:token`, which activates the account through the API. Expired activation links can be reissued at `/reenviar-ativacao`. The login page links to `/recuperar-senha`; the email link opens `/redefinir-senha/:uid/:token`.

The profile page uses `GET /api/v1/user` and `PATCH /api/v1/user` to read the verified email and edit the username, first name, last name, bio, and image. Password changes use `POST /api/v1/change/password`.

The feed uses `GET /api/v1/feed` and shows posts in a central column with actions directly on each post. Opening a comment thread calls `GET /api/v1/public/comment?goal=:id`; new comments are sent through `POST /api/v1/public/comment` and appear on the same post. Comments load only when the thread opens, with a retry option after an error. Public goal details use `GET /api/v1/public/goal/:id`. Both views display the author's image when available and initials otherwise. These API endpoints require authentication, so the pages require login.

## Design system

Use `/design-system` as the reference for colors, typography, surfaces, buttons, fields, states, and post layout. Color tokens are in `src/global.css`, and shared classes are in `src/lib/ui.js`. Social views keep posts in a single reading column, actions beside the content, and comments within each post. On small screens, the feed uses the available width and hides the sidebars. Keep visible focus styles, field labels, and loading and error messages.

Goals use `GET/POST /api/v1/goals`. The details page calls `GET /api/v1/goals/:id` and supports editing the name, description, and visibility through `PATCH /api/v1/goals/:id`, as well as deleting the goal. It lists the goal's tasks through `GET /api/v1/tasks?goal=:id`. Task creation uses `POST /api/v1/tasks`; editing and completion use `PATCH /api/v1/tasks/:id`; deletion uses `DELETE /api/v1/tasks/:id`. Lists follow the pagination links returned by the API.

On **My Goals**, the expandable insights panel calls `GET /api/v1/ia/insights?model=:id` when opened. The object in `detail` (or `details`) contains `progress_analyses`, displayed as Markdown, and `suggested_goals`, displayed as a separate list. The component also accepts the older `analise_progresso` and `metas_sugeridas` keys. Embedded HTML is ignored. The loaded analysis remains available when the panel is closed and reopened; a failed request can be retried. This page filters goals by name and description, while the feed also supports filtering by user.

```bash
npm run lint
npm run build
npm test
```

Tests use Vitest, Testing Library, and jsdom. They mock API responses to cover public routes, registration and login, session persistence across tabs, profile editing, images, password changes, goal listing and creation, public visibility, tasks, progress, and server errors. Use `npm run test:watch` during development.
