# Working in this repository

Branches, commits and pull requests. The rules are the same for the site and the API.

## Branches

`main` is protected and always releasable: never push to it directly; every change goes through
a pull request with green CI. Everything else is a short-lived branch off `main`.

```
<type>/BRA-<number>/<short-dashed-description>
```

The type is the same as the commit type (below). The Jira key is uppercase, exactly as in Jira.
The description is latin, lowercase, 2–5 words that name the task.

```
chore/BRA-1/nextjs-scaffold
feat/BRA-6/reviews-endpoint
fix/BRA-12/workbook-theme-flash
docs/BRA-14/backend-testing-guide
```

The key is mandatory: Jira uses it to attach the branch, its commits and the pull request to the
task and to move its status. A branch with no key never shows up on the task.

A branch with no Jira task is only for trivia that never enters the tracker (`ci/fix-pnpm-cache`).
Anything a visitor sees has a task.

A branch lives until it merges and is deleted right after. There is no long-lived `develop`
branch.

## Commits — Conventional Commits

```
<type>(<scope>): <description>

[body — why, if not obvious]

BRA-<number>
```

The subject is short (up to ~72 characters), **in English**, imperative mood, no trailing period.
Branch names, PR titles and documentation are English as well.

The Jira key goes on its own line in the footer, after a blank line, in uppercase. Keep it out of
the subject: the subject is read by people, the footer by Jira.

```
chore(infra): scaffold the Next.js app and serve the legacy pages from public

BRA-1
```

```
feat(reviews): accept a review behind Turnstile and a rate limit
fix(atlas): keep the embed camera still on resize
refactor(web): move the theme toggle into shared/ui
docs(api): describe the moderation state machine
chore(deps): bump next to 16.4.x
ci: cache the uv download
```

### Types

| Type       | When                                                      |
| ---------- | --------------------------------------------------------- |
| `feat`     | new user-facing functionality                             |
| `fix`      | a bug fix                                                 |
| `refactor` | a code change that does not alter behaviour               |
| `perf`     | a performance improvement                                 |
| `style`    | formatting that does not change meaning                   |
| `docs`     | documentation, including `.claude/`                       |
| `test`     | tests                                                     |
| `build`    | build, dependencies                                       |
| `ci`       | pipelines                                                 |
| `chore`    | anything else that does not belong in the product history |
| `revert`   | reverting a commit                                        |

### Scopes

`web`, `ui`, `atlas`, `api`, `reviews`, `stats`, `i18n`, `deps`, `ci`, `docs`, `infra`.

The scope is optional when a change is not tied to one place.

### Breaking changes

A `!` after the scope plus a footer:

```
feat(api)!: rename the review status field

BREAKING CHANGE: the site and the API must update together.

BRA-6
```

### Clean history

A branch is read commit by commit — in review, in `git log`, in `git bisect`. Shape it before
you push:

1. **One logical change per commit.** A refactor, a new feature and a config change are three
   commits, even when they happened in one sitting. If the subject needs "and" to join two
   unrelated things, split it.
2. **Every commit works on its own.** Types, lint and tests pass at each commit, not only at the
   tip, so any commit can be reverted, cherry-picked or bisected.
3. **Order by dependency.** What later commits build on comes first: tooling, then shared code,
   then features, then screens. A commit never imports something a later commit adds.
