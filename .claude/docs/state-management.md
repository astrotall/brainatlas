# State management

Three owners exist. Mixing them up is the fastest way to get hydration errors, a theme flash or
two copies of the same data drifting apart. Decide which one owns a piece of state before writing
it.

Zustand holds the theme (`features/switch-theme`) and the workbook progress (`entities/workbook`).
The interface language is not state at all: it is the URL (`/en/…` or not), see `i18n.md`.
TanStack Query owns the reviews list, the review submission and the visit counter; its `QueryClient` is created in
`AppProviders`.
This document is the contract both follow.

## Ownership

| State                                                 | Owner                                                         | Why                                                           |
| ----------------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------- |
| Reviews, the visit counter, anything served by `/api` | **TanStack Query**                                            | Server state: it lives in Redis behind the API.               |
| Theme                                                 | **Zustand**, persisted to `localStorage`                      | Small, read everywhere, survives a reload.                    |
| Interface language                                    | **The URL**; the last one is kept in `conn_lang`              | Each language is its own static page, so nothing switches.    |
| UI state shared by several slices (an open dialog)    | **Zustand**                                                   | Ephemeral, dies with the page.                                |
| Workbook notes and best quiz scores                   | **Zustand** in `entities/workbook`, written to `localStorage` | Private to the visitor's device. Nothing is sent to a server. |
| Form field values, a collapsed panel, a draft review  | **Local `useState`**                                          | Never lift a text input into a global store.                  |

The rule that matters most: **server state is never copied into a store.** A review list in
Zustand "for speed" drifts from the server and you end up reconciling two sources. Query owns it;
components read it through a query hook.

## localStorage keys

The keys were fixed by the legacy pages, and existing visitors already have values under them:

| Key                        | Holds                          | Format                                    |
| -------------------------- | ------------------------------ | ----------------------------------------- |
| `conn_lang`                | `ru` or `en`                   | plain string                              |
| `neuroctivity-theme`       | the theme choice               | plain string                              |
| `neuroctivity-workbook-v1` | workbook notes and best scores | JSON, as the old `workbook.html` wrote it |

- The keys come from `STORAGE_KEY` in `src/shared/config`. A test checks that the files in
  `public/` that read them (the atlas and `locale-init.js` read `conn_lang`, `theme-init.js` reads
  the theme) use the same literals. `conn_lang` is written by `locale-init.js` on every page load
  (the language of the page, or `ru` where it keeps a visitor on Russian) and by `LanguageSwitch`;
  no store holds it.
- Language and theme stay **plain strings**. Zustand's `persist` middleware wraps values in JSON
  (`{"state":…,"version":…}`) by default, which would break the atlas and `theme-init.js` reading
  the same key and lose every visitor's setting. Use a custom storage adapter that reads and writes the raw
  string, and parse what it reads with Zod (an unknown value falls back to the default). That
  adapter is `createRawStringStorage` in `shared/lib`; use it for any persisted store.
- The workbook is the one exception. `neuroctivity-workbook-v1` stays the legacy JSON
  `{notes, best, currentTopic}`, and the notes panel must tell the visitor when a write fails so
  they can export before losing work. The persist middleware cannot report that, so
  `useWorkbookStore` reads with `readStoredString`, writes with `writeStoredString` (which returns
  whether it saved) and keeps `isSaveFailed`. `parseProgress` is lenient like the old page: a note
  that is not a string is dropped, a score becomes a number clamped to 0–100, an unknown topic
  opens the first one, and notes under ids it does not know are kept so a rewrite never loses
  them. Topic ids (`neuron`, `action-potential`, …) are storage keys: never rename one.
- A store that writes by hand still hydrates in an effect, and any action that runs before
  hydration reads storage first, so an early click cannot overwrite saved notes with defaults.
- Reading `localStorage` can throw (private mode, disabled storage). Catch it and fall back to
  the default.

## Hydration and the theme flash

The HTML is generated at build time, so the server cannot know a visitor's theme or language.

- **Theme:** a small static script file loaded in the root layout's `<head>` reads
  `neuroctivity-theme` before first paint and sets the `dark` class the colour tokens switch on.
  Without it a dark-theme visitor sees the page paint light and then switch. The script is
  `public/theme-init.js`, a plain synchronous `<script src>` in the root layout's `<head>`, so it
  runs before the body is parsed. `next/script` with `beforeInteractive` is **not** enough: in the
  App Router it only preloads the file and runs it from Next's queue after the framework loads,
  which is after first paint. That is why `@next/next/no-sync-scripts` is off for
  `src/app/ui/root-layout.tsx` alone, in `eslint.config.ts`. The script's key, value and class are
  checked against `src/shared/config` by a test. It is not inline (see `security-headers.md`). The `<html>`
  element gets `suppressHydrationWarning` for that one attribute only.
- **Language:** every page is built once per language, so the HTML is already in the right one.
  `public/locale-init.js` (loaded the same way as `theme-init.js`, before it) sends a visitor who
  saved English, or who is outside the CIS with nothing saved, from a Russian page to its `/en`
  version before anything paints. Never read `localStorage` during render — the server output and
  the first client render must match.
- The open workbook topic is also in the address: `#<topic id>`, written with `history.replaceState` and read by `useTopicAddress` (`screens/workbook`) on load and on `hashchange`. A known id wins over the saved `currentTopic`; an unknown one is ignored. The ids live in `WORKBOOK_TOPIC` (`shared/config`), so the home page links to lessons without loading the workbook texts. They are storage keys and public addresses: never rename one.
- Workbook search only filters the list. It never changes the open lesson, the saved topic or the address.
- A lesson links to the atlas through `?mode=` (`TOPIC_ATLAS_MODE` in `screens/workbook/config`); a test checks each mode against the atlas file. Topics with no fitting view have no link.
- Randomised content (quiz order) renders only on the client, behind `useIsClient` from
  `shared/lib`, so the server HTML and the first client render match.
