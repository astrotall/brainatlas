# Code style

Normative. Match this exactly; do not introduce personal variations.

## Language

- TypeScript only, `strict: true`. There are no `.js`, `.jsx`, `.mjs` or `.cjs` files outside
  `public/`.
- `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes` and `noImplicitOverride` are on.
  Handle the resulting `undefined` cases, do not silence them.
- **No comments.** If a block needs explanation, the names are wrong or it belongs in a markdown
  doc. The legacy HTML in `public/` is exempt because it stays byte-identical until it is
  converted.

## Typing

- `any` is banned. Use `unknown` at boundaries and narrow with Zod.
- Non-null assertions (`!`) are banned. Narrow explicitly or return early.
- `as` is banned except immediately after a Zod parse, and in `as const`.
- `interface` for object shapes that are extended or implemented, including component props.
  `type` for unions, intersections, mapped and utility types.
- Prefer union literals over enums. Derive the type from the constant object:

  ```ts
  export const PUBLIC_FILE = {
    ATLAS: 'mozg-3d-atlas-2.html',
    THEME_INIT: 'theme-init.js',
  } as const;

  export type PublicFile = (typeof PUBLIC_FILE)[keyof typeof PUBLIC_FILE];
  ```

- Every exported function has an explicit return type. Local functions may infer.
- Model impossible states out of existence with discriminated unions instead of optional fields
  that must be checked together.

## Validation

Every value entering the app from outside is parsed with Zod before use: HTTP responses,
`localStorage` values, URL search params read on the client, and anything from a third-party
script. The Zod schema is the single definition; the TypeScript type is inferred from it with
`z.infer`, never written twice.

## Files and naming

| Thing                | Convention                                 | Example                               |
| -------------------- | ------------------------------------------ | ------------------------------------- |
| Files and folders    | `kebab-case`                               | `review-card.tsx`, `use-reviews.ts`   |
| Components           | `PascalCase`                               | `ReviewCard`                          |
| Hooks                | `useCamelCase`                             | `useReviews`                          |
| Stores               | `useXStore`                                | `useThemeStore`                       |
| Constant objects     | `SCREAMING_SNAKE_CASE`                     | `ROUTE`, `STORAGE_KEY`, `PUBLIC_FILE` |
| Types and interfaces | `PascalCase`, no `I` prefix                | `Review`, `ReviewCardProps`           |
| Zod schemas          | `xSchema`                                  | `reviewSchema`                        |
| Booleans             | `is` / `has` / `can` prefix                | `isPending`, `hasTranslation`         |
| Event handlers       | `handleX` in the component, `onX` in props | `onSubmit`, `handleSubmit`            |

One component per file, and the file is named after it.

## Exports

- Named exports everywhere.
- Default exports appear **only** in Next.js special files under the root `app/` (`layout.tsx`,
  `page.tsx`, `not-found.tsx`, …) and in tool config files that require one
  (`next.config.ts`, `eslint.config.ts`, `vitest.config.ts`).

## Server and Client Components

- **Server Components by default.** A component is a Server Component unless it needs state,
  effects, browser APIs or event handlers.
- `'use client'` goes on the **leaves** that need it — the toggle, the form, the counter — never
  on a layout, a screen or a widget just because one child is interactive. Pass server-rendered
  children into a client component through `children` instead of moving the parent to the client.
- A client component never imports server-only code. Data a client leaf needs arrives as
  serialisable props or through TanStack Query.
- **Split heavy parts below the first screen.** Interactive code the first screen does not need
  goes behind `lazy()` and `<Suspense>` with a fallback the same height as the content, so it
  ships in its own chunk and nothing jumps when it arrives. Keep anything a link targets (a
  section `id`, its heading) outside the boundary, so `#anchor` links work before it loads. On the home page everything below the first screen is split this way: the knowledge map, the atlas section, the library, the reviews and the team (`ui/lazy-home-sections.tsx`). A section that has no own heading boundary keeps its anchor in the fallback (`<section id>` of the same height). Data that only a lazy section uses lives in its own config file, or the bundler keeps it in the shared chunk; in a statically rendered page the server HTML stays in
  place while the chunk loads, so the fallback only shows on client-side renders. A heavy `iframe` gets `loading="lazy"`, and any timeout
  that judges it starts only when it comes into view (`IntersectionObserver`), or it fails while
  still off screen.

## Static rendering

