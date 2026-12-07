# Ala Trace: DESIGN.md

The design system for alatrace.app and the Ala Trace app. Read this before building or changing any screen. It is the single source of truth for look and behaviour; the code (`src/app/globals.css`, `tailwind.config.ts`) implements it.

## 1. What Ala Trace is, and who looks at it

Farm-to-export traceability for African agriculture, starting with EUDR-ready cocoa. Three audiences:

- **Exporters and cooperatives** (desktop, office): want to know at a glance whether a shipment can ship.
- **Field agents** (cheap Android phone, outdoors, bright sun, weak or no signal): register farmers, walk boundaries.
- **EU buyers** (desktop, open a share link once): want to trust the evidence in under a minute.

The product's one idea: **every bag leads back to a plot that was mapped, walked and screened.** The visuals carry that idea; nothing is decoration.

## 2. Look: daylight

A field in daylight: white ground, deep forest green for action and pass, survey gold for the walked trail and proof, and real photographs of Nigerian farms cut to the shape of a plot. Printed and exported evidence uses the same white paper and ink.

### Colour

| Role | Value | Use |
|---|---|---|
| White | `#FFFFFF` | public pages, cards, sidebar |
| Ground | `#F5F8F6` · `hsl(140 20% 97%)` | app background, alternate page bands |
| Ink | `#10231B` | body text; headings `#0E2F22` |
| Muted text | `#4D5D55` | secondary text, labels (6.9:1 on white) |
| Border | `hsl(145 15% 88%)` | hairlines |
| **Forest** | `#14523A` | primary action, links, active nav, the closing CTA band |
| **Leaf** | `#E8F1EC` | pills, active nav background, the deadline band |
| **Survey gold** | `#C8962E` lines / `#8A6516` text | the walked boundary, trace line, plot corners, "proof" |
| **Moss** | scale in globals.css | ready, low risk, done |
| **Ochre** | scale in globals.css | needs attention, needs evidence |
| **Brick** | scale in globals.css | blocked, high risk, errors |

Rules:
- Gold is for **proof only**: walked boundaries, the trace line where the record is complete, plot corners. Gold text uses the darker `gold-ink` so it passes contrast. Actions are forest green.
- Status always uses moss / ochre / brick with a word ("Ready", "Blocked").
- The satellite views (map, survey demo) stay dark because they are imagery; their overlays keep the bright status colours.
- No violet, no neon, no gradient washes.

### Photographs

- Only real Nigerian farms, farmers, beans and warehouses (`public/photos/`). No stock "agritech" imagery, no other countries' sacks or labels.
- Every photo sits in a `PlotPhoto` frame: an uneven four-sided field. `walked` adds the gold boundary and corner points; use it on the one photo per section that stands for proof. Roadmap crops use `muted`.
- No captions that explain the picture, and no place names unless the photo was really taken there. Alt text describes what is in it.

### Type

| Role | Family | Notes |
|---|---|---|
| Display (h1–h2, big numbers) | Source Serif 4, 600 | tight leading (1.05–1.15), `text-wrap: balance` |
| UI and body | IBM Plex Sans 400/500/600 | 15–16px body, 13px small |
| Data (coordinates, GPS readouts, IDs) | IBM Plex Mono | only for machine data, never for labels |

- Sentence case everywhere (headings, buttons, labels). No ALL-CAPS eyebrows.
- Numbers that are compared use `tabular-nums`.
- Line length under 75 characters for prose.

### Shape and depth

- Radius 8px (`--radius: 0.5rem`) for cards and inputs; 6px for buttons; plots and fields are irregular polygons, never rounded rectangles.
- Depth comes from hairline borders on white, not shadow stacks. One soft shadow is allowed under a floating card (the proof card over the hero photo, the evidence pack).

## 3. The signatures (what makes it Ala Trace)

Use these; don't invent new decorative motifs.

1. **The walked plot.** An irregular field polygon with a dashed drawn boundary and a solid gold GPS trail walked around it, with corner dots. Used in the landing hero (`HeroScope`), the crop field, WalkProof.
2. **The trace line** (`components/TraceLine.tsx`). Stations from plot to port on one path: solid gold as far as the record is complete, dashed from the first gap; nodes coloured by status. Used on the dashboard and every shipment.
3. **The survey scope** (`components/landing/HeroScope.tsx`). A procedurally drawn satellite view under a slight tilt, a live GPS readout, and a scan that clears a plot. Landing only.
4. **The crop field** (`components/landing/CropField.tsx`). Crops laid out as plots: cocoa walked in gold, ready crops mapped in moss, planned crops as dashed survey outlines.
5. **The seal.** The locked-declaration stamp on evidence packs.

## 4. Layout

- App: sidebar on desktop (≥1024px), a five-item bottom bar on phones (Overview, Farmers, Farms, Field kit, Shipments). Content max width 1280px, 16px gutters on phones, 32px on desktop.
- Tables become stacked cards below 768px (`.stack-table`, automatic in `components/ui/table.tsx`).
- Landing: one idea per section, left-aligned text, equal left and right edges. The hero states what is sold and for whom, with one hard fact.
- Every screen works at 1440, 1024, 768 and 390px with no sideways scroll.

## 5. Motion

- One orchestrated moment per page at most (the landing survey; the first-run route). Everything else moves only in response to the person: hover, press, open, confirm.
- Animate `transform` and `opacity` only. Never `transition: all`.
- Always honour `prefers-reduced-motion`: show the finished state, no movement.
- No carousels, no auto-rotating tabs, no scroll-jacking, no fade-up on every section.

## 6. Words

- Plain, specific, active: "Walk it now", "Screen 3 plots", "Record a collection". A button says exactly what happens; the toast that follows uses the same verb.
- Errors say what happened and how to fix it. Empty screens invite the next action.
- Name things the way exporters do (farm, plot, collection, batch, shipment, buyer), not the way the database does.
- Don't claim what isn't true: no fake customers or numbers. Sample data is labelled "Sample data".

## 7. Accessibility and quality floor

- Visible focus on everything interactive (`focus-visible:ring-2 ring-ring`).
- Icon-only buttons have `aria-label`; decorative icons `aria-hidden`.
- Text contrast at least 4.5:1 on the night ground (muted text is the floor).
- Tap targets at least 44px on phones; field-kit buttons larger (outdoor use, gloves, sun).
- `color-scheme: dark` on `<html>`; `theme-color` `#0D1A15`.
- Run the web interface guidelines audit on changed files before shipping.

## 8. How to check a change

1. Build, then open the page in a real browser at 1440×900, 1024×768, 768×1024 and 390×844 (Playwright).
2. Check: no sideways scroll; every visual draws; status words present; focus visible; reduced motion shows the final state.
3. Screenshot and look at each width before calling it done.
