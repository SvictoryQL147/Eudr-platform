# Ala Trace: DESIGN.md

The design system for alatrace.app and the Ala Trace app. Read this before building or changing any screen. It is the single source of truth for look and behaviour; the code (`src/app/globals.css`, `tailwind.config.ts`) implements it.

## 1. What Ala Trace is, and who looks at it

Farm-to-export traceability for African agriculture, starting with EUDR-ready cocoa. Three audiences:

- **Exporters and cooperatives** (desktop, office): want to know at a glance whether a shipment can ship.
- **Field agents** (cheap Android phone, outdoors, bright sun, weak or no signal): register farmers, walk boundaries.
- **EU buyers** (desktop, open a share link once): want to trust the evidence in under a minute.

The product's one idea: **every bag leads back to a plot that was mapped, walked and screened.** The visuals carry that idea; nothing is decoration.

## 2. Look: the Ala Trace brand (Wisdom Asibe, December 2026)

The brand book and the website design are Wisdom's. The public pages render his markup as it is (`components/landing/markup.ts`, `site.css`, `siteFx.ts`); the app follows the same tokens. When his design and this file disagree, his design wins and this file gets updated.

### Colour

| Role | Value | Use |
|---|---|---|
| Cream | `#F6FBE9` | page ground, app background |
| White | `#FFFFFF` | cards, forms, sidebar |
| Ink | `#0B1F0F` | body text |
| **Forest** | `#014B17` | headings, primary buttons, links, active nav, dark bands |
| **Lime** | `#98C922` | the proof point: the dot in the logo, live dots, the "Check a shipment" pill, trace lines. Lime text on cream fails contrast: use `gold-ink` `#4D6B0A` for lime-coloured text |
| Pale lime | `#D9F0A3` | active nav background, the live crop card, highlights |
| Muted text | `#4F5D4F` (6.6:1 on cream), faint `#77846F` for fine print only | |
| Borders | `#DCE6D3` hairlines, `#C2CCBC` inputs | |
| Error | `#B42318` | |
| Moss / ochre / brick | scales in globals.css | status: ready, needs evidence, blocked, always with a word |

In Tailwind the old names stay: `primary` is forest, `gold` is lime, `gold-ink` is dark lime, `accent` is pale lime.

### Logo and marks

- The mark is a solid A (the land; "Ala" is Igbo for land) cut by a route curve, with a lime dot where the route is proven. Wisdom's own vectors live in `components/brand/Logo.tsx` (`MARK_PATH`, `WORD_PATH`) and `public/brand/*.svg`. Never redraw or retype them.
- `Logo` is the wordmark (forest, or cream on dark with `tone="light"`). `LogoMark tile` is the app icon. `Stamp` is the round "Origin verified" stamp, used on evidence packs and the request-received screen.
- Icons, favicon and social images are generated from these paths (`src/app/icon.png`, `apple-icon.png`, `favicon.ico`, `public/icons/*`, each route's `opengraph-image.png`).

### Photographs

- Wisdom's photos live in `public/images/` (owned or licensed); older farm photos in `public/photos/`. Real Nigerian farms, farmers and produce only.
- Photos sit in rounded frames (24–28px), full-bleed with a forest gradient when text sits on them. `PlotPhoto` does the inner pages.

### Type

- Geist for everything (400/500/600), Geist Mono for machine data (coordinates, IDs, countdowns). Loaded with `next/font` from the `geist` package, no Google Fonts.
- Headings weight 500 with tight tracking (−0.03em); a second, muted line is the brand's way of giving a heading a lighter half ("Proof of origin, / from the soil up.").
- Sentence case. No ALL-CAPS labels.

### Shape and depth

- Buttons and pills are fully rounded. Cards 18–28px on the site, 14px (`--radius`) in the app; inputs 12px.
- Depth from hairline borders on white over cream; one soft forest-tinted shadow under floating cards.

## 3. The signatures

1. **The A.** Logo, app icon, stamp, and the crop cards for crops not live yet.
2. **The lime dot.** The proof point: live status, the step being worked on, the end of a complete trace line.
3. **The trace line** (`components/TraceLine.tsx`): stations from plot to port, solid as far as the record is complete.
4. **The stamp**: "Origin verified · Ala Trace", only where something has actually been declared or received.
5. **The deadline band**: forest band with the live EUDR countdown on the landing page.

## 4. Layout

- App: sidebar on desktop (≥1024px), a five-item bottom bar on phones (Overview, Farmers, Farms, Field kit, Shipments). Content max width 1280px, 16px gutters on phones, 32px on desktop.
- Tables become stacked cards below 768px (`.stack-table`, automatic in `components/ui/table.tsx`).
- Landing: one idea per section, left-aligned text, equal left and right edges. The hero states what is sold and for whom, with one hard fact.
- Every screen works at 1440, 1024, 768 and 390px with no sideways scroll.

## 5. Motion

- One orchestrated moment per page at most (the landing survey; the first-run route). Everything else moves only in response to the person: hover, press, open, confirm.
- Animate `transform` and `opacity` only. Never `transition: all`.
- Always honour `prefers-reduced-motion`: show the finished state, no movement.
- The landing page keeps Wisdom's motion (ken-burns hero, words that light up, the auto-advancing how-it-works tabs, which pause on hover and focus). Inside the app: no carousels, no auto-rotating tabs, no fade-up on every section.

## 6. Words

- Plain, specific, active: "Walk it now", "Screen 3 plots", "Record a collection". A button says exactly what happens; the toast that follows uses the same verb.
- Errors say what happened and how to fix it. Empty screens invite the next action.
- Name things the way exporters do (farm, plot, collection, batch, shipment, buyer), not the way the database does.
- Don't claim what isn't true: no fake customers or numbers. Sample data is labelled "Sample data".

## 7. Accessibility and quality floor

- Visible focus on everything interactive (`focus-visible:ring-2 ring-ring`).
- Icon-only buttons have `aria-label`; decorative icons `aria-hidden`.
- Text contrast at least 4.5:1 on cream (muted text is the floor).
- Tap targets at least 44px on phones; field-kit buttons larger (outdoor use, gloves, sun).
- `color-scheme: light`; `theme-color` `#014B17`.
- Run the web interface guidelines audit on changed files before shipping.

## 8. How to check a change

1. Build, then open the page in a real browser at 1440×900, 1024×768, 768×1024 and 390×844 (Playwright).
2. Check: no sideways scroll; every visual draws; status words present; focus visible; reduced motion shows the final state.
3. Screenshot and look at each width before calling it done.