4. **What belongs together ships together.** `package.json` with `pnpm-lock.yaml`; a component with
   its test and story; an API change with its schema and generated types (see "What must ship in
   one commit" below).
5. **No fix-up commits in a pushed branch.** "fix typo", "wip", "address review" do not reach
   `main`. Before pushing, fold a fix into the commit it belongs to:

   ```bash
   git commit --fixup <sha>
   git rebase --autosquash origin/main
   ```

   After a review, add new commits rather than rewriting what the reviewer has already read; squash
   them before merging if they only patch earlier ones.

6. **The body says why.** The subject says what changed; the body explains a choice that is not
   obvious from the diff — a constraint, a rejected alternative, a bug it avoids.
7. **Check every commit before you push.** The `pre-commit` hook checks the working tree, not the
   commit, so a commit can pass the hook and still be broken on its own. Replay the branch:

   ```bash
   git rebase --exec "pnpm run ci" origin/main
   ```

   It stops at the first commit that fails. A clean run leaves the history unchanged.

Docs may land in one closing commit when their edits for several commits are interleaved in the
same files; the branch as a whole still ships them with the change.

## Jira (project BRA)

The key is `BRA-<number>`, always uppercase: `BRA-6`, not `bra-6` or `Bra6`. Jira does not
recognise a lowercase key and the link silently fails.

Three places must carry it, each giving a different link:

| Where                                 | Why                                                       |
| ------------------------------------- | --------------------------------------------------------- |
| Branch name                           | Jira shows the branch on the task and offers to open a PR |
| Commit footer                         | commits appear in the task's development panel            |
| PR title — at the end, in parentheses | the PR attaches to the task and moves its status          |

You move the status yourself:

| When                                   | Status                                      |
| -------------------------------------- | ------------------------------------------- |
| Picked it up, opened a branch          | **In Progress**                             |
| Opened a pull request                  | **In Review**                               |
| PR merged into `main`                  | **Done**                                    |
| Waiting on a reply, another PR, access | **Blocked**, with a comment saying what for |

One task — one branch — one PR. If a task grows, split it into sub-tasks in Jira rather than
dragging unrelated changes into one branch. If a PR closes several tasks, list every key on its
own footer line, and comma-separate them in the PR title: `(BRA-6, BRA-7)`.

## What must ship in one commit

Some files drift apart silently. Change them together:

- **Any endpoint, request or response field, status code, error code or field reason** → the
  FastAPI models and routes, `.claude/backend/openapi.json` (`pnpm backend:openapi`), the generated
  types in `apps/web/src/shared/api/generated` (`pnpm api:generate`) **and**
  [`.claude/backend/api-contract.md`](.claude/backend/api-contract.md), in the same change. CI
  fails when the schema or the types drift from the code.
- **A route, published file or storage key** → `apps/web/src/shared/config` and its tests. A URL that was
  public stays served.
- **An i18n key** → both `ru` and `en`. A key that exists in only one locale is a bug.
- **A change to the atlas** (BRA-5 only) → the file and its pinned `ATLAS_SHA256`.
- **A decision on an open question** → recorded under `.claude/`, not just in chat.
- **A new or changed decision, pattern, tool, command or folder** → the doc that describes it.
  [`CLAUDE.md` → "Keeping the docs current"](CLAUDE.md#keeping-the-docs-current) maps each kind of
  change to its doc. A PR whose docs still describe the old state is not ready for review.

## Pull requests

Run the gate locally before pushing, from the repo root — CI runs the same commands:

```bash
pnpm run ci     # typecheck + lint (FSD boundaries + strict rules) + FSD structure + API types + tests + format check
pnpm build      # every route must be static (○)
pnpm backend:gate   # when anything Python changed: make check test coverage-gate in apps/backend
```

`pnpm format` and `make fix` (in `apps/backend`) fix anything auto-fixable.

The PR title is the commit subject plus the Jira key at the end:
`chore(infra): scaffold the Next.js app and serve the legacy pages from public (BRA-1)`.

The body has three sections and a link:

```
## Summary
What changes and why. A before/after screenshot if the UI changed.

## Verified
What you checked by hand, and what could not be verified locally (anything Vercel-only).

## Checks
pnpm run ci, pnpm build, pnpm backend:gate — with their results.

Closes https://astrotall.atlassian.net/browse/BRA-<n>
```

One PR — one task. Refactoring nearby code "while you are here" goes in a separate PR.

## Git hooks (Husky)

`pnpm install` runs the `prepare` script, which points git's `core.hooksPath` at `.husky/`.
Nothing else is needed from a fresh clone.

**What `pre-commit` runs.**

- Always: `pnpm run ci` — typecheck, lint, FSD structure (Steiger), API types, tests, format check.
- Only when the staged files touch `apps/backend/` or `.claude/backend/openapi.json`:
  `make -C apps/backend check test coverage-gate`. A frontend developer without Python installed is
  not blocked by the backend gate.

If either is red, the commit is blocked.

Before those, a **docs reminder**: when the staged files touch a config — any `package.json`,
`turbo.json`, `pnpm-workspace.yaml`, `commitlint.config.ts`, `.husky/`, `.github/workflows/`, the
web app's ESLint, Steiger, Next, Vitest or TypeScript config, or the backend's `pyproject.toml` or
`Makefile` — and no doc (`CLAUDE.md`, `CONTRIBUTING.md`, `README.md`, `.claude/**/*.md`) is
staged, the hook prints a warning naming them. It never blocks: a version bump needs no doc, and
only you can tell. If the change alters a tool, command, pattern or layout, update the doc that
[`CLAUDE.md` → "Keeping the docs current"](CLAUDE.md#keeping-the-docs-current) maps it to.

**What `commit-msg` runs.** commitlint with `commitlint.config.ts`: the Conventional Commits
preset, the types and scopes above, a header of at most 72 characters, and the Jira key rules —
no key in the subject, and a key in the body or footer stands alone on its line as `BRA-<number>`.
The key itself is optional, for the trivia that has no task. Merge commits are skipped.

**Committing from an IDE or a GUI client.** Those apps do not load your shell profile, so the hook
may not find `pnpm` and fails with `command not found` (code 127). Add the directory that holds
`pnpm` to `~/.config/husky/init.sh`, which Husky sources before every hook:

```sh
export PATH="/opt/homebrew/bin:$PATH"
```

**Bypass.** `git commit --no-verify` (`-n`) skips the hook. CI still runs the same gate on the PR,
so a bypass only defers the failure.

## What CI checks

Defined in [`.github/workflows/ci.yml`](.github/workflows/ci.yml). Each job name is a required
status check on `main`:

- **Frontend (strict)** — a "no JavaScript in source" guard (any tracked `*.js`, `*.jsx`, `*.mjs`
  or `*.cjs` outside `apps/web/public/` fails; there are no exceptions today), `tsc`, ESLint with type information (FSD layer
  boundaries, strict TypeScript, deprecated APIs and complexity limits, `--max-warnings 0`), Steiger (FSD folder
  structure, `--fail-on-warnings`), a Prettier check,
  `pnpm api:check` (the generated API types match `.claude/backend/openapi.json`), the Vitest
  suite (public surface, legacy URLs, API rewrites and the dev-only proxy, atlas checksum, storage
  keys, a type-level check of the generated API types, and component tests in jsdom), `next build`,
  which fails if any route becomes dynamic, and `storybook build`. `apps/web/src/shared/api/generated/` is excluded from ESLint and Prettier.
- **Backend** — run in `apps/backend`: `make check` (a guard that rejects `# type: ignore` / `# noqa` suppressions, the
  OpenAPI drift check, Ruff
  format check, Ruff lint with the complexity budget, mypy strict, import-linter layering
  contracts, vulture dead-code scan), `make test` and `make coverage-gate` (coverage floors).
- **Backend dependency audit** — `make audit` in `apps/backend`, a pip-audit of the locked dependencies.
- **Secret scan** — gitleaks over the full git history, pinned by version and checksum,
  configured by `.gitleaks.toml`.

The reasoning and the exact numbers are in
[`.claude/backend/engineering-guide.md`](.claude/backend/engineering-guide.md) → "CI
enforcement".

A red CI is never merged.
