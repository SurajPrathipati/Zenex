# Zenex 2.0 — Design System

## Visual Direction
- **Aesthetic:** Premium modern SaaS — minimal, calm, high-contrast, and distinctive.
- **Palette:** Deep navy (`#060914`, `#0b1121`, `#111a31`), soft white (`#f7f9fc`, `#ffffff`), violet (`#7c3aed` / `#8b5cf6`), and blue (`#2563eb` / `#3b82f6`) accents.
- **Mode:** Hybrid **light & dark** theme, persisted in `localStorage` (`zenex-theme`) and respecting `prefers-color-scheme` on first load.

## Semantic Color Tokens (`frontend/src/index.css`)
Tokens are stored as space-separated RGB channels so Tailwind opacity modifiers (`bg-brand-violet/15`) work automatically across both themes.

| Token | Light Mode (RGB) | Dark Mode (RGB) | Usage |
| --- | --- | --- | --- |
| `--color-canvas` | `247 249 252` | `6 9 20` | Application backdrop |
| `--color-surface` | `255 255 255` | `11 17 33` | Cards, sidebar, header |
| `--color-surface-muted` | `241 245 249` | `17 26 49` | Subtle wells, hover fills |
| `--color-surface-elevated` | `255 255 255` | `22 33 61` | Modals, popovers |
| `--color-ink` | `11 17 33` | `244 247 255` | Primary text |
| `--color-ink-muted` | `71 85 105` | `169 182 209` | Secondary text |
| `--color-ink-subtle` | `100 116 139` | `120 135 168` | Captions, metadata |
| `--color-line` | `226 232 240` | `30 43 74` | Borders, dividers |
| `--color-brand-violet` | `124 58 237` | `139 92 246` | Primary accent |
| `--color-brand-blue` | `37 99 235` | `59 130 246` | Secondary accent |
| `--color-status-ok` | `16 185 129` | `52 211 153` | Healthy / success |
| `--color-status-warn` | `245 158 11` | `251 191 36` | Degraded / warning |
| `--color-status-error` | `239 68 68` | `248 113 113` | Offline / error |

## Typography
- **Display:** `Plus Jakarta Sans` (headings, hero, brand wordmark)
- **Body / UI:** `Inter` (readable, compact UI copy)
- **Mono:** `JetBrains Mono` (endpoints, latency, version codes, JSON output)

## Spacing, Radii & Elevation
- Cards use `rounded-2xl` (`1.125rem`) with `1px` `border-line`.
- Interactive controls (buttons, inputs, nav pills) use `rounded-xl` (`0.875rem`).
- Badges use `rounded-full`.
- Primary shadows: `shadow-soft` for elevated hero/feature cards.

## Motion Language (Framer Motion)
- Wrapped in `<MotionConfig reducedMotion="user">` for OS reduced-motion accessibility.
- **Navigation indicator:** Spring-animated `layoutId="zenex-sidebar-active"` pill.
- **Page transitions:** Subtle fade + vertical settle (`y: 10 → 0`, `200ms easeOut`).
- **Button feedback:** Subtle tap scale (`0.98`, `120ms`).
- **Theme icon swap:** Quick rotate/fade (`180ms`).

## Shared Primitives (`frontend/src/components/ui/`)
- `Button` — variants: `primary`, `secondary`, `ghost`, `danger`; sizes: `sm`, `md`, `lg`.
- `Card`, `CardHeader`, `CardContent` — bordered surface containers.
- `Badge` — tones: `neutral`, `brand`, `ok`, `warn`, `error`.
- `Input` — labeled accessible form input with optional hint text.
- `ThemeToggle` — animated light/dark toggle button with ARIA label.

Interactive preview is live at route `/design-system`.