Every route is statically generated (Vercel Hobby budget). The root layout sets
`dynamic = 'error'`, so the build fails if any of these appear in server code:

- `cookies()`, `headers()`, `draftMode()`, `connection()`;
- reading `searchParams` in a page;
- `fetch` with `cache: 'no-store'` or `revalidate: 0`, or `export const revalidate = 0`;
- a dynamic route segment without `generateStaticParams`.

Anything per-visitor (language, theme, the visit counter, reviews) happens on the client, after
hydration, against `/api`.

## Images

`next.config.ts` sets `images.unoptimized: true` and gives `images.localPatterns` one path that no
file uses, `/__image-optimizer-disabled__` (BRA-17). The site serves only static images, and the
optimizer is a public endpoint that does work per request against the Vercel Hobby quota.

- `next/image` serves the source file as it is. Prepare each image at the size and format it is
  shown in; nothing resizes it at runtime. A file in `public/` follows "Adding a file to
  `public/`" in [`security-headers.md`](security-headers.md).
- `unoptimized` turns the optimizer off in Next: under `next start` and `next dev`, `/_next/image`
  answers `404`.
- `localPatterns` is the second guard, for a host that runs its own optimizer and ignores the flag:
  it allows no real `public/` file as a source. Next always adds `/_next/static/media/**` and
  `/_next/static/immutable/media/**` to the list, so statically imported images are not covered.
- No `loader`, `remotePatterns` or `domains` in the config, and no real path in `localPatterns`.
  `src/shared/config/next-config.test.ts` pins both settings.
