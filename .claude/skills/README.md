# Skills — global

Skills are organised by scope. This directory holds **global** skills: cross-cutting ones that
apply to the whole repo, both the site and the API.

Claude Code discovers skills in every `.claude/skills/` directory and offers all of them:

| Scope        | Location                       | Loads                              |
| ------------ | ------------------------------ | ---------------------------------- |
| **Global**   | `.claude/skills/` (here)       | everywhere                         |
| **Frontend** | `apps/web/.claude/skills/`     | when working under `apps/web/`     |
| **Backend**  | `apps/backend/.claude/skills/` | when working under `apps/backend/` |

Scoped skills are offered with a path prefix (e.g. `apps/backend:<name>`), and a scoped skill wins over
a global one of the same name when you are working in that directory. The frontend is the `apps/web` package and the API is `apps/backend`.

Put a skill here when it applies to the whole repo. If it targets only the site — FSD, Next.js,
Tailwind, state, i18n — put it in `apps/web/.claude/skills/`. If it targets only the
Python API — ports and adapters, FastAPI, Redis, the moderation webhook, the translation step — put
it in `apps/backend/.claude/skills/`, so it does not surface where it is irrelevant. Both directories
are created with their first skill.

Skills follow the same scopes as commits (`web`, `ui`, `atlas`, `api`, `reviews`, `stats`, `i18n`,
`deps`, `ci`, `docs`, `infra`): name a skill after what it does, and say in its description which
of those areas it covers.

## Current global skills

- **[`edge-case-bug-hunting`](edge-case-bug-hunting/SKILL.md)** — adversarial QA: boundary-value
  analysis, destructive/negative testing, pairwise, state-transition and mutation gaps, then
  writes failing regression tests. Cross-cutting: it covers the public surface and legacy URLs
  (`web`, `infra`), the reviews and stats API (`api`, `reviews`, `stats`), and the translation
  step, so it lives here.
