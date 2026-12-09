# frontend/: agent guide

React 19 + Vite + TypeScript + Tailwind CSS v4 single-page app. It talks only to the
FastAPI backend, through `/api` (Vite proxies it to `localhost:8000`). The root
[AGENTS.md](../AGENTS.md) applies here too. This file adds what you need inside `frontend/`.

## Map

| Path | Owns |
| --- | --- |
| `src/App.tsx` | Routes (pages are `lazy`), `ProfileGate` (no session goes to `/login`, a new profile to `/welcome`) |
| `src/pages/auth/AuthPage.tsx` | Sign in and create an account. A 401 elsewhere fires `SIGNED_OUT_EVENT` (`lib/api.ts`) and returns here |
| `src/components/AppShell.tsx` | Sidebar, mobile drawer, nav badges |
| `src/components/ui.tsx` | The design system: `Card`, `Button`, `Field`, `TextInput`, `Select`, `SegmentedControl`, `StatTile`, `StatusPill`, `Meter`, `EmptyState`, `ErrorState`, `Skeleton`… |
| `src/components/Sheet.tsx`, `Toast.tsx` | Modal sheet on native `<dialog>`. `useToast()` |
| `src/components/charts/` | `TrendChart`, `CategoryBars`, `SegmentedBar` (hand-built SVG/HTML, no chart library) |
| `src/lib/api.ts`, `types.ts` | Every backend call and its response type. `ApiError`, `errorMessage` |
| `src/lib/useApi.ts`, `shell.tsx`, `theme.ts`, `format.ts` | Data loading hook, profile/badge context, light/dark, CAD and date formatting |
| `src/pages/` | One folder per screen. Shared screens (Dashboard, Onboarding, Settings) at the top level |
| `src/index.css` | Design tokens (CSS variables, light and `[data-theme="dark"]`) mapped to Tailwind with `@theme inline` |

## Rules that bite here

- **Money stays a string** (`"50.00"`) from the API until display. Format with
  `cad()` from `lib/format.ts` (true minus sign, `signed` for +/−). Never do arithmetic
  for anything the backend can compute: figures come from Python.
- **Use the design system.** Reach for `ui.tsx` before writing a new control. Colours
  only through tokens (`bg-surface`, `text-ink-2`, `text-accent-ink`, `bg-warning-soft`…),
  never raw hex, so dark mode keeps working. Status colours (good/warning/critical) mean
  state, always with an icon or text, never as a chart series colour.
- **Every screen has four states:** loading (`LoadingCards`/`Skeleton`), empty
  (`EmptyState` with the next action), error (`ErrorState` with retry, message from the
  API), and data. Bad input shows `InlineError`, never a crash.
- **AI answers show their work.** Anything from the agent renders through
  `pages/ask/AnswerCard.tsx`: the tool and the LLM's reason, what Python calculated or
  which passages were found (with links), and who wrote the explanation. A model
  suggestion shows its confidence and goes to the review queue below the threshold.
- **Charts** follow the dataviz rules: one axis, legend plus a table view, thin marks
  (≤24px columns, 4px rounded ends), hover/focus tooltips, series colours from
  `--series-*` tokens in fixed order.
- **Copy** is Canadian English and uses glossary terms from
  [ai/context/domain.md](../ai/context/domain.md): paycheque, chequing, Ask Buddy,
  Tax Learning Centre. Keep it short and plain. Say what happens next.
- **Plain language:** explain a money or AI term the first time a screen shows it (one
  short sentence, e.g. net worth, deficit, GIC), say confidence as "N% sure", and ask the
  user a question rather than offering a one-click "confirm" of an unsure guess. AI step
  tags in `AnswerCard` are "AI model", "Calculator", "Search", "Fixed text".
- **Readable:** text at least 12 px, explanations and hints at least 13 px. `ink-2` and
  `ink-3` meet 4.5:1 on `bg`/`surface`/`surface-2`, so don't lighten them. Buttons 40 px high.
- **Accessibility:** every icon-only button has an `aria-label`. Inputs go through
  `Field` (label + hint + error ids). Focus is visible. Motion respects
  `prefers-reduced-motion`. Check 390px width: nothing may scroll sideways.

## Common tasks

- **New screen:** create `src/pages/<area>/<Name>Page.tsx` (default export), add a
  `lazy` route in `App.tsx` and a nav entry in `AppShell.tsx`.
- **New API call:** add the function to `api` in `lib/api.ts` and its type to
  `lib/types.ts`, matching the backend's Pydantic schema field for field.
- **Check it in a browser:** `./scripts/dev`, open http://localhost:5173, then
  Settings → Load demo profile for synthetic data.

## Tests

Vitest + Testing Library in jsdom. Test files sit beside the code (`*.test.ts(x)`).
`src/test/setup.ts` stubs `matchMedia` and `<dialog>`'s modal methods. Mock the network
with `vi.stubGlobal("fetch", …)`. Run `./scripts/test` (both suites) or
`npm --prefix frontend test`. `./scripts/lint` type-checks with `tsc`.