- Past the Hobby limits for Image Optimization, a new optimization returns `402` and nothing is
  charged; cached images keep working
  ([Vercel limits](https://vercel.com/docs/image-optimization/limits-and-pricing)). The page
  describes no project pause for this, although BRA-17 says a flood pauses the project.

### Not verified on Vercel

The preview check is pending: deployment is not set up for the monorepo (see `CLAUDE.md`).

- Which build path the project gets. The
  [`@vercel/next` builder](https://github.com/vercel/vercel/blob/155eacfa16840e68ae54bc50ee72fc8e16733857/packages/next/src/utils.ts)
  leaves the image config out of the build output when `unoptimized` is set. It hands the build to
  [Vercel's Next.js adapter](https://github.com/nextjs/adapter-vercel/blob/d966112017156b509171df2fb6b7a80aa20e5a17/packages/adapter/src/utils.ts)
  when `NEXT_ENABLE_ADAPTER=1` and the Next version supports it, and the adapter does not read the
  flag. Whether Vercel sets that variable for this project is unknown.
- Whether the guard holds under the adapter.
  [nextjs/adapter-vercel#133](https://github.com/nextjs/adapter-vercel/issues/133) (open on
  2026-11-29) reports `/_next/image` still resizing with `unoptimized` set, and `400` once
  `localPatterns` matched no real file. Both are the reporter's results, not ours.

On a preview deployment, request `/_next/image?url=%2Fatlas-preview.jpg&w=640&q=75`. A `404` or
another `4xx` passes; a resized image fails. `/atlas-preview.jpg` itself must still answer `200`.

## Components

```tsx
interface ReviewCardProps {
  review: Review;
  onReport: (reviewId: string) => void;
}

export const ReviewCard = ({ review, onReport }: ReviewCardProps): ReactNode => {
  const { t } = useTranslation('reviews');

  const handleReport = useCallback(() => {
    onReport(review.id);
  }, [review.id, onReport]);

  return (
    <article className="rounded-panel border border-line bg-card p-6">
      <p className="text-body text-ink">{review.text}</p>
      <button type="button" className="text-small text-muted" onClick={handleReport}>
        {t('actions.report')}
      </button>
    </article>
  );
};
```

The translation hook above is react-i18next's `useTranslation` (see `i18n.md`).

Rules:

- Arrow function assigned to a `const`, props destructured in the signature.
- Props interface named `<Component>Props`, declared directly above the component.
- No inline object or array literals in JSX props — they allocate on every render.
- No anonymous functions passed to a child that is memoised.
- Early return for loading and empty states rather than nested ternaries in JSX.
- Order inside a component: hooks, derived values, callbacks, effects, early returns, JSX.
- Review text and any other visitor-supplied string is rendered as a text child, never through
  `dangerouslySetInnerHTML`.

## One component per file, and never nested

Inline JSX inside a `return` is fine — you are not required to shred a layout into
sub-components. The rule fires the moment you pull a piece out as a `<Child />`: it moves to its
own file under `ui/`, named after it, and is imported. A second component declared in the same
file is not allowed.

Never declare a component or a hook inside another component's body. It is recreated on every
render, loses its identity, and `react-hooks/static-components` rejects it. Components and hooks
live at module top level or in their own file. Only the slice's public entry point is exported
from `index.ts`; private sub-components are imported by relative path inside the slice.

## When a component is doing too much

Split it — logic into a hook in the slice's `model/`, UI pieces into their own files under
`ui/` — as soon as any one of these is true:

- its JSX runs past roughly 100 lines and you scroll to follow the structure;
- more than four or five `useState` sit together;
- more than two `useEffect` watch different things;
- two levels of abstraction share the file — a screen skeleton next to a single control's markup;
- business logic and presentation are mixed — the component knows a query key, a validation rule
  and a border colour at once;
- you catch yourself copy-pasting markup or a `handleX` into another file — it belongs in
  `shared`;
- a prop is drilled through three levels for one line at the bottom.

## Styling

- Tailwind utility classes only. Inline `style` objects only where Tailwind cannot express it.
- Native form styling is off for every `button`, `input`, `select` and `textarea` (`appearance: none` under `:where` in the base layer of `globals.css`), so Safari draws them like Chrome. A control draws its own look instead: the select adds a chevron icon, the quiz radio is a ring that thickens when checked. A new native control needs its look written, not left to the browser.
- Site search (workbook, library) goes through `matchesQuery` from `shared/lib`: every word must be found, and a Russian word of five letters or more is matched without its last vowel or soft sign, so «память» finds «памяти». Every example in a search placeholder must return something. When nothing is found, `suggestQuery` looks for a word one letter away (missing, extra, wrong or two swapped) among the searched texts, and the screen offers it with `SearchSuggestion`; results are never corrected silently.
- Every screen's `<main>` has `id={MAIN_CONTENT_ID}`, the target of the header's skip link. Choosing a workbook topic focuses the lesson region, checking a topic quiz focuses its result.
- When a step replaces the control that had the focus (the quiz's next question, its result), the focus moves to the new heading (`useStepFocus` in `features/take-quiz`).
- A form error is shown right under the field it names, linked to it with `aria-describedby`, and the focus moves to that field after the failed submit (`useErrorFocus` in `shared/lib`, used by the review and the question forms). Only an error about no field stays above the submit button.
- All colours, font sizes, radii and widths come from the tokens in
  `src/app/styles/globals.css`. Never a raw hex value or a raw pixel number in a component;
  spacing uses Tailwind's 4px scale (`p-6`, `gap-2.5`).
- Colour tokens are semantic and switch with the theme on their own: `bg-page`, `text-ink`,
  `text-muted`, `border-line` (decoration and dividers), `border-control` (the edge of an input or an answer option, at least 3:1 against the page and the card), `bg-card`, `bg-accent`, `text-on-accent`, and `brand-red`,
  `brand-amber`, `brand-green`, `brand-blue`, `brand-violet`, plus the calmer `brand-terracotta` and `brand-indigo` that the library uses for text instead of the logo's red and violet. A component written with them works
  in both themes, so `dark:` is only for the rare case a token cannot express. `logo-*` colours are the same in both themes on purpose, and so are `sun`, `sun-ray`, `moon`, `moon-star` (the theme toggle) and `flag-*` (the language switch), which draw real-world colours; `aspect-atlas` is the ratio of the atlas preview image. `animate-float-in` is the entrance of anything that pins itself to the top on scroll (the header's sections pill on desktop, the menu button on phones), switched on by `useIsScrolledPast` from `shared/lib`; the desktop pill tucks away while the page scrolls down and returns on the first scroll up or when a link in it takes the focus (`useScrollDirection`); the scroll-to-top button reads the same hook. Anchor links scroll smoothly through `scroll-behavior: smooth` on `html` (off under `prefers-reduced-motion`), with `scroll-padding-top` so a section's heading lands below the pinned pill; `data-scroll-behavior="smooth"` on `<html>` tells Next.js to switch it off during its own route changes. Content appears with motion, never hidden by JavaScript: `PageHeading` (and the hero buttons) play `animate-rise-in` on load, and every direct child of `Section` gets the `reveal-on-scroll` utility, a CSS scroll-driven animation (`animation-timeline: view()`) that fades and lifts a block over its first 8rem on screen. Browsers without scroll timelines and visitors with reduced motion get the content static, so it is always in the HTML and visible to search engines and without JS. A new section built on `Section` animates with no extra code; anything outside it opts in with `reveal-on-scroll`. A new colour is a new token in both `:root` and `.dark`.
- Type sizes are tokens too: `text-display`, `text-title`, `text-heading-lg`, `text-heading-md`,
  `text-heading`, `text-lead`, `text-body`, `text-nav`, `text-small`, `text-fine`, `text-caption`,
  `text-stat` (with `-sm` variants for narrow screens), plus `tracking-display`, `tracking-title`,
  `tracking-heading`, `rounded-panel`, `max-w-content`, `max-w-heading`, `max-w-intro`.
- The theme is applied before first paint so there is no flash (see `state-management.md`).
- Tailwind scans only `src/` (`@import 'tailwindcss' source('../..')`); the legacy HTML in
  `public/` is not scanned and carries its own styles.

## Lists

- `key` is a stable domain id, never the index.
- Long lists (the review wall) are paginated by the API, not rendered in full.

## Performance

- `useCallback` for any function passed to a memoised child or into a dependency array. Do not
  wrap functions that are only called locally.
- `useMemo` only for genuinely expensive work or referential stability, not for arithmetic.
- Subscribe to Zustand with a narrow selector. ESLint rejects `useXStore()` and selectors that
  return a new object literal. See `state-management.md`.
- Ship the smallest client bundle that works: a Server Component costs nothing on the client.

## Async and errors

- `async/await`, never raw `.then()` chains.
- No deprecated APIs. ESLint runs with type information (`projectService`) so
  `@typescript-eslint/no-deprecated` can see `@deprecated` tags in every dependency's types, React's
  included; a deprecated call fails the lint like any other error.
- Never swallow an error. Either surface it to the visitor through a translated message or
  rethrow it so a boundary handles it.
- Errors thrown by the API layer are typed application errors, not raw fetch failures.
- No `useEffect` for data fetching. That is TanStack Query's job.
- `useEffect` is a last resort in general. Prefer deriving during render, event handlers, or a
  store subscription.

## Testing

- Vitest, next to the code it protects: `*.test.ts` runs in node, `*.test.tsx` in jsdom with
  Testing Library and `@testing-library/user-event`. Query by role and accessible name, the way a
  visitor or a screen reader finds the element; a test that needs a `data-testid` is a sign the
  markup is not accessible.
- Components are tested only when they hold behaviour worth protecting (a choice, a toggle, a
  stored value, a fallback); pure layout is checked in Storybook instead.
- Config and routing invariants (public surface, legacy URLs, pinned checksums, storage keys) are
  tested against the real files, not mocks.
- Zod schemas covering API responses have a test with a realistic fixture.
- Snapshot tests are not used.

## Storybook

- Every component in `shared/ui`, and every feature and widget with UI, has a `*.stories.tsx`
  next to it. Stories use Storybook's default export (`export default meta`), the one other place
  a default export is allowed.
- Story args and test fixtures may hold sample copy as literals: they never ship. Shipped
  components still take every string from a locale file.
- The toolbar switches theme and language through the real stores, so a story shows exactly what
  the site renders. The a11y addon's panel lists accessibility violations for the open story; check
  it for every new component.

## `shared/ui`

- Components there know nothing about translations, stores or routes: text, state and handlers
  come in as props. They hold no hooks, so they render in Server and Client Components alike.
- Icons live in one file, `shared/ui/icon/icons.tsx`: each SVG is an entry in `ICON_SHAPES`, and
  `<Icon name={ICON.STAR} />` draws it with `currentColor`, so size and colour come from classes.
  A new icon is a new `ICON` name plus its shape there, not a new component file. Icons are
  decorative (`aria-hidden`); the control around them carries the accessible name. The logo and
  illustrations such as the 404 rings are not icons and stay with their components.
- Links render a plain `<a>`. Every destination today is a legacy HTML page or an in-page anchor,
  which `next/link` client navigation would break; switch a link to `next/link` only once its
  target is a Next.js route.

## Before you finish

1. Types pass with no new errors.
2. No `any`, `!`, unexplained `as`, or comments were introduced.
3. No user-facing string literal was introduced outside a locale file.
4. No new magic string that should have gone into `src/shared/config`.
5. `pnpm build` still lists every route as static.
6. No unrelated file was modified.