- Components that depend on persisted client state render a stable placeholder until the store
  has hydrated, rather than guessing and correcting.

## TanStack Query

Used exclusively for the same-origin API under `/api`.

### Query keys

Never write a key array inline. Every key comes from `src/shared/config/query-keys.ts`.

```ts
import { QUERY_KEY } from '@/shared/config';

useQuery({
  queryKey: QUERY_KEY.reviews.list(locale),
  queryFn: () => fetchReviews(locale),
});
```

Key structure is hierarchical so a broad invalidation cascades:

```
[REVIEWS]                      everything review-related
[REVIEWS, 'list', locale]      one locale's approved reviews
[STATS, 'visits']              the visit counter
```

### Defaults

Set once in `createQueryClient` (`src/app/config/query-client.ts`), which `AppProviders` calls:

- `staleTime` 60 seconds.
- `retry` 2 with exponential backoff; never retry a 4xx.
- Responses are parsed with Zod in the `api/` segment before they reach a component.

### Mutations

- Requests go through `requestJson` in `shared/api`: it parses the body with the caller's Zod
  schema and throws an `ApiError` (status, code, field reasons, `Retry-After`) read from the error
  envelope. Feature code maps `code` and `reason` to translated messages; the API's English
  `message` is never shown.
- The list (`useReviews` in `entities/review`) asks for exactly `?lang=ru` or `?lang=en`, the
  canonical query, and keeps every valid item while dropping a malformed one, so one bad record
  never blanks the section. Since BRA-46 the API returns the 6 newest per page with a `nextCursor`
  (`api-contract.md` → `GET /api/reviews`), so the home page shows at most 6 until the web
  counterpart (home page + "All reviews" with infinite scroll) asks for the later pages.
- Submitting a review sends the Turnstile token with the request. Each token is single use: the
  form ties it to the attempt it was issued for and remounts the widget after every send, so a
  retry never resends a spent token, while a client-side validation error keeps it. A `429`
  names the minutes from `Retry-After`; `links_not_allowed`, server `too_short` and
  `turnstile_failed` each get their own message; anything else is the generic failure.
- The visit counter (`entities/visit`): `AppProviders` calls `useRecordVisit`, which sends
  `POST /api/visit` once per page load (a module flag, so React's development double effect does
  not count twice), bodiless and `keepalive`, ignoring the answer and never retrying, as the
  contract asks. The footer reads `GET /api/stats` through `useVisitStats` and shows `—` until a
  valid answer arrives or after any failure; counts are integers with `total ≥ today`, formatted
  with `formatCount`. The CDN keeps the numbers up to about 30 minutes, so a fresh visit may not
  show yet.
- A submitted review is `pending`. Do not optimistically insert it into the approved list.
- The form is `SubmitReview` in `features/submit-review`; it does not talk to the network. The
  caller passes `onSubmit`, a function returning a promise: the home page passes `usePostReview()`,
  the TanStack Query mutation exported by the same feature.
- Submission runs through React 19's `useActionState`, on the form's `action`: the action
  (`model/submit-review-action.ts`, a plain function, tested without React) returns
  `editing | sent | failed` plus the validation error, and `isPending` disables the button. React
  queues a second submit behind the first; the action ignores it once the review is `sent`, so a
  double click never sends twice, while a retry after `failed` goes through. Reset ("write another")
  is a second intent of the same action.
- The draft (`rating`, `text`) stays in `useState`, controlled: after a form action React resets
  uncontrolled fields, and the draft must survive a failed send.
- The client checks the rating and the text length before sending, counting code points after
  trimming and NFC, as the API does. The limits in `config/review-limits.ts` are tested against
  `.claude/backend/openapi.json`. The server stays the authority: it also rejects links and
  invisible characters the client does not check.
- The Turnstile widget and its script loader are `TurnstileWidget` in `shared/ui`, shared by the
  review and the question forms; every attempt renders a fresh widget (its `key` is the attempt
  count), because a token is spent by the attempt that used it.
- The question form (`AskQuestion` in `features/ask-question`, page `/psychologist`) follows the
  same pattern: `useActionState`, a controlled draft (`text`, optional `name` and `contact`),
  limits in `config/question-limits.ts` tested against the contract, and a blank name or contact
  left out of the request. The contact format check (Telegram `@handle` or ASCII email) mirrors
  `contact_violation` in the backend so the form never refuses what the API accepts; the API's
  `invalid` and `links_not_allowed` for `contact` show one message. Its
  counter reads `GET /api/questions/stats` through `useQuestionStats` (`entities/question`,
  `QUERY_KEY.stats.questions`). The answer can be about 30 minutes old, so after a `202` the
  mutation adds one to the cached total (`countDeliveredQuestion`) instead of refetching.
- A successful send changes no approved list, so nothing is invalidated. A future mutation that
  does change one invalidates the narrowest key that covers it.

## Zustand

- One store per concern, in the `model/` segment of the slice that owns it.
- **Always select narrowly.** Reading the store object re-renders the component on every unrelated
  change. ESLint enforces this:

  ```ts
  const theme = useThemeStore((state) => state.theme); // correct
  const { theme } = useThemeStore(); // forbidden
  ```

- Select multiple fields with `useShallow`, not by returning a new object literal.
- Actions live in the store next to the state they mutate. Components call actions; they do not
  call `set` themselves.
- Never store derived state. Compute it in a selector.
- Keep genuinely local state next to the component that owns it with `useState`. Promote it into
  a store only when more than one slice must see a consistent view of it.
