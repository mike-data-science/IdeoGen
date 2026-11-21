# IDEOGEN product visual system v1

The light research and project workspaces share [product-system.css](../app/src/styles/product-system.css). The existing dark editor keeps its own palette. This is a small foundation for future Video Intelligence Analyze, Review, Compare, and Learning screens, not a replacement for their current UI.

## What was fragmented

| Area | Existing pattern | v1 decision |
|---|---|---|
| Studio and Home | Light shell, purple controls, narrow project cards, many inline styles | Keep routing and layout; align shell surfaces and brand through tokens. |
| Library | Neutral media cards, separate `--vi-*` colors and drawer styling | Map its core palette, borders, buttons, and placeholders to shared tokens. |
| Project Clips | Separate sidebar, extra-tall previews, hover-only actions, `84 score` in a bright status color | Rebuild as a dense media workspace with visible actions and a labeled selection score. |
| Dataset and Analyzer | Independent light sidebars, 10–12px metadata, different cards and status treatments | Leave their flows intact; use tokens when each is migrated later. |
| Editor | Dark timeline and inspector with its own amber/purple controls | Leave untouched; dark working surfaces need a deliberate later pass. |

## Foundation

| Role | Token | Value |
|---|---|---|
| Page / elevated / card | `--pc-page` / `--pc-elevated` / `--pc-card` | `#f7f8fa` / `#fff` / `#fff` |
| Primary / secondary / tertiary text | `--pc-text` / `--pc-text-secondary` / `--pc-text-tertiary` | `#20232d` / `#5d6270` / `#686e7a` |
| Border / hover / selected | `--pc-border` / `--pc-hover` / `--pc-selected` | `#e2e5eb` / `#f4f4f8` / `#f0edfa` |
| Brand action | `--pc-accent` | `#644bb5` |
| Status | `--pc-success` / `--pc-warning` / `--pc-danger` / `--pc-info` | `#247454` / `#946513` / `#ad4542` / `#386b9d` |

Public Sans is the reading face. Martian Mono is reserved for timecodes and technical data. The shared hierarchy is page eyebrow (12px), page title (28–36px), section title (18px), card title (15px), body (14px), metadata (12px), and data (11px). Avoid uppercase for ordinary navigation and status.

Use a wide content area with responsive `--pc-gutter`, 12px card radius, 8px control radius, quiet 1px borders, and shadow only on hover or floating menus. Keep one purple primary action per area; secondary navigation uses neutral buttons. Success, warning, and danger colors describe actual states and always appear with text.

## Applied now

- **Project / Generated Clips:** same 244px sidebar rhythm as Studio; compact source context; four clip cards per row near 1440px and five on wider desktops; 9:16 media shown whole inside a shorter preview window. Search, review-state and duration filters, plus recommended, score, duration, and source-order sorts use existing data only.
- **Clip cards:** title or clip number, optional real hook line, source excerpt, duration, source range, and **Selection score** as secondary metadata. The score is an internal relative ranking, not a predicted outcome. Preview, edit, download, and session-only approve/reject remain reachable without hover.
- **Library:** the existing grid and drawer remain; shared tokens now govern its main palette, borders, action color, and quieter missing-preview surface.

The Project header's **Create clips** returns to the existing workspace creation flow. **Campaigns** opens the existing Campaigns area. The old Project **Add to campaign** button had no handler, so the redesign does not claim that a direct-add workflow exists.

## Video Intelligence collection workspace v2

The automated Analyze home, collection views and bounded video inspector now use this foundation: real thumbnail mosaics, source-to-reference relationships, semantic progress/issues, compact evidence tracks and native dialogs. Public Sans, neutral surfaces, charcoal text and restrained purple actions remain unchanged. See [Video Intelligence UX v2](video_intelligence_ux_v2.md) for read-projection boundaries, navigation, validation and limitations.
