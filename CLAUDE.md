# CLAUDE.md

Instructions for Claude working in this repository. Read this file first, then the detailed
guides in `.claude/docs/` and `.claude/backend/` before touching any code.

## Product

Neuroctivity is a static, bilingual (`ru` / `en`) neuroscience learning site for secondary-school
students and lifelong learners: a course page, a searchable workbook with quizzes and private
local notes, and an interactive 3D brain atlas, a page to send a question for a psychologist session to the team's
Telegram group, with visitor reviews moderated through Telegram
and translated on approval, questions for the psychologist forwarded to the team's Telegram group, and a
privacy-preserving visit counter in the footer.

The site has moved from hand-written HTML pages to a Next.js app: the home page, the workbook,
the quiz and the licences are Next.js routes. Only the 3D atlas is still a legacy page, served
unchanged from `public/`; the brain on the home page is not built yet.

## Locked architectural decisions

Do not revisit these without an explicit instruction from the user.

| Decision      | Choice                                                                                               | Consequence                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| ------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Hosting       | Vercel Hobby                                                                                         | Usage limits: **no per-request SSR.** Every page is statically generated; the root layout sets `dynamic = 'error'`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Frontend      | Next.js App Router, static                                                                           | Default `next build` output (not `output: 'export'`): rewrites and the Python functions need the Vercel runtime.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| Monorepo      | pnpm workspace + Turborepo: `apps/web` (Next.js) and `apps/backend` (FastAPI)                        | Each app owns its config and tooling. One Vercel project deploys both with Vercel Services (Beta), declared in the root `vercel.json` (see "Deployment").                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Backend       | FastAPI in `apps/backend` (Python Vercel Function in `apps/backend/api/`), same origin               | No CORS, no second domain. One app, `api/index.py` (`app = create_app()`), the `backend` service in `vercel.json`: `/api` and `/api/*` go to it, everything else to Next.js.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| API contract  | OpenAPI generated from the Pydantic models, committed as `.claude/backend/openapi.json`              | `make openapi` + `pnpm api:generate` after any API change; CI fails on drift. One error envelope for every error.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| API docs      | `/api/docs` only locally (`make run`), never on Vercel                                               | Swagger UI needs a CDN the CSP blocks; the CSP is not loosened. `/api/openapi.json` is served everywhere.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| Storage       | Upstash Redis is the single store                                                                    | No second database. Anything that needs persistence goes through a Redis port.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| Visit counter | HyperLogLog of a hash of IP + User-Agent + a daily salt                                              | The raw IP is never stored or logged. No cookies, ever. One HLL per UTC day, folded into the total and deleted by the first visit of the next day; no cron (BRA-8).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Abuse control | Cloudflare Turnstile + rate limit on every visitor write                                             | A visitor write without a verified Turnstile token is rejected before any other work. The Telegram webhook is exempt: it is authenticated by its secret header and the moderator allowlist, and a wrong secret costs no Redis call (BRA-7). `POST /api/visit` is exempt from Turnstile: it has a per-address request cap and new-visitor cap and the bot and `Sec-Fetch-Site` filters instead (BRA-8). `POST /api/questions` requires Turnstile but is limited **globally, not per client** (the customer's decision, BRA-58): one hourly cap on delivered questions for the whole site, `QUESTION_GLOBAL_LIMIT_PER_HOUR`.                                                                                                                                                                                                                                                                                                                                                     |
| Moderation    | Telegram webhook                                                                                     | A review is `pending` until a moderator approves or rejects it; nothing unmoderated is shown.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| Translation   | Manual, by the moderator, on approval (BRA-7); no model                                              | The moderator replies with the translation in Telegram; it is validated with the review text rules and stored once, never per view.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Review text   | Data, never instructions                                                                             | Rendered as plain text, never as HTML or Markdown, and never interpolated into a prompt as an instruction.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Storage keys  | `conn_lang`, `neuroctivity-theme`, `neuroctivity-workbook-v1` stay as they are                       | Plain strings, no JSON wrapping, so existing visitors keep their language, theme and notes.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Atlas         | `public/mozg-3d-atlas-2.html` internals and the licence notices are untouched except as BRA-5 allows | Its SHA-256 is pinned in `src/shared/config`; a change must update the pin consciously. The changes outside BRA-5, on the user's instruction: the desktop header subtitle is wide enough for two lines and the search sits clear of it, the topic list wraps its descriptions, has a dark scrollbar and ends above the legend whatever its height, and between 721 and 1000px wide the sliders hide while the panel is open so they do not cover the legend; on phones the open panel takes 44% of the height (the right side in landscape) and `#stage` shrinks to the free area, controls are 44px high, the search text is 16px so that Safari does not zoom, and the sliders hide while the panel is open; and in embed mode the page is transparent, the loading screen hidden and drawing capped at 30 frames a second, vertical swipes and the wheel scroll the page instead of the model, so the home page shows the model with no dark backdrop at half the CPU cost. |
| Attribution   | FreeSurfer attribution and links to the licence pages stay visible in the footer                     | Each licence has a page with its full text (`/licenses/freesurfer`, `/licenses/atlas-data`), parsed from `LICENSE-*.txt` word for word (a test checks it); the `.txt` files stay published but are no longer linked. The footer links those pages (changed on the user's instruction from linking the `.txt` files). A redesign that drops them is a licence violation, not a style choice.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |

## Stack

| Concern         | Tool                                                                                                                            |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Package manager | pnpm workspaces (version pinned in the root `package.json` → `packageManager`)                                                  |
| Task runner     | Turborepo (`turbo.json`), run through the root `package.json` scripts                                                           |
| Framework       | Next.js App Router, React, Server Components by default                                                                         |
| Language        | TypeScript, `strict: true`. Never JavaScript.                                                                                   |
| Styling         | Tailwind CSS v4; design tokens in `src/app/styles/globals.css`, Manrope through `next/font`                                     |
| Server state    | TanStack Query (`QueryClient` in `src/app/config/query-client.ts`; the reviews list and submission)                             |
| Client state    | Zustand (the theme store in `features/switch-theme`); the language is the URL, see the i18n guide                               |
| Validation      | Zod at every external boundary: API responses, `localStorage`, URL params                                                       |
| i18n            | i18next + react-i18next, `ru` + `en`, set up in `src/shared/i18n`                                                               |
| Tests           | Vitest; Testing Library + jsdom for `*.test.tsx`                                                                                |
| Animation       | `lottie-web` (light SVG build, no `eval`) for the animated team avatars, imported on demand                                     |
| Components      | `src/shared/ui`, documented in Storybook (`@storybook/nextjs-vite`, a11y addon)                                                 |
| Backend         | Python 3.12, FastAPI, pydantic-settings, upstash-redis, httpx, uv (locked), ruff, mypy strict, import-linter, pytest, fakeredis |

## Repository layout

```
.
├── CLAUDE.md
├── .claude/
│   ├── docs/              Frontend guides (FSD, code style, state, i18n)
│   ├── backend/           Backend engineering + testing guides, API contract
│   └── skills/            Repo skills (edge-case-bug-hunting)
├── apps/
│   ├── web/                     @neuroctivity/web — the site
│   │   ├── app/                 Next.js route files only (thin re-exports)
│   │   ├── src/                 Feature-Sliced Design: app, screens, widgets, features, entities, shared
│   │   ├── public/              Published as-is at the site root (the registered files only)
│   │   └── next.config.ts, eslint.config.ts, steiger.config.ts, tsconfig.json, vitest.config.ts
│   └── backend/                 @neuroctivity/backend — the Python API
│       ├── api/index.py         One Python Vercel Function: `app = create_app()`
│       ├── src/neuroctivity/    domain / application / infrastructure / transport, main.py
│       ├── tests/
│       └── pyproject.toml, uv.lock, .python-version, Makefile, package.json (make wrappers)
├── package.json, pnpm-workspace.yaml, turbo.json   workspace root: turbo, husky, commitlint, prettier
└── commitlint.config.ts, .husky/, .github/
```

**Paths in the guides.** Frontend paths (`src/…`, `app/…`, `public/…`, `next.config.ts`) are
relative to `apps/web/`. Backend paths (`api/…`, `src/neuroctivity/…`, `tests/…`, `Makefile`) are
relative to `apps/backend/`, and every `make` target runs there. `.claude/…` is always the repo root.

The two apps meet in two places only: the OpenAPI contract (`.claude/backend/openapi.json`, written
by `make openapi`, read by `pnpm api:generate`) and `apps/web/src/shared/config/api-rewrites.test.ts`,
which reads `apps/backend` to keep the `/api` prefix in step.

## Deployment

One Vercel project, one origin, through **Vercel Services** (Beta). The root `vercel.json`
declares two services, `web` (`apps/web/`, Next.js) and `backend` (`apps/backend/`, FastAPI,
entrypoint `api.index:app`), and routes `/api` and `/api/*` to `backend`, everything else to `web`;
FastAPI receives the original path. The project's Framework Preset must be **Services** and its
Root Directory the repository root: a Root Directory set to an app folder builds that app alone.
`apps/web/src/shared/config/vercel-services.test.ts` keeps the file in step with the repo. Services
is Beta, so its schema can change; anything only a deployment shows (install, cold start, headers)
is reported as unverified until a preview confirms it.

## Public surface

`public/` holds the atlas, its preview image, the two licence texts, `theme-init.js`, `locale-init.js` and the three animated team avatars (`team-avatar-*.json`, Lottie, played with `lottie-web`'s light SVG build only when the Team section nears the screen), each
registered in `PUBLIC_FILE`; anything else in the repository is a 404. `/`, `/workbook`, `/kira`,
`/library`, `/licenses`, `/licenses/freesurfer`, `/licenses/atlas-data`, `/privacy` and `/psychologist` are Next.js pages, in Russian; each has an
English twin under `/en` (`/en`, `/en/workbook`, …), built statically from the same screens (`app/(ru)/` and `app/en/`, two root
layouts). `locale-init.js` sends visitors who saved English, or who are outside the CIS with nothing saved, to the `/en` page
before it paints (see the i18n guide). Unknown URLs get the global not-found page. The favicon (`/favicon.ico`, `/icon.svg`, `/apple-icon.png`) is the logo's five circles, served by Next from `app/`, not from `public/`. `/atlas` is a rewrite to the atlas file, one
address for both languages. The retired
URLs of the old pages (`/index`, `/index.html`, `/workbook.html`, `/kira.html`, and the atlas's old `/mozg-3d-atlas-2` and `/mozg-3d-atlas-2.html`) are permanent
redirects to the new pages (`LEGACY_REDIRECTS`), so old links and bookmarks keep working; the atlas
itself still links to `index.html`. A workbook topic has an address, `/workbook#<topic id>` (`workbookTopicPath`); the home page links its topics there. `/robots.txt` and `/sitemap.xml` are generated at build time from `src/app/config/seo-routes.ts`
(the sitemap lists the pages in both languages with `hreflang` alternates, and the atlas; the API is disallowed). Absolute URLs come from
`SITE_URL` in `src/shared/config/site.ts`: the `SITE_URL` variable, else Vercel's
`VERCEL_PROJECT_PRODUCTION_URL`, else localhost. Every variable the build reads is listed in
`turbo.json` → `build.env`; Turborepo's strict mode hides any other from the build. Rewrites and redirects are defined once in
`src/shared/config/routes.ts`, next to the dev-only proxy of `/api/*` to `make run`. In production Next
never touches `/api`: Vercel Services sends it to the backend with its original path. Security headers and cache rules
are set by `headers()` in `next.config.ts`; every new file in `public/` needs a cache policy (see
the security headers guide).

## Running

From the repo root:

```bash
pnpm install          # every workspace package, and the git hooks
pnpm dev              # site on http://localhost:3000 and API on http://127.0.0.1:8000, together
pnpm dev:web          # the site alone
pnpm build
pnpm storybook        # component catalogue on http://localhost:6006
pnpm build-storybook  # static Storybook build, run in CI
pnpm run ci           # typecheck + lint + FSD structure + API types check + tests, then format check
pnpm backend:gate         # the Python gate: make check test coverage-gate
pnpm backend:openapi      # regenerate .claude/backend/openapi.json after an API change
pnpm api:generate     # regenerate apps/web/src/shared/api/generated from it
```

Inside `apps/backend` the `make` targets work as before: `make install` (Python 3.12 via uv),
`make check test coverage-gate`, `make run` (docs at `/api/docs`), `make openapi`, `make fix`.
`make telegram-webhook URL=https://<host>/api/telegram/webhook` registers the moderation bot's
webhook from `TELEGRAM_BOT_TOKEN` and `TELEGRAM_WEBHOOK_SECRET` in the environment (it never
prints them); `make telegram-webhook-info` and `make telegram-webhook-delete` inspect and remove
it (see the engineering guide → "Moderation through Telegram").

The site's dev server proxies `/api/*` to the API's, so `pnpm dev` starts both.

`next.config.ts` sets `agentRules: false` (BRA-18), so `next dev` writes no `AGENTS.md`. The
generated `apps/web/AGENTS.md` was removed on purpose and must not come back: agents are pointed to
the docs by this file. The docs for the installed Next.js version are in
`apps/web/node_modules/next/dist/docs/`; read the relevant guide there before using a Next.js API.

## Detailed guides

Read the guide that covers the area you are about to change. They are normative, not
suggestions.

- [`.claude/docs/architecture-fsd.md`](.claude/docs/architecture-fsd.md) — layers, slices,
  segments, the Next.js `app/` collision, import rules, where a new file belongs
- [`.claude/docs/code-style.md`](.claude/docs/code-style.md) — TypeScript, React, Server
  Components, naming, styling, static rendering
- [`.claude/docs/state-management.md`](.claude/docs/state-management.md) — TanStack Query vs
  Zustand vs localStorage, hydration, theme flash
- [`.claude/docs/i18n.md`](.claude/docs/i18n.md) — locales, keys, plurals, formatting
- [`.claude/docs/security-headers.md`](.claude/docs/security-headers.md) — CSP, HSTS,
  Permissions-Policy, cache rules, adding a file to `public/`
- [`.claude/backend/engineering-guide.md`](.claude/backend/engineering-guide.md) — ports and
  adapters, SOLID, boundaries, privacy, moderation, CI gate
- [`.claude/backend/testing.md`](.claude/backend/testing.md) — what to test, boundary checklist,
  the moderation webhook and the moderator's translation
- [`.claude/backend/api-contract.md`](.claude/backend/api-contract.md) — endpoints, limits, error codes, routing
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — branches, commits, PRs, Jira, hooks, CI

## Hard rules

These override any default behaviour.

1. **No comments in source code.** The code and its names carry the meaning. Markdown docs are
   the place for explanation. The legacy HTML in `public/` is exempt: it stays byte-identical.
   So is the generated `src/shared/api/generated/` (written by `pnpm api:generate`, never by
   hand, excluded from lint and format).
2. **TypeScript only.** No `.js`, `.jsx`, `.mjs` or `.cjs` files outside `public/`. A config file
   that a tool can only read as JavaScript is the one exception, and it must be listed in
   `CONTRIBUTING.md` → "What CI checks". Today there is none.
3. **No `any`.** No non-null assertions (`!`). No `as` casts except immediately after a Zod parse
   at a system boundary, and `as const`.
4. **No magic strings.** Routes, published file names, storage keys, query keys and locale codes
   come from `src/shared/config`. If you are about to type a string literal that appears in more
   than one place, add it there instead.
5. **No user-facing string literals outside locale files.** The i18n library is i18next; the rule
   applies now. Every key is added to `ru` and `en` together.
6. **FSD import direction is enforced.** A layer may only import from strictly lower layers,
   always through a slice's or segment's public `index.ts`. ESLint fails the build otherwise.
7. **Nothing makes a route dynamic.** No `cookies()`, `headers()`, `searchParams` reads at request
   time, `no-store` fetches or `revalidate = 0`. The build fails if you try.
8. **Smallest possible change.** Do not refactor unrelated code, rename files, or introduce a new
   pattern when an existing one fits.
9. **No new dependencies** without asking. Search the repo for an existing utility before writing
   a new one.
10. **Never run git commands that write.** No commits, pushes, branches or PRs, and no
    `git add`, `git mv` or `git rm`: use plain `mv` and `rm`, rename detection works at commit
    time. When the user explicitly asks for commits, follow `CONTRIBUTING.md` → "Clean
    history": one logical change per commit, ordered by dependency, each one passing on its own
    (check with `git rebase --exec`) before anything is pushed.
11. **Docs ship with the change.** A change that alters a decision, a pattern, a tool, a command or
    the layout updates the doc that describes it in the same change — never as a follow-up. See
    "Keeping the docs current".

## Workflow expectations

Before implementing, estimate the size:

- **Small** (1–2 files, no architectural impact) — just do it.
- **Medium** (3–10 files) — present the plan first.
- **Large** (10+ files, or any change to architecture, state management, a public URL or a public
  contract) — present current state, proposed solution, affected files and risks, then wait for
  approval.

After implementing, verify: `pnpm run ci` is green (it includes `pnpm api:check`), `pnpm build` shows every route as static
(`○`), `make check test coverage-gate` is green when Python changed, no duplicated logic, no
unrelated files were modified, and every doc the change makes stale is updated. Anything that can only be verified on Vercel is reported as
unverified, never claimed.

When the change adds or alters real behaviour — a rewrite, an endpoint, a validation rule, the
review state machine, a store action, a form, a parser, anything with branches — run the
[`edge-case-bug-hunting`](.claude/skills/edge-case-bug-hunting/SKILL.md) skill against what you
just touched before treating the work as done. Derive the boundary and failure cases, not the
happy path, and either fix what it surfaces or report it. Skip it only for changes with no logic:
docs, formatting, renames, pure config.

## Keeping the docs current

`CLAUDE.md`, `.claude/` and `CONTRIBUTING.md` are how the next person, or the next Claude session,
learns how this repo works. A doc that disagrees with the code is worse than no doc: it is followed.
So a change is not done while a doc it affects still describes the old state.

Before finishing, go through the table and update every row your change touches:

| If the change…                                                                                   | Update                                                                                                            |
| ------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| alters a locked decision (hosting, storage, routing, monorepo, auth…)                            | "Locked architectural decisions" here — only on the user's explicit instruction — and the guide behind it         |
| adds, removes or replaces a library or tool, in any `package.json` or `pyproject.toml`           | "Stack" here; `CONTRIBUTING.md` → "What CI checks" if CI runs it                                                  |
| adds, moves or renames an app, a package or a top-level folder                                   | "Repository layout" here, `README.md` → "Development"                                                             |
| adds, renames or changes a command (`package.json` scripts, `turbo.json`, `Makefile`)            | "Running" here, `README.md`, `CONTRIBUTING.md` → "Pull requests"                                                  |
| introduces a pattern or a convention, or retires one                                             | the guide that owns it in `.claude/docs/` (frontend) or `.claude/backend/` (backend)                              |
| changes FSD layers, slices or import rules, `eslint.config.ts` boundaries or `steiger.config.ts` | `.claude/docs/architecture-fsd.md`                                                                                |
| changes a lint, TypeScript or formatting rule                                                    | `.claude/docs/code-style.md`                                                                                      |
| changes where state lives, a store, a query key or a storage key                                 | `.claude/docs/state-management.md`                                                                                |
| changes locales, the i18n library or formatting helpers                                          | `.claude/docs/i18n.md`                                                                                            |
| changes a header, the CSP, a cache rule or a file in `public/`                                   | `.claude/docs/security-headers.md`                                                                                |
| changes an endpoint, a field, a status, an error code or a limit                                 | `.claude/backend/openapi.json` (`make openapi`), the generated types (`pnpm api:generate`), `api-contract.md`     |
| changes backend layering, ports, adapters or the test policy                                     | `.claude/backend/engineering-guide.md`, `.claude/backend/testing.md`                                              |
| changes CI, a git hook or commitlint                                                             | `CONTRIBUTING.md` → "Git hooks" / "What CI checks"                                                                |
| adds, changes or removes a skill                                                                 | `.claude/skills/README.md`                                                                                        |
| changes what the site or the API stores, logs or sends to a third party                          | the privacy policy texts in `apps/web/src/screens/privacy/config/locales/` (both languages) and their update date |
| settles an open question                                                                         | the doc that owned the question, so the answer is not left in chat                                                |

How to write it:

- Edit the existing section. Do not append a changelog or a "recently changed" note; git history
  keeps that.
- Record the decision and why, not the diff: what to use, where it goes, what is forbidden.
- Do not document what the code already states plainly (a function's parameters, a file's
  contents); document what someone would get wrong without being told.
- If nothing in the table applies, no doc changes. Say so when you report the work.
